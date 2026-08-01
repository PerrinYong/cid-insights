"""Owner-controlled ECS deployment using local-only configuration and native SSH."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
LOCAL_ENV_PATH = REPOSITORY_ROOT / ".local/production.env"
BOOTSTRAP_SCRIPT_PATH = REPOSITORY_ROOT / "deploy/bootstrap-ecs.sh"
STATUS_SCRIPT_PATH = REPOSITORY_ROOT / "deploy/status-ecs.sh"
SYSTEMD_UNIT_PATH = REPOSITORY_ROOT / "deploy/cid-insights-api.service"
NGINX_CONFIGURATION_PATH = REPOSITORY_ROOT / "deploy/nginx.conf"
TLS_DIRECTORY = PurePosixPath("/etc/cid-insights/tls")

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
    "CID_MYSQL_SSLROOTCERT",
    "CID_MYSQL_CONNECT_TIMEOUT_SECONDS",
    "CID_API_WRITE_TOKEN",
    "CID_API_CORS_ORIGINS",
    "CID_API_MAX_UPLOAD_BYTES",
)
REMOTE_MIGRATION_SOURCE_KEYS = (
    "CID_MYSQL_MIGRATION_DSN",
    "CID_MYSQL_SSLMODE",
    "CID_MYSQL_SSLROOTCERT",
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


def required_value(environment: dict[str, str], name: str) -> str:
    value = environment.get(name, "").strip()
    if not value:
        raise DeploymentError(f"{name} is required in {LOCAL_ENV_PATH}")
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
        if any(character in public_domain for character in "/:@") or "." not in public_domain:
            raise DeploymentError("CID_DEPLOY_PUBLIC_DOMAIN must be a DNS hostname")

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
    command = (
        'set -eu; test "$(id -u)" -eq 0; command -v dnf >/dev/null; '
        "test \"$(df -Pk / | awk 'NR == 2 {print $4}')\" -ge 4194304; "
        "if ss -lntH | awk '{print $4}' | grep -q ':80$' "
        "&& ! systemctl is-active --quiet nginx; then "
        "echo 'TCP port 80 is occupied by a non-Nginx service' >&2; exit 1; fi; "
        "if ss -lntH | awk '{print $4}' | grep -q ':443$' "
        "&& ! systemctl is-active --quiet nginx; then "
        "echo 'TCP port 443 is occupied by a non-Nginx service' >&2; exit 1; fi; "
        "printf 'ECS deployment preflight passed.\\n'"
    )
    subprocess.run([*ssh_arguments(connection), command], check=True)


def ecs_bootstrap(connection: EcsConnection) -> None:
    run_ssh_script(connection, BOOTSTRAP_SCRIPT_PATH.read_text(encoding="utf-8"))


def ecs_status(connection: EcsConnection) -> None:
    run_ssh_script(connection, STATUS_SCRIPT_PATH.read_text(encoding="utf-8"))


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
    return render_environment_entries([(name, environment[name]) for name in REMOTE_API_ENV_KEYS])


def render_remote_migration_environment(environment: dict[str, str]) -> str:
    missing = [
        name for name in REMOTE_MIGRATION_SOURCE_KEYS if not environment.get(name, "").strip()
    ]
    if missing:
        raise DeploymentError(
            "production migration environment is incomplete: " + ", ".join(missing)
        )
    entries = [("CID_MYSQL_DSN", environment["CID_MYSQL_MIGRATION_DSN"])]
    entries.extend((name, environment[name]) for name in REMOTE_MIGRATION_SOURCE_KEYS[1:])
    return render_environment_entries(entries)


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


def render_nginx_configuration(configuration: TlsConfiguration) -> str:
    rendered = NGINX_CONFIGURATION_PATH.read_text(encoding="utf-8")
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


def rds_certificate_paths(environment: dict[str, str]) -> tuple[Path, PurePosixPath]:
    local_value = required_value(environment, "CID_DEPLOY_RDS_CA_FILE")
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
    if environment.get("CID_MYSQL_SSLROOTCERT", "").strip() != str(remote_path):
        raise DeploymentError("CID_MYSQL_SSLROOTCERT must equal CID_DEPLOY_RDS_CA_DESTINATION")
    return local_path, remote_path


def run_local(command: list[str], *, environment: dict[str, str] | None = None) -> None:
    subprocess.run(command, cwd=REPOSITORY_ROOT, env=environment, check=True)


def npm_command() -> str:
    executable_name = "npm.cmd" if os.name == "nt" else "npm"
    executable = shutil.which(executable_name)
    if executable is None:
        raise DeploymentError(f"required local executable is unavailable: {executable_name}")
    return executable


def build_release_archive(
    destination: Path,
    *,
    release_id: str,
    api_url: str,
    nginx_configuration: str,
) -> None:
    with tempfile.TemporaryDirectory(prefix="cid-insights-release-") as directory:
        bundle_root = Path(directory) / "bundle"
        package_root = bundle_root / "package"
        web_root = bundle_root / "web"
        package_root.mkdir(parents=True)

        run_local(["uv", "build", "--wheel", "--out-dir", str(package_root)])
        requirements_path = bundle_root / "requirements.txt"
        run_local(
            [
                "uv",
                "export",
                "--quiet",
                "--frozen",
                "--no-dev",
                "--no-emit-project",
                "--no-header",
                "--output-file",
                str(requirements_path),
            ]
        )
        web_environment = os.environ.copy()
        web_environment["VITE_CID_API_BASE_URL"] = api_url
        npm = npm_command()
        run_local([npm, "--prefix", "apps/web", "ci"], environment=web_environment)
        run_local([npm, "--prefix", "apps/web", "run", "build"], environment=web_environment)

        source_web_root = REPOSITORY_ROOT / "apps/web/dist"
        for source_path in source_web_root.rglob("*"):
            if not source_path.is_file() or source_path.suffix == ".map":
                continue
            relative_path = source_path.relative_to(source_web_root)
            destination_path = web_root / relative_path
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            destination_path.write_bytes(source_path.read_bytes())

        deploy_root = bundle_root / "deploy"
        deploy_root.mkdir()
        (deploy_root / SYSTEMD_UNIT_PATH.name).write_bytes(SYSTEMD_UNIT_PATH.read_bytes())
        (deploy_root / NGINX_CONFIGURATION_PATH.name).write_text(
            nginx_configuration, encoding="utf-8", newline="\n"
        )
        wheel_paths = list(package_root.glob("*.whl"))
        if len(wheel_paths) != 1 or not (web_root / "index.html").is_file():
            raise DeploymentError("release build did not produce exactly one wheel and Web index")
        wheel_sha256 = hashlib.sha256(wheel_paths[0].read_bytes()).hexdigest()
        (bundle_root / "release-manifest.json").write_text(
            json.dumps(
                {
                    "release_id": release_id,
                    "api_url": api_url,
                    "wheel": wheel_paths[0].name,
                    "wheel_sha256": wheel_sha256,
                    "dependencies": "uv.lock",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        with tarfile.open(destination, "w:gz") as archive:
            for path in sorted(bundle_root.rglob("*")):
                if path.is_file():
                    archive.add(path, arcname=path.relative_to(bundle_root).as_posix())


def copy_to_ecs(connection: EcsConnection, local_path: Path, remote_path: str) -> None:
    subprocess.run(
        [
            *scp_arguments(connection),
            str(local_path),
            f"{connection.user}@{connection.host}:{remote_path}",
        ],
        check=True,
    )


def stage_release(connection: EcsConnection, environment: dict[str, str]) -> tuple[str, str]:
    api_url = public_api_url(environment)
    tls_configuration = TlsConfiguration.from_environment(environment)
    validate_tls_material(tls_configuration)
    release_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    remote_archive = f"/tmp/cid-insights-{release_id}.tar.gz"
    with tempfile.TemporaryDirectory(prefix="cid-insights-deploy-") as directory:
        archive_path = Path(directory) / "release.tar.gz"
        build_release_archive(
            archive_path,
            release_id=release_id,
            api_url=api_url,
            nginx_configuration=render_nginx_configuration(tls_configuration),
        )
        copy_to_ecs(connection, archive_path, remote_archive)

    release_root = connection.service_root / "releases" / release_id
    quoted_release_root = shlex.quote(str(release_root))
    quoted_service_root = shlex.quote(str(connection.service_root))
    index_url = shlex.quote(
        environment.get("CID_DEPLOY_PYPI_INDEX_URL", "https://mirrors.aliyun.com/pypi/simple/")
    )
    script = f"""set -eu
install -d -m 0750 -o root -g cid-insights {quoted_release_root}
tar -xzf {shlex.quote(remote_archive)} -C {quoted_release_root}
/opt/cid-insights/python/bin/python3.12 -m venv {quoted_release_root}/venv
wheel=$(find {quoted_release_root}/package -maxdepth 1 -type f -name '*.whl' -print -quit)
test -n "$wheel"
expected_wheel_sha=$(/opt/cid-insights/python/bin/python3.12 -c \
  'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["wheel_sha256"])' \
  {quoted_release_root}/release-manifest.json)
actual_wheel_sha=$(sha256sum "$wheel" | awk '{{print $1}}')
test "$actual_wheel_sha" = "$expected_wheel_sha"
{quoted_release_root}/venv/bin/python -m pip install --disable-pip-version-check \
  --cache-dir /var/cache/cid-insights/pip --index-url {index_url} \
  --require-hashes -r {quoted_release_root}/requirements.txt
{quoted_release_root}/venv/bin/python -m pip install --disable-pip-version-check \
  --no-deps "$wheel"
{quoted_release_root}/venv/bin/python -c 'import cid_insights_api, cid_insights'
chown -R root:cid-insights {quoted_release_root}
chmod -R g+rX,o-rwx {quoted_release_root}
ln -sfnT {quoted_release_root} {quoted_service_root}/staged
rm -f {shlex.quote(remote_archive)}
printf 'release={release_id} staged\n'
"""
    run_ssh_script(connection, script)
    return release_id, str(release_root)


def deploy_release(connection: EcsConnection, environment: dict[str, str]) -> None:
    api_environment = render_remote_api_environment(environment)
    migration_environment = render_remote_migration_environment(environment)
    local_ca_path, remote_ca_path = rds_certificate_paths(environment)
    tls_configuration = TlsConfiguration.from_environment(environment)
    release_id, release_root = stage_release(connection, environment)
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
        copy_to_ecs(connection, local_ca_path, remote_ca_upload)
        copy_to_ecs(connection, tls_configuration.local_certificate, remote_tls_certificate_upload)
        copy_to_ecs(connection, tls_configuration.local_private_key, remote_tls_private_key_upload)

    service_root = str(connection.service_root)
    script = f"""set -eu
cleanup_uploads() {{
  rm -rf {shlex.quote(remote_upload_directory)}
}}
trap cleanup_uploads EXIT INT TERM
install -d -m 0750 -o root -g cid-insights /etc/cid-insights
install -m 0640 -o root -g cid-insights {shlex.quote(remote_ca_upload)} \
  {shlex.quote(str(remote_ca_path))}
install -d -m 0700 -o root -g root {shlex.quote(str(TLS_DIRECTORY))}
install -m 0644 -o root -g root {shlex.quote(remote_tls_certificate_upload)} \
  {shlex.quote(str(tls_configuration.remote_certificate))}
install -m 0600 -o root -g root {shlex.quote(remote_tls_private_key_upload)} \
  {shlex.quote(str(tls_configuration.remote_private_key))}
install -m 0600 -o root -g root {shlex.quote(remote_api_environment)} /etc/cid-insights/api.env
install -m 0600 -o root -g root {shlex.quote(remote_migration_environment)} \
  /etc/cid-insights/migration.env
set -a
. /etc/cid-insights/migration.env
set +a
{shlex.quote(release_root)}/venv/bin/cid-insights mysql-migrate
install -m 0644 {shlex.quote(release_root)}/deploy/cid-insights-api.service \
  /etc/systemd/system/cid-insights-api.service
if [ ! -f /etc/nginx/nginx.conf.pre-cid-insights ]; then
  cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.pre-cid-insights
fi
install -m 0644 {shlex.quote(release_root)}/deploy/nginx.conf /etc/nginx/nginx.conf
previous_release=$(readlink -f {shlex.quote(service_root)}/current 2>/dev/null || true)
systemctl daemon-reload
nginx -t
ln -sfnT {shlex.quote(release_root)} {shlex.quote(service_root)}/current
systemctl enable cid-insights-api nginx >/dev/null
if ! systemctl restart cid-insights-api || ! systemctl restart nginx; then
  if [ -n "$previous_release" ] && [ -d "$previous_release" ]; then
    ln -sfnT "$previous_release" {shlex.quote(service_root)}/current
    systemctl restart cid-insights-api nginx || true
  else
    systemctl stop cid-insights-api nginx || true
  fi
  exit 1
fi
healthy=false
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  if curl -fsS --max-time 5 http://127.0.0.1:8080/health >/dev/null \
    && curl -fsS --max-time 5 http://127.0.0.1/healthz >/dev/null; then
    healthy=true
    break
  fi
  sleep 2
done
if [ "$healthy" != true ]; then
  journalctl -u cid-insights-api -n 30 --no-pager >&2 || true
  if [ -n "$previous_release" ] && [ -d "$previous_release" ]; then
    ln -sfnT "$previous_release" {shlex.quote(service_root)}/current
    systemctl restart cid-insights-api nginx || true
  else
    systemctl stop cid-insights-api nginx || true
  fi
  exit 1
fi
rm -f {shlex.quote(service_root)}/staged
printf 'release={release_id} deployed\n'
"""
    run_ssh_script(connection, script)


def database_migrate(connection: EcsConnection) -> None:
    run_remote_database_command(connection, "mysql-migrate")


def database_status(connection: EcsConnection) -> None:
    run_remote_database_command(connection, "mysql-status")


def run_remote_database_command(connection: EcsConnection, command: str) -> None:
    if command not in {"mysql-migrate", "mysql-status"}:
        raise DeploymentError(f"unsupported remote database command: {command}")
    service_root = shlex.quote(str(connection.service_root))
    script = f"""set -eu
test -L {service_root}/current
test -f /etc/cid-insights/migration.env
set -a
. /etc/cid-insights/migration.env
set +a
{service_root}/current/venv/bin/cid-insights {command}
"""
    run_ssh_script(connection, script)


def create_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Operate the CID Insights ECS deployment.")
    parser.add_argument(
        "action",
        choices=(
            "preflight",
            "bootstrap",
            "stage",
            "deploy",
            "status",
            "migrate",
            "database-status",
        ),
    )
    return parser


def main() -> int:
    arguments = create_argument_parser().parse_args()
    environment = load_environment()
    connection = EcsConnection.from_environment(environment)
    actions = {
        "preflight": lambda: ecs_preflight(connection),
        "bootstrap": lambda: ecs_bootstrap(connection),
        "stage": lambda: stage_release(connection, environment),
        "deploy": lambda: deploy_release(connection, environment),
        "status": lambda: ecs_status(connection),
        "migrate": lambda: database_migrate(connection),
        "database-status": lambda: database_status(connection),
    }
    actions[arguments.action]()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (DeploymentError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"CID Insights deployment error: {error}") from error
