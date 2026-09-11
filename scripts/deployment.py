"""Owner-controlled Docker Compose deployment to ECS using local-only configuration."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
LOCAL_ENV_PATH = REPOSITORY_ROOT / ".local/production.env"
TARGET_ENV_PATHS = {
    "cn": REPOSITORY_ROOT / ".local/production.cn.env",
    "global": REPOSITORY_ROOT / ".local/production.global.env",
}
DEPLOYMENT_TARGETS = tuple(TARGET_ENV_PATHS)
BOOTSTRAP_SCRIPT_PATH = REPOSITORY_ROOT / "deploy/bootstrap-ecs.sh"
STATUS_SCRIPT_PATH = REPOSITORY_ROOT / "deploy/status-ecs.sh"
NGINX_CONFIGURATION_PATH = REPOSITORY_ROOT / "deploy/nginx.conf"
EDGE_NGINX_CONFIGURATION_PATH = REPOSITORY_ROOT / "deploy/edge-nginx.conf"
COMPOSE_CONFIGURATION_PATH = REPOSITORY_ROOT / "deploy/compose.production.yml"
COMPOSE_MYSQL_CA_CONFIGURATION_PATH = REPOSITORY_ROOT / "deploy/compose.mysql-ca.yml"
API_DOCKERFILE_PATH = REPOSITORY_ROOT / "deploy/docker/api.Dockerfile"
WEB_DOCKERFILE_PATH = REPOSITORY_ROOT / "deploy/docker/web.Dockerfile"
TLS_DIRECTORY = PurePosixPath("/etc/cid-insights/tls")
COMPOSE_PROJECT = "cid-insights"
NON_CID_HOSTS = (
    "pystone.net",
    "www.pystone.net",
    "seetheforest.net",
    "www.seetheforest.net",
)
UNKNOWN_REGRESSION_HOST = "cid-unmatched.invalid"

ARCHIVE_EXCLUDED_PREFIXES = (
    ".git/",
    ".local/",
    ".venv/",
    "apps/web/dist/",
    "apps/web/node_modules/",
    "apps/web/public/data/",
    "data/",
    "public/",
)

REMOTE_API_ENV_KEYS = (
    "CID_MYSQL_DSN",
    "CID_MYSQL_SSLMODE",
    "CID_MYSQL_CONNECT_TIMEOUT_SECONDS",
    "CID_API_WRITE_TOKEN",
    "CID_API_ADMIN_TOKEN",
    "CID_API_CORS_ORIGINS",
    "CID_API_MAX_UPLOAD_BYTES",
)
REMOTE_MIGRATION_SOURCE_KEYS = (
    "CID_MYSQL_MIGRATION_DSN",
    "CID_MYSQL_SSLMODE",
    "CID_MYSQL_CONNECT_TIMEOUT_SECONDS",
)


class DeploymentError(RuntimeError):
    """An actionable deployment boundary failure."""


def load_environment(path: Path = LOCAL_ENV_PATH) -> dict[str, str]:
    if not path.is_file():
        raise DeploymentError(f"local deployment environment does not exist: {path}")
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise DeploymentError(f"invalid environment entry at {path}:{line_number}")
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip()
    return values


def target_environment_path(target: str) -> Path:
    if target not in TARGET_ENV_PATHS:
        raise DeploymentError(f"unsupported deployment target: {target}")
    configured_path = TARGET_ENV_PATHS[target]
    if target == "cn" and not configured_path.is_file():
        return LOCAL_ENV_PATH
    return configured_path


def load_target_environment(target: str) -> dict[str, str]:
    path = target_environment_path(target)
    environment = load_environment(path)
    if target != "cn" and not environment.get("CID_DEPLOY_REGION", "").strip():
        raise DeploymentError(f"CID_DEPLOY_REGION is required in {path}")
    configured_region = environment.get("CID_DEPLOY_REGION", target).strip().lower()
    if configured_region != target:
        raise DeploymentError(
            f"CID_DEPLOY_REGION in {path} must be {target}, got {configured_region or 'empty'}"
        )
    environment["CID_DEPLOY_REGION"] = target
    return environment


def required_value(environment: dict[str, str], name: str) -> str:
    value = environment.get(name, "").strip()
    if not value:
        raise DeploymentError(f"{name} is required in the selected deployment environment")
    return value


@dataclass(frozen=True)
class EcsConnection:
    host: str
    port: int
    user: str
    private_key: Path
    known_hosts: Path
    service_root: PurePosixPath

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> EcsConnection:
        private_key = REPOSITORY_ROOT / environment.get(
            "CID_DEPLOY_SSH_KEY", ".local/cid-insights-ecs-ed25519"
        )
        known_hosts = REPOSITORY_ROOT / environment.get(
            "CID_DEPLOY_KNOWN_HOSTS", ".local/known_hosts"
        )
        if not private_key.is_file():
            raise DeploymentError(f"deployment SSH key does not exist: {private_key}")
        if not known_hosts.is_file():
            raise DeploymentError(f"SSH known-hosts file does not exist: {known_hosts}")
        try:
            port = int(environment.get("CID_DEPLOY_PORT", "22"))
        except ValueError as error:
            raise DeploymentError("CID_DEPLOY_PORT must be an integer") from error
        service_root = PurePosixPath(environment.get("CID_DEPLOY_PATH", "/srv/cid-insights"))
        if not service_root.is_absolute() or any(
            part in {"", ".", ".."} for part in service_root.parts[1:]
        ):
            raise DeploymentError("CID_DEPLOY_PATH must be a normalized absolute POSIX path")
        return cls(
            host=required_value(environment, "CID_DEPLOY_HOST"),
            port=port,
            user=required_value(environment, "CID_DEPLOY_USER"),
            private_key=private_key,
            known_hosts=known_hosts,
            service_root=service_root,
        )


@dataclass(frozen=True)
class TlsConfiguration:
    public_domain: str
    local_certificate: Path
    local_private_key: Path
    remote_certificate: PurePosixPath
    remote_private_key: PurePosixPath

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> TlsConfiguration:
        public_domain = required_value(environment, "CID_DEPLOY_PUBLIC_DOMAIN")
        hostname_pattern = re.compile(
            r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
            r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+"
        )
        if hostname_pattern.fullmatch(public_domain) is None:
            raise DeploymentError("CID_DEPLOY_PUBLIC_DOMAIN must be a DNS hostname")
        if public_domain in NON_CID_HOSTS:
            raise DeploymentError("CID_DEPLOY_PUBLIC_DOMAIN must not use a non-CID hostname")

        local_certificate = resolve_local_file(environment, "CID_DEPLOY_TLS_CERTIFICATE_FILE")
        local_private_key = resolve_local_file(environment, "CID_DEPLOY_TLS_PRIVATE_KEY_FILE")
        remote_certificate = resolve_tls_destination(
            environment,
            "CID_DEPLOY_TLS_CERTIFICATE_DESTINATION",
            "/etc/cid-insights/tls/cidi.pystone.net.pem",
        )
        remote_private_key = resolve_tls_destination(
            environment,
            "CID_DEPLOY_TLS_PRIVATE_KEY_DESTINATION",
            "/etc/cid-insights/tls/cidi.pystone.net.key",
        )
        if remote_certificate == remote_private_key:
            raise DeploymentError("TLS certificate and private key destinations must differ")

        api_url = public_api_url(environment)
        parsed_api_url = urlparse(api_url)
        if parsed_api_url.scheme != "https" or parsed_api_url.hostname != public_domain:
            raise DeploymentError(
                "VITE_CID_API_BASE_URL must use HTTPS and CID_DEPLOY_PUBLIC_DOMAIN"
            )
        if environment.get("CID_API_BASE_URL", "").rstrip("/") != api_url:
            raise DeploymentError("CID_API_BASE_URL must equal VITE_CID_API_BASE_URL")
        cors_origins = {
            origin.strip().rstrip("/")
            for origin in environment.get("CID_API_CORS_ORIGINS", "").split(",")
            if origin.strip()
        }
        if api_url not in cors_origins:
            raise DeploymentError("CID_API_CORS_ORIGINS must contain the public HTTPS URL")

        return cls(
            public_domain=public_domain,
            local_certificate=local_certificate,
            local_private_key=local_private_key,
            remote_certificate=remote_certificate,
            remote_private_key=remote_private_key,
        )


def ssh_arguments(connection: EcsConnection) -> list[str]:
    return [
        "ssh",
        "-i",
        str(connection.private_key),
        "-p",
        str(connection.port),
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=15",
        "-o",
        "ServerAliveInterval=15",
        "-o",
        "ServerAliveCountMax=3",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        f"UserKnownHostsFile={connection.known_hosts}",
        f"{connection.user}@{connection.host}",
    ]


def scp_arguments(connection: EcsConnection) -> list[str]:
    return [
        "scp",
        "-i",
        str(connection.private_key),
        "-P",
        str(connection.port),
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=15",
        "-o",
        "ServerAliveInterval=15",
        "-o",
        "ServerAliveCountMax=3",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        f"UserKnownHostsFile={connection.known_hosts}",
    ]


def run_ssh_script(connection: EcsConnection, script: str) -> None:
    subprocess.run(
        [*ssh_arguments(connection), "sh", "-se"],
        input=script.replace("\r\n", "\n").encode(),
        check=True,
    )


def ecs_preflight(connection: EcsConnection) -> None:
    service_root = shlex.quote(str(connection.service_root))
    command = (
        'set -eu; test "$(id -u)" -eq 0; '
        "(command -v dnf >/dev/null || command -v apt-get >/dev/null); "
        "command -v docker >/dev/null; command -v nginx >/dev/null; "
        "docker compose version >/dev/null; "
        "systemctl is-active --quiet docker; "
        f"if [ -L {service_root}/previous ]; then "
        "echo 'A previous deployment transaction requires attention' >&2; exit 1; fi; "
        "test \"$(df -Pk / | awk 'NR == 2 {print $4}')\" -ge 4194304; "
        "if ss -lntH | awk '{print $4}' | grep -q ':80$' "
        "&& ! systemctl is-active --quiet nginx "
        "&& ! docker ps --filter label=com.docker.compose.project=cid-insights "
        "--format '{{.Ports}}' | grep -q ':80->'; then "
        "echo 'TCP port 80 is occupied outside the CID deployment' >&2; exit 1; fi; "
        "if ss -lntH | awk '{print $4}' | grep -q ':443$' "
        "&& ! systemctl is-active --quiet nginx "
        "&& ! docker ps --filter label=com.docker.compose.project=cid-insights "
        "--format '{{.Ports}}' | grep -q ':443->'; then "
        "echo 'TCP port 443 is occupied outside the CID deployment' >&2; exit 1; fi; "
        "if ss -lntH | awk '{print $4}' | grep -q ':18080$' "
        "&& ! docker ps --filter label=com.docker.compose.project=cid-insights "
        "--format '{{.Ports}}' | grep -q '127.0.0.1:18080->'; then "
        "echo 'TCP port 18080 is occupied outside the CID deployment' >&2; exit 1; fi; "
        "if systemctl is-active --quiet nginx; then "
        f"unknown_http_status=$(curl -sS -o /dev/null -w '%{{http_code}}' --max-time 5 "
        f"-H 'Host: {UNKNOWN_REGRESSION_HOST}' http://127.0.0.1/ 2>/dev/null || true); "
        'test "$unknown_http_status" = 000 || test "$unknown_http_status" = 444 || '
        "{ echo 'Shared Nginx does not reject an unknown HTTP Host' >&2; exit 1; }; "
        f"if curl -ksS -o /dev/null --max-time 5 --resolve {UNKNOWN_REGRESSION_HOST}:443:127.0.0.1 "
        f"https://{UNKNOWN_REGRESSION_HOST}/ 2>/dev/null; then "
        "echo 'Shared Nginx does not reject an unknown HTTPS SNI' >&2; exit 1; fi; fi; "
        "printf 'ECS deployment preflight passed.\\n'"
    )
    subprocess.run([*ssh_arguments(connection), command], check=True)


def deployment_doctor(
    connection: EcsConnection,
    environment: dict[str, str],
) -> None:
    configuration = TlsConfiguration.from_environment(environment)
    validate_tls_material(configuration)
    render_remote_api_environment(environment)
    render_remote_migration_environment(environment)
    rds_certificate_paths(environment)
    deployment_regression_hosts(environment)
    ecs_preflight(connection)


def ecs_bootstrap(connection: EcsConnection) -> None:
    run_ssh_script(connection, BOOTSTRAP_SCRIPT_PATH.read_text(encoding="utf-8"))


def ecs_status(connection: EcsConnection) -> None:
    run_ssh_script(connection, STATUS_SCRIPT_PATH.read_text(encoding="utf-8"))


def configure_tls_ingress(
    connection: EcsConnection,
    environment: dict[str, str],
) -> None:
    configuration = TlsConfiguration.from_environment(environment)
    validate_tls_material(configuration)
    rendered_configuration = render_nginx_configuration(configuration)
    operation_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + f"-{os.getpid()}"
    remote_upload_directory = f"/tmp/cid-insights-tls-{operation_id}"
    remote_certificate_upload = f"{remote_upload_directory}/tls.pem"
    remote_private_key_upload = f"{remote_upload_directory}/tls.key"
    remote_configuration_upload = f"{remote_upload_directory}/cid-insights.conf"

    run_ssh_script(
        connection,
        f"install -d -m 0700 -o root -g root {shlex.quote(remote_upload_directory)}\n",
    )
    with tempfile.TemporaryDirectory(prefix="cid-insights-tls-") as directory:
        configuration_path = Path(directory) / "cid-insights.conf"
        configuration_path.write_text(
            rendered_configuration,
            encoding="utf-8",
            newline="\n",
        )
        copy_to_ecs(connection, configuration.local_certificate, remote_certificate_upload)
        copy_to_ecs(connection, configuration.local_private_key, remote_private_key_upload)
        copy_to_ecs(connection, configuration_path, remote_configuration_upload)

    edge_configuration = "/etc/nginx/conf.d/cid-insights.conf"
    certificate_destination = str(configuration.remote_certificate)
    private_key_destination = str(configuration.remote_private_key)
    public_domain = shlex.quote(configuration.public_domain)
    regression_hosts = deployment_regression_hosts(environment)
    non_cid_hosts = " ".join(shlex.quote(host) for host in regression_hosts)
    script = f"""set -eu
upload={shlex.quote(remote_upload_directory)}
edge={shlex.quote(edge_configuration)}
certificate={shlex.quote(certificate_destination)}
private_key={shlex.quote(private_key_destination)}
cleanup() {{
  rm -rf "$upload"
}}
trap cleanup EXIT INT TERM
test "$(id -u)" -eq 0
command -v nginx >/dev/null
systemctl is-active --quiet nginx
curl -fsS --max-time 5 http://127.0.0.1:18080/healthz >/dev/null
test -f "$edge"
test -f "$certificate"
test -f "$private_key"
cp -a "$edge" "$upload/previous-cid-insights.conf"
cp -a "$certificate" "$upload/previous-tls.pem"
cp -a "$private_key" "$upload/previous-tls.key"
restore_previous() {{
  install -m 0644 -o root -g root "$upload/previous-cid-insights.conf" "$edge"
  install -m 0644 -o root -g root "$upload/previous-tls.pem" "$certificate"
  install -m 0600 -o root -g root "$upload/previous-tls.key" "$private_key"
  nginx -t >/dev/null 2>&1 && systemctl reload nginx >/dev/null 2>&1 || true
}}
if ! install -m 0644 -o root -g root {shlex.quote(remote_certificate_upload)} "$certificate" \
  || ! install -m 0600 -o root -g root {shlex.quote(remote_private_key_upload)} "$private_key" \
  || ! install -m 0644 -o root -g root {shlex.quote(remote_configuration_upload)} "$edge"; then
  restore_previous
  exit 1
fi
if ! nginx -t || ! systemctl reload nginx; then
  restore_previous
  exit 1
fi
if ! curl -fsS --max-time 10 --resolve {public_domain}:443:127.0.0.1 \
  https://{public_domain}/healthz >/dev/null; then
  restore_previous
  exit 1
fi
for non_cid_host in {non_cid_hosts}; do
  response_headers=$(curl -ksS -D - -o /dev/null --max-time 5 \
    --resolve "$non_cid_host:443:127.0.0.1" "https://$non_cid_host/" || true)
  if [ -z "$response_headers" ] \
    || printf '%s' "$response_headers" | grep -qi '^X-CID-Insights:'; then
    restore_previous
    exit 1
  fi
done
unknown_http_status=$(curl -sS -o /dev/null -w '%{{http_code}}' --max-time 5 \
  -H 'Host: {UNKNOWN_REGRESSION_HOST}' http://127.0.0.1/ 2>/dev/null || true)
if [ "$unknown_http_status" != 000 ] && [ "$unknown_http_status" != 444 ]; then
  restore_previous
  exit 1
fi
if curl -ksS -o /dev/null --max-time 5 \
  --resolve {UNKNOWN_REGRESSION_HOST}:443:127.0.0.1 \
  https://{UNKNOWN_REGRESSION_HOST}/ 2>/dev/null; then
  restore_previous
  exit 1
fi
printf 'TLS ingress configured for %s.\n' {public_domain}
"""
    run_ssh_script(connection, script)


def repository_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=REPOSITORY_ROOT,
        check=True,
        capture_output=True,
    )
    paths: list[Path] = []
    for encoded_path in result.stdout.split(b"\0"):
        if not encoded_path:
            continue
        relative_path = Path(os.fsdecode(encoded_path))
        if relative_path.as_posix().startswith(ARCHIVE_EXCLUDED_PREFIXES):
            continue
        if (REPOSITORY_ROOT / relative_path).is_file():
            paths.append(relative_path)
    return sorted(paths)


def source_tree_fingerprint(paths: list[Path] | None = None) -> str:
    digest = hashlib.sha256()
    for relative_path in paths or repository_files():
        digest.update(relative_path.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256((REPOSITORY_ROOT / relative_path).read_bytes()).digest())
    return digest.hexdigest()


def repository_is_dirty() -> bool:
    result = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=REPOSITORY_ROOT,
        check=True,
        capture_output=True,
    )
    return bool(result.stdout.strip())


def require_clean_repository_for_deployment() -> None:
    if repository_is_dirty():
        raise DeploymentError(
            "EcsDeploy requires a clean Git worktree so the deployed source is auditable"
        )


def render_environment_entries(entries: list[tuple[str, str]]) -> str:
    lines: list[str] = []
    for name, value in entries:
        if "\n" in value or "\r" in value:
            raise DeploymentError(f"{name} must not contain a newline")
        lines.append(f"{name}={shlex.quote(value)}\n")
    return "".join(lines)


def render_remote_api_environment(environment: dict[str, str]) -> str:
    missing = [name for name in REMOTE_API_ENV_KEYS if not environment.get(name, "").strip()]
    if missing:
        raise DeploymentError("production API environment is incomplete: " + ", ".join(missing))
    if len(environment["CID_API_WRITE_TOKEN"]) < 32:
        raise DeploymentError("CID_API_WRITE_TOKEN must contain at least 32 characters")
    if len(environment["CID_API_ADMIN_TOKEN"]) < 32:
        raise DeploymentError("CID_API_ADMIN_TOKEN must contain at least 32 characters")
    if environment["CID_API_ADMIN_TOKEN"] == environment["CID_API_WRITE_TOKEN"]:
        raise DeploymentError("CID_API_ADMIN_TOKEN must differ from CID_API_WRITE_TOKEN")
    validate_mysql_tls_environment(environment)
    entries = [(name, environment[name]) for name in REMOTE_API_ENV_KEYS]
    if environment.get("CID_MYSQL_SSLROOTCERT", "").strip():
        entries.append(("CID_MYSQL_SSLROOTCERT", environment["CID_MYSQL_SSLROOTCERT"]))
    return render_environment_entries(entries)


def render_remote_migration_environment(environment: dict[str, str]) -> str:
    missing = [
        name for name in REMOTE_MIGRATION_SOURCE_KEYS if not environment.get(name, "").strip()
    ]
    if missing:
        raise DeploymentError(
            "production migration environment is incomplete: " + ", ".join(missing)
        )
    validate_mysql_tls_environment(environment)
    entries = [("CID_MYSQL_DSN", environment["CID_MYSQL_MIGRATION_DSN"])]
    entries.extend((name, environment[name]) for name in REMOTE_MIGRATION_SOURCE_KEYS[1:])
    if environment.get("CID_MYSQL_SSLROOTCERT", "").strip():
        entries.append(("CID_MYSQL_SSLROOTCERT", environment["CID_MYSQL_SSLROOTCERT"]))
    return render_environment_entries(entries)


def validate_mysql_tls_environment(environment: dict[str, str]) -> None:
    sslmode = environment.get("CID_MYSQL_SSLMODE", "").strip().lower()
    if sslmode not in {"disable", "require", "verify-ca", "verify-full"}:
        raise DeploymentError(
            "CID_MYSQL_SSLMODE must be disable, require, verify-ca, or verify-full"
        )
    has_root_certificate = bool(environment.get("CID_MYSQL_SSLROOTCERT", "").strip())
    if sslmode in {"verify-ca", "verify-full"} and not has_root_certificate:
        raise DeploymentError(f"CID_MYSQL_SSLROOTCERT is required for {sslmode}")


def public_api_url(environment: dict[str, str]) -> str:
    api_url = required_value(environment, "VITE_CID_API_BASE_URL")
    parsed_url = urlparse(api_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise DeploymentError("VITE_CID_API_BASE_URL must be an absolute HTTP(S) URL")
    return api_url.rstrip("/")


def resolve_local_file(environment: dict[str, str], variable_name: str) -> Path:
    configured_path = Path(required_value(environment, variable_name))
    resolved_path = (
        configured_path if configured_path.is_absolute() else REPOSITORY_ROOT / configured_path
    )
    if not resolved_path.is_file():
        raise DeploymentError(f"{variable_name} file does not exist: {resolved_path}")
    return resolved_path


def resolve_tls_destination(
    environment: dict[str, str], variable_name: str, default: str
) -> PurePosixPath:
    destination = PurePosixPath(environment.get(variable_name, default))
    if destination.parent != TLS_DIRECTORY or destination.name in {"", ".", ".."}:
        raise DeploymentError(f"{variable_name} must be a file directly under {TLS_DIRECTORY}")
    return destination


def validate_tls_material(configuration: TlsConfiguration) -> None:
    openssl = shutil.which("openssl")
    if openssl is None:
        raise DeploymentError("required local executable is unavailable: openssl")
    certificate_check = subprocess.run(
        [
            openssl,
            "x509",
            "-in",
            str(configuration.local_certificate),
            "-noout",
            "-checkhost",
            configuration.public_domain,
            "-checkend",
            "604800",
        ],
        capture_output=True,
        text=True,
    )
    if certificate_check.returncode != 0:
        raise DeploymentError(
            "TLS certificate does not cover the public domain or expires within seven days"
        )
    certificate_public_key = subprocess.run(
        [openssl, "x509", "-in", str(configuration.local_certificate), "-pubkey", "-noout"],
        check=True,
        capture_output=True,
    ).stdout
    private_public_key = subprocess.run(
        [openssl, "pkey", "-in", str(configuration.local_private_key), "-pubout"],
        check=True,
        capture_output=True,
    ).stdout
    if certificate_public_key != private_public_key:
        raise DeploymentError("TLS certificate and private key do not match")


def deployment_regression_hosts(environment: dict[str, str]) -> tuple[str, ...]:
    raw_hosts = environment.get("CID_DEPLOY_REGRESSION_HOSTS", " ".join(NON_CID_HOSTS))
    hosts = tuple(host for host in raw_hosts.replace(",", " ").split() if host)
    hostname_pattern = re.compile(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+"
    )
    if not hosts or any(hostname_pattern.fullmatch(host) is None for host in hosts):
        raise DeploymentError("CID_DEPLOY_REGRESSION_HOSTS must contain DNS hostnames")
    public_domain = required_value(environment, "CID_DEPLOY_PUBLIC_DOMAIN")
    if public_domain in hosts:
        raise DeploymentError("CID_DEPLOY_REGRESSION_HOSTS must not contain the CID hostname")
    return hosts


def render_nginx_configuration(configuration: TlsConfiguration) -> str:
    rendered = EDGE_NGINX_CONFIGURATION_PATH.read_text(encoding="utf-8")
    replacements = {
        "__CID_PUBLIC_DOMAIN__": configuration.public_domain,
        "__CID_TLS_CERTIFICATE_PATH__": str(configuration.remote_certificate),
        "__CID_TLS_PRIVATE_KEY_PATH__": str(configuration.remote_private_key),
    }
    for placeholder, value in replacements.items():
        rendered = rendered.replace(placeholder, value)
    if "__CID_" in rendered:
        raise DeploymentError("Nginx configuration contains an unresolved placeholder")
    return rendered


def rds_certificate_paths(
    environment: dict[str, str],
) -> tuple[Path, PurePosixPath] | None:
    validate_mysql_tls_environment(environment)
    local_value = environment.get("CID_DEPLOY_RDS_CA_FILE", "").strip()
    root_certificate = environment.get("CID_MYSQL_SSLROOTCERT", "").strip()
    if not local_value and not root_certificate:
        return None
    if not local_value or not root_certificate:
        raise DeploymentError(
            "CID_DEPLOY_RDS_CA_FILE and CID_MYSQL_SSLROOTCERT must be configured together"
        )
    local_path = Path(local_value)
    if not local_path.is_absolute():
        local_path = REPOSITORY_ROOT / local_path
    if not local_path.is_file():
        raise DeploymentError(f"RDS CA file does not exist: {local_path}")

    remote_path = PurePosixPath(
        environment.get("CID_DEPLOY_RDS_CA_DESTINATION", "/etc/cid-insights/aliyun-rds-ca.pem")
    )
    if remote_path.parent != PurePosixPath("/etc/cid-insights") or remote_path.name in {
        "",
        ".",
        "..",
    }:
        raise DeploymentError(
            "CID_DEPLOY_RDS_CA_DESTINATION must be a file directly under /etc/cid-insights"
        )
    if root_certificate != str(remote_path):
        raise DeploymentError("CID_MYSQL_SSLROOTCERT must equal CID_DEPLOY_RDS_CA_DESTINATION")
    return local_path, remote_path


def run_local(command: list[str], *, environment: dict[str, str] | None = None) -> None:
    subprocess.run(command, cwd=REPOSITORY_ROOT, env=environment, check=True)


def docker_command() -> str:
    executable = shutil.which("docker")
    if executable is None:
        raise DeploymentError("required local executable is unavailable: docker")
    return executable


def remove_local_release_images(docker: str, *images: str) -> None:
    subprocess.run(
        [docker, "image", "rm", *images],
        cwd=REPOSITORY_ROOT,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def build_release_archive(
    destination: Path,
    *,
    release_id: str,
    api_url: str,
    nginx_configuration: str,
    rds_ca_path: PurePosixPath | None,
    deployment_region: str,
) -> None:
    with tempfile.TemporaryDirectory(prefix="cid-insights-release-") as directory:
        bundle_root = Path(directory) / "bundle"
        bundle_root.mkdir(parents=True)
        docker = docker_command()
        api_image = f"cid-insights/api:{release_id}"
        web_image = f"cid-insights/web:{release_id}"
        image_archive = bundle_root / "images.tar"
        try:
            run_local(
                [
                    docker,
                    "build",
                    "--platform",
                    "linux/amd64",
                    "--file",
                    str(API_DOCKERFILE_PATH),
                    "--tag",
                    api_image,
                    ".",
                ]
            )
            run_local(
                [
                    docker,
                    "build",
                    "--platform",
                    "linux/amd64",
                    "--file",
                    str(WEB_DOCKERFILE_PATH),
                    "--build-arg",
                    f"VITE_CID_API_BASE_URL={api_url}",
                    "--tag",
                    web_image,
                    ".",
                ]
            )
            run_local([docker, "save", "--output", str(image_archive), api_image, web_image])
        finally:
            remove_local_release_images(docker, api_image, web_image)

        (bundle_root / "compose.production.yml").write_bytes(
            COMPOSE_CONFIGURATION_PATH.read_bytes()
        )
        if rds_ca_path is not None:
            (bundle_root / "compose.mysql-ca.yml").write_bytes(
                COMPOSE_MYSQL_CA_CONFIGURATION_PATH.read_bytes()
            )
        (bundle_root / "nginx.conf").write_bytes(NGINX_CONFIGURATION_PATH.read_bytes())
        (bundle_root / "edge-nginx.conf").write_text(
            nginx_configuration, encoding="utf-8", newline="\n"
        )
        release_entries = [
            ("CID_RELEASE_ID", release_id),
            ("CID_DEPLOY_REGION", deployment_region),
        ]
        if rds_ca_path is not None:
            release_entries.append(("CID_RDS_CA_PATH", str(rds_ca_path)))
        release_environment = render_environment_entries(release_entries)
        (bundle_root / "release.env").write_text(
            release_environment, encoding="utf-8", newline="\n"
        )
        source_revision = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPOSITORY_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        source_dirty = repository_is_dirty()
        source_fingerprint = source_tree_fingerprint()
        (bundle_root / "release-manifest.json").write_text(
            json.dumps(
                {
                    "release_id": release_id,
                    "deployment_region": deployment_region,
                    "api_url": api_url,
                    "source_revision": source_revision,
                    "source_tree_sha256": source_fingerprint,
                    "source_dirty": source_dirty,
                    "platform": "linux/amd64",
                    "images": {"api": api_image, "web": web_image},
                    "ingress": {
                        "mode": "shared_system_nginx",
                        "hostname": urlparse(api_url).hostname,
                        "upstream": "127.0.0.1:18080",
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        checksum_paths = [
            bundle_root / "compose.production.yml",
            image_archive,
            bundle_root / "nginx.conf",
            bundle_root / "edge-nginx.conf",
            bundle_root / "release-manifest.json",
            bundle_root / "release.env",
        ]
        if rds_ca_path is not None:
            checksum_paths.append(bundle_root / "compose.mysql-ca.yml")
        (bundle_root / "SHA256SUMS").write_text(
            "".join(
                f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                for path in checksum_paths
            ),
            encoding="utf-8",
            newline="\n",
        )

        with tarfile.open(destination, "w:gz") as archive:
            for path in sorted(bundle_root.rglob("*")):
                if path.is_file():
                    archive.add(path, arcname=path.relative_to(bundle_root).as_posix())


def copy_to_ecs(connection: EcsConnection, local_path: Path, remote_path: str) -> None:
    command = [
        *scp_arguments(connection),
        str(local_path),
        f"{connection.user}@{connection.host}:{remote_path}",
    ]
    for attempt in range(1, 4):
        try:
            subprocess.run(command, check=True)
            return
        except subprocess.CalledProcessError:
            if attempt == 3:
                raise
            time.sleep(attempt * 2)


def render_remote_compose_function() -> str:
    return f"""compose() {{
  compose_root=$1
  shift
  if [ -f "$compose_root/compose.mysql-ca.yml" ]; then
    docker compose --project-name {COMPOSE_PROJECT} \
      --env-file "$compose_root/release.env" \
      --file "$compose_root/compose.production.yml" \
      --file "$compose_root/compose.mysql-ca.yml" "$@"
  else
    docker compose --project-name {COMPOSE_PROJECT} \
      --env-file "$compose_root/release.env" \
      --file "$compose_root/compose.production.yml" "$@"
  fi
}}
"""


def render_remote_asset_cleanup(service_root: PurePosixPath) -> str:
    quoted_service_root = shlex.quote(str(service_root))
    return f"""cleanup_superseded_cid_assets() {{
  cleanup_service_root={quoted_service_root}
  cleanup_releases_root="$cleanup_service_root/releases"
  resolve_release_pointer() {{
    cleanup_pointer_path=$1
    if [ ! -e "$cleanup_pointer_path" ] && [ ! -L "$cleanup_pointer_path" ]; then
      return 0
    fi
    readlink -f "$cleanup_pointer_path" 2>/dev/null || true
  }}
  cleanup_current_release=$(resolve_release_pointer "$cleanup_service_root/current")
  cleanup_staged_release=$(resolve_release_pointer "$cleanup_service_root/staged")
  cleanup_previous_release=$(resolve_release_pointer "$cleanup_service_root/previous")
  for cleanup_pointer in "$cleanup_current_release" "$cleanup_staged_release" \
    "$cleanup_previous_release"; do
    [ -n "$cleanup_pointer" ] || continue
    case "$cleanup_pointer" in
      "$cleanup_releases_root"/*) ;;
      *) echo "Unsafe CID release pointer: $cleanup_pointer" >&2; return 1 ;;
    esac
  done
  for cleanup_candidate in "$cleanup_releases_root"/*; do
    [ -e "$cleanup_candidate" ] || continue
    cleanup_resolved=$(readlink -f "$cleanup_candidate")
    case "$cleanup_resolved" in
      "$cleanup_releases_root"/*) ;;
      *) echo "Unsafe CID release target: $cleanup_resolved" >&2; return 1 ;;
    esac
    if [ "$cleanup_resolved" != "$cleanup_current_release" ] \
      && [ "$cleanup_resolved" != "$cleanup_staged_release" ] \
      && [ "$cleanup_resolved" != "$cleanup_previous_release" ]; then
      rm -rf -- "$cleanup_candidate"
    fi
  done
  for cleanup_repository in cid-insights/api cid-insights/web; do
    docker image ls "$cleanup_repository" --format '{{{{.Repository}}}}:{{{{.Tag}}}}' |
      while IFS= read -r cleanup_reference; do
        [ -n "$cleanup_reference" ] || continue
        cleanup_release_id=${{cleanup_reference##*:}}
        cleanup_image_release="$cleanup_releases_root/$cleanup_release_id"
        if [ "$cleanup_image_release" != "$cleanup_current_release" ] \
          && [ "$cleanup_image_release" != "$cleanup_staged_release" ] \
          && [ "$cleanup_image_release" != "$cleanup_previous_release" ]; then
          docker image rm "$cleanup_reference" >/dev/null
        fi
      done
  done
}}
"""


def build_target_release(
    environment: dict[str, str],
    *,
    release_id: str,
    destination: Path,
) -> None:
    api_url = public_api_url(environment)
    tls_configuration = TlsConfiguration.from_environment(environment)
    certificate_paths = rds_certificate_paths(environment)
    remote_ca_path = certificate_paths[1] if certificate_paths is not None else None
    validate_tls_material(tls_configuration)
    render_remote_api_environment(environment)
    render_remote_migration_environment(environment)
    deployment_regression_hosts(environment)
    destination.parent.mkdir(parents=True, exist_ok=True)
    build_release_archive(
        destination,
        release_id=release_id,
        api_url=api_url,
        nginx_configuration=render_nginx_configuration(tls_configuration),
        rds_ca_path=remote_ca_path,
        deployment_region=environment["CID_DEPLOY_REGION"],
    )


def stage_built_release(
    connection: EcsConnection,
    *,
    release_id: str,
    archive_path: Path,
) -> tuple[str, str]:
    remote_archive = f"/tmp/cid-insights-{release_id}.tar.gz"
    copy_to_ecs(connection, archive_path, remote_archive)

    release_root = connection.service_root / "releases" / release_id
    quoted_release_root = shlex.quote(str(release_root))
    quoted_service_root = shlex.quote(str(connection.service_root))
    cleanup_script = render_remote_asset_cleanup(connection.service_root)
    compose_function = render_remote_compose_function()
    script = f"""set -eu
{cleanup_script}
{compose_function}
test ! -e {quoted_release_root}
stage_complete=false
cleanup_incomplete_stage() {{
  rm -f {shlex.quote(remote_archive)}
  if [ "$stage_complete" != true ]; then
    rm -rf -- {quoted_release_root}
    docker image rm cid-insights/api:{release_id} cid-insights/web:{release_id} \
      >/dev/null 2>&1 || true
  fi
}}
trap cleanup_incomplete_stage EXIT INT TERM
install -d -m 0750 -o root -g cid-insights {quoted_release_root}
tar -xzf {shlex.quote(remote_archive)} -C {quoted_release_root}
(cd {quoted_release_root} && sha256sum --check SHA256SUMS)
docker load --input {quoted_release_root}/images.tar >/dev/null
docker image inspect cid-insights/api:{release_id} cid-insights/web:{release_id} >/dev/null
compose {quoted_release_root} config --no-interpolate --quiet
rm -f {quoted_release_root}/images.tar
chown -R root:cid-insights {quoted_release_root}
chmod -R g+rX,o-rwx {quoted_release_root}
ln -sfnT {quoted_release_root} {quoted_service_root}/staged
cleanup_superseded_cid_assets
stage_complete=true
cleanup_incomplete_stage
trap - EXIT INT TERM
printf 'release={release_id} staged\n'
"""
    run_ssh_script(connection, script)
    return release_id, str(release_root)


def stage_release(
    connection: EcsConnection,
    environment: dict[str, str],
    *,
    release_id: str | None = None,
) -> tuple[str, str]:
    release_id = release_id or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    with tempfile.TemporaryDirectory(prefix="cid-insights-deploy-") as directory:
        archive_path = Path(directory) / "release.tar.gz"
        build_target_release(
            environment,
            release_id=release_id,
            destination=archive_path,
        )
        return stage_built_release(
            connection,
            release_id=release_id,
            archive_path=archive_path,
        )


def activate_staged_release(
    connection: EcsConnection,
    environment: dict[str, str],
    *,
    release_id: str,
    release_root: str,
    retain_previous: bool,
) -> None:
    api_environment = render_remote_api_environment(environment)
    migration_environment = render_remote_migration_environment(environment)
    certificate_paths = rds_certificate_paths(environment)
    tls_configuration = TlsConfiguration.from_environment(environment)
    remote_upload_directory = f"/tmp/cid-insights-deploy-{release_id}"
    remote_api_environment = f"{remote_upload_directory}/api.env"
    remote_migration_environment = f"{remote_upload_directory}/migration.env"
    remote_ca_upload = f"{remote_upload_directory}/rds-ca.pem"
    remote_tls_certificate_upload = f"{remote_upload_directory}/tls.pem"
    remote_tls_private_key_upload = f"{remote_upload_directory}/tls.key"
    run_ssh_script(
        connection,
        f"install -d -m 0700 -o root -g root {shlex.quote(remote_upload_directory)}\n",
    )
    with tempfile.TemporaryDirectory(prefix="cid-insights-api-env-") as directory:
        api_environment_path = Path(directory) / "api.env"
        migration_environment_path = Path(directory) / "migration.env"
        api_environment_path.write_text(api_environment, encoding="utf-8", newline="\n")
        migration_environment_path.write_text(migration_environment, encoding="utf-8", newline="\n")
        os.chmod(api_environment_path, 0o600)
        os.chmod(migration_environment_path, 0o600)
        copy_to_ecs(connection, api_environment_path, remote_api_environment)
        copy_to_ecs(connection, migration_environment_path, remote_migration_environment)
        if certificate_paths is not None:
            copy_to_ecs(connection, certificate_paths[0], remote_ca_upload)
        copy_to_ecs(connection, tls_configuration.local_certificate, remote_tls_certificate_upload)
        copy_to_ecs(connection, tls_configuration.local_private_key, remote_tls_private_key_upload)

    service_root = str(connection.service_root)
    container_health_template = (
        "{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}"
    )
    public_domain = shlex.quote(tls_configuration.public_domain)
    cleanup_script = render_remote_asset_cleanup(connection.service_root)
    compose_function = render_remote_compose_function()
    ca_install_script = ""
    if certificate_paths is not None:
        ca_install_script = (
            f"install -m 0644 -o root -g root {shlex.quote(remote_ca_upload)} "
            f"{shlex.quote(str(certificate_paths[1]))}"
        )
    retain_previous_value = "true" if retain_previous else "false"
    deployment_region = shlex.quote(environment["CID_DEPLOY_REGION"])
    regression_host_values = deployment_regression_hosts(environment)
    regression_hosts = " ".join(shlex.quote(host) for host in regression_host_values)
    regression_hosts_file = shlex.quote(" ".join(regression_host_values))
    script = f"""set -eu
{cleanup_script}
{compose_function}
cleanup_uploads() {{
  rm -rf {shlex.quote(remote_upload_directory)}
}}
trap cleanup_uploads EXIT INT TERM
install -d -m 0750 -o root -g cid-insights /etc/cid-insights
{ca_install_script}
install -d -m 0700 -o root -g root {shlex.quote(str(TLS_DIRECTORY))}
install -m 0644 -o root -g root {shlex.quote(remote_tls_certificate_upload)} \
  {shlex.quote(str(tls_configuration.remote_certificate))}
install -m 0600 -o root -g root {shlex.quote(remote_tls_private_key_upload)} \
  {shlex.quote(str(tls_configuration.remote_private_key))}
install -m 0600 -o root -g root {shlex.quote(remote_api_environment)} /etc/cid-insights/api.env
install -m 0600 -o root -g root {shlex.quote(remote_migration_environment)} \
  /etc/cid-insights/migration.env
previous_release=$(readlink -f {shlex.quote(service_root)}/current 2>/dev/null || true)
edge_configuration=/etc/nginx/conf.d/cid-insights.conf
edge_backup={shlex.quote(remote_upload_directory)}/previous-cid-insights.conf
main_configuration=/etc/nginx/nginx.conf
main_backup={shlex.quote(remote_upload_directory)}/previous-nginx.conf
edge_existed=false
main_migrated=false
legacy_active=false
if systemctl is-active --quiet nginx || systemctl is-active --quiet cid-insights-api; then
  legacy_active=true
fi
if [ -f "$edge_configuration" ]; then
  cp -a "$edge_configuration" "$edge_backup"
  edge_existed=true
fi
restore_edge_configuration() {{
  if [ "$edge_existed" = true ]; then
    cp -a "$edge_backup" "$edge_configuration"
  else
    rm -f "$edge_configuration"
  fi
  if [ "$main_migrated" = true ]; then
    cp -a "$main_backup" "$main_configuration"
  fi
}}
if grep -q 'root /srv/cid-insights/current/web;' "$main_configuration" \
  && grep -q 'server_name {tls_configuration.public_domain};' "$main_configuration"; then
  if [ ! -f /etc/nginx/nginx.conf.pre-cid-insights ]; then
    echo 'CID-owned legacy Nginx main configuration has no recoverable shared base' >&2
    exit 1
  fi
  cp -a "$main_configuration" "$main_backup"
  install -m 0644 -o root -g root /etc/nginx/nginx.conf.pre-cid-insights \
    "$main_configuration"
  main_migrated=true
fi
install -d -m 0755 -o root -g root /etc/nginx/conf.d
install -m 0644 -o root -g root {shlex.quote(release_root)}/edge-nginx.conf \
  "$edge_configuration"
if ! nginx -t; then
  restore_edge_configuration
  exit 1
fi
previous_uses_shared_edge=false
if [ -n "$previous_release" ] && [ -f "$previous_release/compose.production.yml" ] \
  && grep -q '127.0.0.1:18080:80' "$previous_release/compose.production.yml"; then
  previous_uses_shared_edge=true
fi
rollback() {{
  compose {shlex.quote(release_root)} down --remove-orphans >/dev/null 2>&1 || true
  restore_edge_configuration
  if [ -n "$previous_release" ] && [ -f "$previous_release/compose.production.yml" ]; then
    if [ "$previous_uses_shared_edge" = true ]; then
      compose "$previous_release" up --detach --remove-orphans api web || true
      systemctl enable --now nginx >/dev/null 2>&1 || true
      nginx -t >/dev/null 2>&1 && systemctl reload nginx >/dev/null 2>&1 || true
    else
      systemctl stop nginx >/dev/null 2>&1 || true
      compose "$previous_release" up --detach --remove-orphans api web || true
    fi
  elif [ "$legacy_active" = true ]; then
    systemctl enable nginx cid-insights-api >/dev/null 2>&1 || true
    systemctl restart cid-insights-api nginx || true
  fi
}}
compose {shlex.quote(release_root)} run --rm --no-deps --interactive=false -T \
  migration cid-insights-product database-migrate
if ! compose {shlex.quote(release_root)} up --detach --remove-orphans api web; then
  rollback
  exit 1
fi
if ! systemctl enable --now nginx; then
  rollback
  exit 1
fi
if ! nginx -t || ! systemctl reload nginx; then
  rollback
  exit 1
fi
healthy=false
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  api_health=$(docker inspect --format {shlex.quote(container_health_template)} \
    {COMPOSE_PROJECT}-api-1 2>/dev/null || true)
  web_health=$(docker inspect --format {shlex.quote(container_health_template)} \
    {COMPOSE_PROJECT}-web-1 2>/dev/null || true)
  if [ "$api_health" = healthy ] && [ "$web_health" = healthy ] \
    && systemctl is-active --quiet nginx \
    && curl -fsS --max-time 5 http://127.0.0.1:18080/healthz >/dev/null \
    && curl -fsS --max-time 5 --resolve {public_domain}:443:127.0.0.1 \
      https://{public_domain}/healthz >/dev/null; then
    healthy=true
    break
  fi
  sleep 2
done
if [ "$healthy" != true ]; then
  compose {shlex.quote(release_root)} ps >&2 || true
  compose {shlex.quote(release_root)} logs --tail 50 api web >&2 || true
  rollback
  exit 1
fi
for non_cid_host in {regression_hosts}; do
  response_headers=$(curl -ksS -D - -o /dev/null --max-time 5 \
    --resolve "$non_cid_host:443:127.0.0.1" "https://$non_cid_host/" || true)
  if [ -z "$response_headers" ] \
    || printf '%s' "$response_headers" | grep -qi '^X-CID-Insights:'; then
    echo "non-CID hostname routed to CID: $non_cid_host" >&2
    rollback
    exit 1
  fi
done
unknown_http_status=$(curl -sS -o /dev/null -w '%{{http_code}}' --max-time 5 \
  -H 'Host: {UNKNOWN_REGRESSION_HOST}' http://127.0.0.1/ 2>/dev/null || true)
if [ "$unknown_http_status" != 000 ] && [ "$unknown_http_status" != 444 ]; then
  echo 'shared Nginx did not reject an unknown HTTP Host' >&2
  rollback
  exit 1
fi
if curl -ksS -o /dev/null --max-time 5 \
  --resolve {UNKNOWN_REGRESSION_HOST}:443:127.0.0.1 \
  https://{UNKNOWN_REGRESSION_HOST}/ 2>/dev/null; then
  echo 'shared Nginx did not reject an unknown HTTPS SNI' >&2
  rollback
  exit 1
fi
if [ {retain_previous_value} = true ] && [ -n "$previous_release" ]; then
  ln -sfnT "$previous_release" {shlex.quote(service_root)}/previous
else
  rm -f {shlex.quote(service_root)}/previous
fi
ln -sfnT {shlex.quote(release_root)} {shlex.quote(service_root)}/current
printf '%s\n' {public_domain} > /etc/cid-insights/public-domain
printf '%s\n' {deployment_region} > /etc/cid-insights/deployment-region
printf '%s\n' {regression_hosts_file} > /etc/cid-insights/regression-hosts
chmod 0644 /etc/cid-insights/public-domain
chmod 0644 /etc/cid-insights/deployment-region /etc/cid-insights/regression-hosts
systemctl enable nginx >/dev/null 2>&1 || true
systemctl disable --now cid-insights-api >/dev/null 2>&1 || true
rm -f {shlex.quote(service_root)}/staged
cleanup_superseded_cid_assets
printf 'release={release_id} deployed\n'
"""
    run_ssh_script(connection, script)


def deploy_release(connection: EcsConnection, environment: dict[str, str]) -> None:
    require_clean_repository_for_deployment()
    release_id, release_root = stage_release(connection, environment)
    activate_staged_release(
        connection,
        environment,
        release_id=release_id,
        release_root=release_root,
        retain_previous=False,
    )


def finalize_transaction(connection: EcsConnection) -> None:
    cleanup_script = render_remote_asset_cleanup(connection.service_root)
    service_root = shlex.quote(str(connection.service_root))
    run_ssh_script(
        connection,
        f"""set -eu
{cleanup_script}
rm -f {service_root}/previous {service_root}/staged
cleanup_superseded_cid_assets
printf 'deployment transaction finalized\n'
""",
    )


def rollback_transaction(connection: EcsConnection) -> None:
    compose_function = render_remote_compose_function()
    service_root = shlex.quote(str(connection.service_root))
    public_domain_path = "/etc/cid-insights/public-domain"
    script = f"""set -eu
{compose_function}
test -L {service_root}/previous
previous_release=$(readlink -f {service_root}/previous)
current_release=$(readlink -f {service_root}/current)
test -f "$previous_release/compose.production.yml"
compose "$current_release" down --remove-orphans >/dev/null 2>&1 || true
install -m 0644 -o root -g root "$previous_release/edge-nginx.conf" \
  /etc/nginx/conf.d/cid-insights.conf
compose "$previous_release" up --detach --remove-orphans api web
nginx -t
systemctl enable --now nginx
systemctl reload nginx
public_domain=$(cat {public_domain_path})
healthy=false
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  if curl -fsS --max-time 5 --resolve "$public_domain:443:127.0.0.1" \
    "https://$public_domain/healthz" >/dev/null; then
    healthy=true
    break
  fi
  sleep 2
done
test "$healthy" = true
ln -sfnT "$previous_release" {service_root}/current
rm -f {service_root}/previous {service_root}/staged
printf 'release=%s restored\n' "$(basename "$previous_release")"
"""
    run_ssh_script(connection, script)


def deploy_all_targets(targets: dict[str, tuple[EcsConnection, dict[str, str]]]) -> None:
    if tuple(targets) != DEPLOYMENT_TARGETS:
        raise DeploymentError("dual-region deployment requires cn and global targets")
    require_clean_repository_for_deployment()
    batch_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    staged: dict[str, tuple[str, str]] = {}
    for _target, (connection, _environment) in targets.items():
        ecs_preflight(connection)
    with tempfile.TemporaryDirectory(prefix="cid-insights-dual-region-") as directory:
        archives: dict[str, Path] = {}
        for target, (_connection, environment) in targets.items():
            release_id = f"{batch_id}-{target}"
            archive_path = Path(directory) / f"{release_id}.tar.gz"
            build_target_release(
                environment,
                release_id=release_id,
                destination=archive_path,
            )
            archives[target] = archive_path
        for target, (connection, _environment) in targets.items():
            staged[target] = stage_built_release(
                connection,
                release_id=f"{batch_id}-{target}",
                archive_path=archives[target],
            )

    activated: list[str] = []
    try:
        for target, (connection, environment) in targets.items():
            release_id, release_root = staged[target]
            activate_staged_release(
                connection,
                environment,
                release_id=release_id,
                release_root=release_root,
                retain_previous=True,
            )
            activated.append(target)
    except Exception as deployment_error:
        rollback_failures: list[str] = []
        for target in reversed(activated):
            try:
                rollback_transaction(targets[target][0])
            except Exception:
                rollback_failures.append(target)
        if rollback_failures:
            raise DeploymentError(
                "dual-region deployment failed and compensation requires attention: "
                + ", ".join(rollback_failures)
            ) from deployment_error
        raise

    for connection, _environment in targets.values():
        finalize_transaction(connection)
    print(f"dual-region release batch={batch_id} deployed and finalized")


def origin_smoke(connection: EcsConnection, environment: dict[str, str]) -> None:
    public_domain = shlex.quote(required_value(environment, "CID_DEPLOY_PUBLIC_DOMAIN"))
    expected_region = shlex.quote(environment["CID_DEPLOY_REGION"])
    service_root = shlex.quote(str(connection.service_root))
    script = f"""set -eu
test "$(cat /etc/cid-insights/deployment-region)" = {expected_region}
test -L {service_root}/current
curl -fsS --max-time 10 --resolve {public_domain}:443:127.0.0.1 \
  https://{public_domain}/healthz >/dev/null
curl -fsS --max-time 10 --resolve {public_domain}:443:127.0.0.1 \
  https://{public_domain}/api/v1/web-releases/current >/dev/null
status=$(curl -sS -o /dev/null -w '%{{http_code}}' --max-time 10 \
  --resolve {public_domain}:443:127.0.0.1 -X POST \
  https://{public_domain}/api/v1/submissions/raw-snapshots)
case "$status" in 401|403) ;; *) echo "unauthenticated write returned $status" >&2; exit 1 ;; esac
printf 'origin=%s region=%s smoke=healthy\n' {public_domain} {expected_region}
"""
    run_ssh_script(connection, script)


def database_migrate(connection: EcsConnection) -> None:
    run_remote_database_command(connection, "database-migrate")


def database_status(connection: EcsConnection) -> None:
    run_remote_database_command(connection, "database-status")


def run_remote_database_command(connection: EcsConnection, command: str) -> None:
    legacy_commands = {
        "database-migrate": "mysql-migrate",
        "database-status": "mysql-status",
    }
    if command not in legacy_commands:
        raise DeploymentError(f"unsupported remote database command: {command}")
    legacy_command = legacy_commands[command]
    service_root = shlex.quote(str(connection.service_root))
    compose_function = render_remote_compose_function()
    script = f"""set -eu
{compose_function}
test -L {service_root}/current
release=$(readlink -f {service_root}/current)
test -f /etc/cid-insights/migration.env
if [ -f "$release/compose.production.yml" ]; then
  compose "$release" run --rm --no-deps \
    --interactive=false -T migration \
    sh -c 'if command -v cid-insights-product >/dev/null 2>&1; then \
      exec cid-insights-product {command}; \
    else exec cid-insights {legacy_command}; fi'
else
  set -a
  . /etc/cid-insights/migration.env
  set +a
  if [ -x "$release/venv/bin/cid-insights-product" ]; then
    "$release/venv/bin/cid-insights-product" {command}
  else
    "$release/venv/bin/cid-insights" {legacy_command}
  fi
fi
"""
    run_ssh_script(connection, script)


def create_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Operate the CID Insights ECS deployment.")
    parser.add_argument(
        "action",
        choices=(
            "preflight",
            "bootstrap",
            "configure-tls",
            "build",
            "stage",
            "deploy",
            "status",
            "smoke",
            "migrate",
            "database-status",
        ),
    )
    parser.add_argument("--target", choices=(*DEPLOYMENT_TARGETS, "all"), default="cn")
    return parser


def main() -> int:
    arguments = create_argument_parser().parse_args()
    selected_targets = DEPLOYMENT_TARGETS if arguments.target == "all" else (arguments.target,)
    targets: dict[str, tuple[EcsConnection, dict[str, str]]] = {}
    for target in selected_targets:
        environment = load_target_environment(target)
        targets[target] = (EcsConnection.from_environment(environment), environment)

    if arguments.action == "deploy" and arguments.target == "all":
        deploy_all_targets(targets)
        return 0
    if arguments.action == "build":
        batch_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        for target, (_connection, environment) in targets.items():
            release_id = f"{batch_id}-{target}"
            destination = REPOSITORY_ROOT / ".local/releases" / f"{release_id}.tar.gz"
            build_target_release(
                environment,
                release_id=release_id,
                destination=destination,
            )
            print(f"target={target} release={release_id} artifact={destination}")
        return 0

    for target, (connection, environment) in targets.items():
        print(f"target={target} action={arguments.action}")
        if arguments.action == "preflight":
            deployment_doctor(connection, environment)
        elif arguments.action == "bootstrap":
            ecs_bootstrap(connection)
        elif arguments.action == "configure-tls":
            configure_tls_ingress(connection, environment)
        elif arguments.action == "stage":
            stage_release(connection, environment)
        elif arguments.action == "deploy":
            deploy_release(connection, environment)
        elif arguments.action == "status":
            ecs_status(connection)
        elif arguments.action == "smoke":
            origin_smoke(connection, environment)
        elif arguments.action == "migrate":
            database_migrate(connection)
        elif arguments.action == "database-status":
            database_status(connection)
        else:
            raise AssertionError(f"unhandled deployment action: {arguments.action}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (DeploymentError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"CID Insights deployment error: {error}") from error
