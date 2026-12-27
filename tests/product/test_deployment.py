from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


def _load_deployment_module():
    path = Path(__file__).resolve().parents[2] / "scripts/deployment.py"
    spec = importlib.util.spec_from_file_location("cid_insights_deployment", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_private_ingestion_is_pinned_and_restores_origin(monkeypatch, tmp_path):
    from io import BytesIO
    from unittest.mock import MagicMock

    deployment = _load_deployment_module()
    settings = {
        "CID_DEPLOY_REGION": "cn",
        "CID_DEPLOY_PUBLIC_DOMAIN": "example.invalid",
        "CID_API_BASE_URL": "https://example.invalid",
        "CID_API_CONNECT_IP": "192.0.2.1",
        "CID_WEB_ORIGIN_IP": "192.0.2.1",
        "CID_DEPLOY_HOST": "192.0.2.1",
        "CID_DEPLOY_USER": "test",
        "CID_DEPLOY_KNOWN_HOSTS": str(tmp_path / "hosts"),
        "CID_DEPLOY_SSH_KEY": str(tmp_path / "key"),
    }
    for name in ("hosts", "key"):
        (tmp_path / name).touch()
    monkeypatch.setenv("CID_API_CONNECT_IP", "192.0.2.1")
    monkeypatch.setenv("CID_API_WRITE_TOKEN", "not-for-ssh")
    popen = MagicMock()
    channel = popen.return_value.__enter__.return_value
    channel.stdout = BytesIO(b"ready\n")
    channel.poll.return_value = None
    monkeypatch.setattr(deployment.subprocess, "Popen", popen)
    with (
        pytest.raises(deployment.DeploymentError, match="matching CN"),
        deployment.private_submission_channel({**settings, "CID_DEPLOY_HOST": "192.0.2.2"}),
    ):
        pytest.fail()
    popen.assert_not_called()
    with (
        pytest.raises(RuntimeError, match="interrupted"),
        deployment.private_submission_channel(settings),
    ):
        assert deployment.os.environ["CID_API_CONNECT_IP"] == "127.0.0.1"
        raise RuntimeError("interrupted")
    assert "127.0.0.1:443:127.0.0.1:443" in popen.call_args.args[0]
    assert "StrictHostKeyChecking=yes" in popen.call_args.args[0]
    assert "CID_API_WRITE_TOKEN" not in popen.call_args.kwargs["env"]
    channel.stdin.close.assert_called_once()
    assert deployment.os.environ["CID_API_CONNECT_IP"] == "192.0.2.1"
    with (
        pytest.raises(deployment.DeploymentError, match="Cannot establish"),
        deployment.private_submission_channel(settings),
    ):
        pytest.fail()


def test_remote_api_environment_contains_only_runtime_keys() -> None:
    deployment = _load_deployment_module()
    environment = {
        name: f"value-{index}" for index, name in enumerate(deployment.REMOTE_API_ENV_KEYS)
    }
    environment["CID_API_WRITE_TOKEN"] = "a" * 32
    environment["CID_API_ADMIN_TOKEN"] = "b" * 32
    environment["CID_MYSQL_SSLMODE"] = "require"
    environment["CID_DEPLOY_HOST"] = "example.invalid"

    rendered = deployment.render_remote_api_environment(environment)

    assert "CID_DEPLOY_HOST" not in rendered
    assert set(line.split("=", 1)[0] for line in rendered.splitlines()) == set(
        deployment.REMOTE_API_ENV_KEYS
    )


def test_remote_api_environment_shell_quotes_values() -> None:
    deployment = _load_deployment_module()
    environment = {
        name: f"value with space {index}"
        for index, name in enumerate(deployment.REMOTE_API_ENV_KEYS)
    }
    environment["CID_API_WRITE_TOKEN"] = "token with spaces " + "a" * 32
    environment["CID_API_ADMIN_TOKEN"] = "admin token with spaces " + "b" * 32
    environment["CID_MYSQL_SSLMODE"] = "require"

    rendered = deployment.render_remote_api_environment(environment)

    assert "CID_API_WRITE_TOKEN='token with spaces " in rendered


def test_remote_api_environment_rejects_missing_values() -> None:
    deployment = _load_deployment_module()

    with pytest.raises(deployment.DeploymentError, match="incomplete"):
        deployment.render_remote_api_environment({})


def test_migration_environment_remaps_the_privileged_dsn() -> None:
    deployment = _load_deployment_module()
    environment = {
        "CID_MYSQL_MIGRATION_DSN": "mysql://migration:secret@db/cid_insights",
        "CID_MYSQL_SSLMODE": "verify-full",
        "CID_MYSQL_SSLROOTCERT": "/etc/cid-insights/aliyun-rds-ca.pem",
        "CID_MYSQL_CONNECT_TIMEOUT_SECONDS": "10",
    }

    rendered = deployment.render_remote_migration_environment(environment)

    assert "CID_MYSQL_MIGRATION_DSN" not in rendered
    assert "CID_MYSQL_DSN=mysql://migration:secret@db/cid_insights" in rendered
    assert "CID_API_WRITE_TOKEN" not in rendered


def test_rds_certificate_paths_require_matching_remote_configuration(tmp_path: Path) -> None:
    deployment = _load_deployment_module()
    certificate_path = tmp_path / "aliyun-rds-ca.pem"
    certificate_path.write_text("test certificate", encoding="utf-8")
    environment = {
        "CID_DEPLOY_RDS_CA_FILE": str(certificate_path),
        "CID_DEPLOY_RDS_CA_DESTINATION": "/etc/cid-insights/aliyun-rds-ca.pem",
        "CID_MYSQL_SSLROOTCERT": "/etc/cid-insights/aliyun-rds-ca.pem",
        "CID_MYSQL_SSLMODE": "verify-full",
    }

    local_path, remote_path = deployment.rds_certificate_paths(environment)

    assert local_path == certificate_path
    assert str(remote_path) == environment["CID_MYSQL_SSLROOTCERT"]


def test_archive_excludes_private_and_runtime_directories() -> None:
    deployment = _load_deployment_module()

    paths = {path.as_posix() for path in deployment.repository_files()}

    assert "deploy/compose.production.yml" in paths
    assert "deploy/docker/api.Dockerfile" in paths
    assert "deploy/docker/web.Dockerfile" in paths
    assert "deploy/nginx.conf" in paths
    assert "deploy/edge-nginx.conf" in paths
    assert "scripts/deployment.py" in paths
    assert not any(path.startswith(".local/") for path in paths)
    assert not any(path.startswith("data/") for path in paths)
    assert not any(path.startswith("public/") for path in paths)


def test_web_image_excludes_local_projections_and_env_files() -> None:
    root = Path(__file__).resolve().parents[2]
    ignore = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert {"apps/web/public/data", "apps/web/.env*", ".local", "data"}.issubset(ignore)


def test_source_tree_fingerprint_changes_with_tracked_content(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    deployment = _load_deployment_module()
    source = tmp_path / "source.txt"
    source.write_text("first", encoding="utf-8")
    monkeypatch.setattr(deployment, "REPOSITORY_ROOT", tmp_path)

    first = deployment.source_tree_fingerprint([Path("source.txt")])
    source.write_text("second", encoding="utf-8")
    second = deployment.source_tree_fingerprint([Path("source.txt")])

    assert first != second


def test_scp_upload_retries_transient_connection_failures(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    deployment = _load_deployment_module()
    connection = deployment.EcsConnection(
        host="example.invalid",
        port=22,
        user="root",
        private_key=Path("private-key"),
        known_hosts=Path("known-hosts"),
        service_root=deployment.PurePosixPath("/srv/cid-insights"),
    )
    local_path = tmp_path / "release.tar.gz"
    local_path.write_bytes(b"release")
    attempts = 0
    delays: list[int] = []

    def transient_run(*_args, **_kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise deployment.subprocess.CalledProcessError(255, "scp")

    monkeypatch.setattr(deployment.subprocess, "run", transient_run)
    monkeypatch.setattr(deployment.time, "sleep", delays.append)

    deployment.copy_to_ecs(connection, local_path, "/tmp/release.tar.gz")

    assert attempts == 3
    assert delays == [2, 4]


def test_local_release_images_are_removed_without_masking_the_build_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deployment = _load_deployment_module()
    calls: list[tuple[list[str], dict[str, object]]] = []

    monkeypatch.setattr(
        deployment.subprocess,
        "run",
        lambda command, **kwargs: calls.append((command, kwargs)),
    )

    deployment.remove_local_release_images(
        "docker",
        "cid-insights/api:release-id",
        "cid-insights/web:release-id",
    )

    assert calls[0][0] == [
        "docker",
        "image",
        "rm",
        "cid-insights/api:release-id",
        "cid-insights/web:release-id",
    ]
    assert calls[0][1]["check"] is False


def test_runtime_secret_directory_allows_service_group_traversal() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    bootstrap_script = (repository_root / "deploy/bootstrap-ecs.sh").read_text(encoding="utf-8")
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")

    assert 'install -d -m 0750 -o root -g "$SERVICE_USER" /etc/cid-insights' in bootstrap_script
    assert "install -d -m 0750 -o root -g cid-insights /etc/cid-insights" in deployment_script
    assert "install -d -m 0700 -o root -g root" in deployment_script


def test_database_status_uses_one_shot_migration_container_with_legacy_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deployment = _load_deployment_module()
    connection = deployment.EcsConnection(
        host="example.invalid",
        port=22,
        user="root",
        private_key=Path("private-key"),
        known_hosts=Path("known-hosts"),
        service_root=deployment.PurePosixPath("/srv/cid-insights"),
    )
    scripts: list[str] = []
    monkeypatch.setattr(
        deployment,
        "run_ssh_script",
        lambda _connection, script: scripts.append(script),
    )

    deployment.database_status(connection)

    assert len(scripts) == 1
    assert "compose.production.yml" in scripts[0]
    assert "run --rm --no-deps" in scripts[0]
    assert "--interactive=false -T migration" in scripts[0]
    assert "cid-insights-product database-status" in scripts[0]
    assert "cid-insights mysql-status" in scripts[0]
    assert ". /etc/cid-insights/migration.env" in scripts[0]
    assert '"$release/venv/bin/cid-insights-product" database-status' in scripts[0]
    assert '"$release/venv/bin/cid-insights" mysql-status' in scripts[0]


def test_nginx_compresses_large_api_and_web_payloads() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    nginx_configuration = (repository_root / "deploy/nginx.conf").read_text(encoding="utf-8")

    assert "gzip on;" in nginx_configuration
    assert "gzip_proxied any;" in nginx_configuration
    assert "application/json" in nginx_configuration
    assert "application/javascript" in nginx_configuration
    assert "text/css" in nginx_configuration


def test_nginx_caches_only_immutable_versioned_web_documents() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    nginx_configuration = (repository_root / "deploy/nginx.conf").read_text(encoding="utf-8")

    assert "proxy_cache_path /var/cache/nginx/cid-data" in nginx_configuration
    assert "location ~ ^/api/v1/web-releases/[^/]+/documents/" in nginx_configuration
    assert "proxy_cache cid_data;" in nginx_configuration
    assert "location /api/v1/web-releases/" in nginx_configuration
    # Both the HTML subrequest and the public API must avoid filling tmpfs on a crawl.
    policy = nginx_configuration.split("map $cid_public_key $cid_skip_cache {", 1)[1]
    policy = policy.split("}", 1)[0]
    assert "volatile;" in policy and "default 1;" in policy
    assert "projects/catalog" in policy and "overview" in policy
    assert "project-" not in policy and "current" not in policy
    for rule in (
        "proxy_cache_key $cid_public_key;",
        "proxy_cache_bypass $cid_skip_cache $is_args;",
        "proxy_no_cache $cid_skip_cache $is_args;",
    ):
        assert nginx_configuration.count(rule) == 2
    assert "max_size=16m min_free=12m" in nginx_configuration
    internal = nginx_configuration.split("location ^~ /_cid_public/ {", 1)[1].split("}", 1)[0]
    assert "proxy_buffers 8 64k;" in internal
    assert "proxy_max_temp_file_size 0;" not in internal


def test_tls_configuration_requires_https_domain_and_restricted_destinations(
    tmp_path: Path,
) -> None:
    deployment = _load_deployment_module()
    certificate = tmp_path / "certificate.pem"
    private_key = tmp_path / "private.key"
    certificate.write_text("certificate", encoding="utf-8")
    private_key.write_text("private key", encoding="utf-8")
    environment = {
        "CID_DEPLOY_PUBLIC_DOMAIN": "cidi.pystone.net",
        "CID_DEPLOY_TLS_CERTIFICATE_FILE": str(certificate),
        "CID_DEPLOY_TLS_PRIVATE_KEY_FILE": str(private_key),
        "CID_DEPLOY_TLS_CERTIFICATE_DESTINATION": "/etc/cid-insights/tls/cidi.pem",
        "CID_DEPLOY_TLS_PRIVATE_KEY_DESTINATION": "/etc/cid-insights/tls/cidi.key",
        "VITE_CID_API_BASE_URL": "https://cidi.pystone.net",
        "CID_API_BASE_URL": "https://cidi.pystone.net",
        "CID_API_CORS_ORIGINS": "https://cidi.pystone.net",
    }

    configuration = deployment.TlsConfiguration.from_environment(environment)

    assert configuration.public_domain == "cidi.pystone.net"
    assert str(configuration.remote_private_key) == "/etc/cid-insights/tls/cidi.key"

    domain = "insights.example.org"
    migrated = {
        name: value.replace("cidi.pystone.net", domain)
        for name, value in environment.items()
        if not name.endswith("_DESTINATION")
    }
    config = deployment.TlsConfiguration.from_environment(migrated)
    assert config.remote_certificate.name == f"{domain}.pem"
    assert config.remote_private_key.name == f"{domain}.key"
    rendered = deployment.render_nginx_configuration(config)
    assert f"server_name {domain};" in rendered
    assert "cidi.pystone.net" not in rendered
    migrated["CID_API_BASE_URL"] = "https://cidi.pystone.net"
    with pytest.raises(deployment.DeploymentError):
        deployment.TlsConfiguration.from_environment(migrated)


@pytest.mark.parametrize("failure", [None, "hostname", "expiry", "key"])
def test_tls_preflight_checks_hostname_expiry_and_key_separately(
    monkeypatch: pytest.MonkeyPatch, failure: str | None
) -> None:
    deployment = _load_deployment_module()
    config = deployment.TlsConfiguration(
        "cidinsight.cn", Path("site.pem"), Path("site.key"), Path("remote.pem"), Path("remote.key")
    )
    checks = []

    def run(command, **kwargs):
        result = deployment.subprocess.CompletedProcess
        if "-checkhost" in command:
            assert "-checkend" not in command and command[-1] == "cidinsight.cn"
            checks.append("hostname")
            match = "does NOT match" if failure == "hostname" else "does match"
            return result(command, 0, f"Hostname cidinsight.cn {match} certificate")
        if "-checkend" in command:
            assert command[-1] == "604800"
            checks.append("expiry")
            return result(command, int(failure == "expiry"))
        return result(command, 0, b"other" if failure == "key" and "pkey" in command else b"pk")

    monkeypatch.setattr(deployment.shutil, "which", lambda name: name)
    monkeypatch.setattr(deployment.subprocess, "run", run)
    if failure:
        with pytest.raises(deployment.DeploymentError):
            deployment.validate_tls_material(config)
    else:
        deployment.validate_tls_material(config)
        assert checks == ["hostname", "expiry"]


def test_nginx_configuration_redirects_http_and_serves_https(tmp_path: Path) -> None:
    deployment = _load_deployment_module()
    configuration = deployment.TlsConfiguration(
        public_domain="cidi.pystone.net",
        local_certificate=tmp_path / "certificate.pem",
        local_private_key=tmp_path / "private.key",
        remote_certificate=deployment.PurePosixPath("/etc/cid-insights/tls/cidi.pem"),
        remote_private_key=deployment.PurePosixPath("/etc/cid-insights/tls/cidi.key"),
    )

    rendered = deployment.render_nginx_configuration(configuration)

    assert "return 308 https://cidi.pystone.net$request_uri;" in rendered
    assert "listen 443 ssl http2;" in rendered
    assert "ssl_certificate /etc/cid-insights/tls/cidi.pem;" in rendered
    assert "ssl_certificate_key /etc/cid-insights/tls/cidi.key;" in rendered
    assert "default_server" not in rendered
    assert 'server_name "";' not in rendered
    assert "ssl_reject_handshake on;" not in rendered
    assert "proxy_pass http://127.0.0.1:18080;" in rendered
    assert "add_header X-CID-Insights cidi.pystone.net always;" in rendered
    assert "server_name pystone.net" not in rendered
    assert "server_name www.pystone.net" not in rendered
    assert "__CID_" not in rendered


def test_tls_configuration_is_deployed_without_rebuilding_the_application(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    deployment = _load_deployment_module()
    certificate = tmp_path / "certificate.pem"
    private_key = tmp_path / "private.key"
    certificate.write_text("certificate", encoding="utf-8")
    private_key.write_text("private key", encoding="utf-8")
    configuration = deployment.TlsConfiguration(
        public_domain="cidi.pystone.net",
        local_certificate=certificate,
        local_private_key=private_key,
        remote_certificate=deployment.PurePosixPath("/etc/cid-insights/tls/cidi.pystone.net.pem"),
        remote_private_key=deployment.PurePosixPath("/etc/cid-insights/tls/cidi.pystone.net.key"),
    )
    connection = deployment.EcsConnection(
        host="example.invalid",
        port=22,
        user="root",
        private_key=tmp_path / "ssh-key",
        known_hosts=tmp_path / "known-hosts",
        service_root=deployment.PurePosixPath("/srv/cid-insights"),
    )
    uploaded: list[tuple[Path, str]] = []
    scripts: list[str] = []

    monkeypatch.setattr(
        deployment.TlsConfiguration,
        "from_environment",
        classmethod(lambda cls, environment: configuration),
    )
    monkeypatch.setattr(deployment, "validate_tls_material", lambda value: None)
    monkeypatch.setattr(
        deployment,
        "copy_to_ecs",
        lambda current, local, remote: uploaded.append((local, remote)),
    )
    monkeypatch.setattr(
        deployment,
        "run_ssh_script",
        lambda current, script: scripts.append(script),
    )

    deployment.configure_tls_ingress(
        connection,
        {"CID_DEPLOY_PUBLIC_DOMAIN": "cidi.pystone.net"},
    )

    assert len(uploaded) == 3
    assert uploaded[0][0] == certificate
    assert uploaded[1][0] == private_key
    assert uploaded[2][0].name == "cid-insights.conf"
    assert len(scripts) == 2
    update_script = scripts[1]
    assert "previous-cid-insights.conf" in update_script
    assert "nginx -t" in update_script
    assert "systemctl reload nginx" in update_script
    assert "restore_previous" in update_script
    assert "X-CID-Insights" in update_script
    assert "docker" not in update_script
    assert "migration" not in update_script.lower()


def test_deployment_migrates_and_health_checks_before_switching_release() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")
    deployment_block = deployment_script.split("previous_release=", 1)[1]

    assert deployment_block.index(
        "run --rm --no-deps --interactive=false"
    ) < deployment_block.rindex("up --detach --remove-orphans api web")
    assert deployment_block.index("healthy=false") < deployment_block.index(
        "ln -sfnT {shlex.quote(release_root)}"
    )
    assert "trap finish_activation EXIT" in deployment_block
    assert "restore_configuration" in deployment_block


def test_remote_asset_cleanup_keeps_transaction_previous_current_and_staged() -> None:
    deployment = _load_deployment_module()

    cleanup = deployment.render_remote_asset_cleanup(deployment.PurePosixPath("/srv/cid-insights"))

    assert "resolve_release_pointer()" in cleanup
    assert '[ ! -e "$cleanup_pointer_path" ] && [ ! -L "$cleanup_pointer_path" ]' in cleanup
    assert 'resolve_release_pointer "$cleanup_service_root/current"' in cleanup
    assert 'resolve_release_pointer "$cleanup_service_root/staged"' in cleanup
    assert 'resolve_release_pointer "$cleanup_service_root/previous"' in cleanup
    assert '"$cleanup_releases_root"/*' in cleanup
    assert 'rm -rf -- "$cleanup_candidate"' in cleanup
    assert "cid-insights/api cid-insights/web" in cleanup
    assert 'docker image rm "$cleanup_reference"' in cleanup
    assert "docker image prune" not in cleanup


def test_staging_cleans_partial_release_archive_and_images_on_failure() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")
    staging_block = deployment_script.split("stage_complete=false", 1)[1].split(
        "printf 'release={release_id} staged", 1
    )[0]

    assert "cleanup_incomplete_stage" in staging_block
    assert "rm -f {shlex.quote(remote_archive)}" in staging_block
    assert "rm -rf -- {quoted_release_root}" in staging_block
    assert "docker image rm cid-insights/api:{release_id}" in staging_block
    assert staging_block.index("stage_complete=true") < staging_block.index("trap - EXIT")


def test_deployment_cleans_superseded_assets_only_after_health_and_pointer_switch() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")
    deployment_block = deployment_script.split("previous_release=", 1)[1]

    health_index = deployment_block.index('if [ "$healthy" != true ]')
    switch_index = deployment_block.index("ln -sfnT {shlex.quote(release_root)}")
    cleanup_index = deployment_block.rindex("cleanup_superseded_cid_assets")

    assert health_index < switch_index < cleanup_index


def test_production_compose_isolates_api_web_and_migration() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    compose = (repository_root / "deploy/compose.production.yml").read_text(encoding="utf-8")

    assert "cid-insights/api:${CID_RELEASE_ID}" in compose
    assert "cid-insights/web:${CID_RELEASE_ID}" in compose
    assert 'ports:\n      - "127.0.0.1:18080:80"' in compose
    assert '"80:80"' not in compose
    assert '"443:443"' not in compose
    assert "mem_limit: 1024m" in compose
    assert 'expose:\n      - "8080"' in compose
    assert "condition: service_healthy" in compose
    assert "profiles:\n      - operations" in compose
    assert "no-new-privileges:true" in compose
    assert "read_only: true" in compose
    assert "max-size: 10m" in compose

    ca_override = (repository_root / "deploy/compose.mysql-ca.yml").read_text(encoding="utf-8")
    assert ca_override.count("source: ${CID_RDS_CA_PATH}") == 2
    assert "CID_RDS_CA_PATH" not in compose

    api_dockerfile = (repository_root / "deploy/docker/api.Dockerfile").read_text(encoding="utf-8")
    assert "UV_PROJECT_ENVIRONMENT=/opt/cid-insights/venv" in api_dockerfile
    assert "MALLOC_ARENA_MAX=2" in api_dockerfile
    assert "MALLOC_TRIM_THRESHOLD_=131072" in api_dockerfile
    assert "COPY --from=builder /opt/cid-insights/venv /opt/cid-insights/venv" in api_dockerfile


def test_production_proxy_accepts_current_publication_bundle() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    nginx = (repository_root / "deploy/nginx.conf").read_text(encoding="utf-8")

    assert "client_max_body_size 256m;" in nginx
    assert "proxy_request_buffering off;" in nginx
    assert "proxy_buffering off;" in nginx
    assert "proxy_send_timeout 600s;" in nginx
    assert "proxy_read_timeout 600s;" in nginx


def test_container_nginx_proxies_to_compose_api_without_recomputing_web_data() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    nginx_configuration = (repository_root / "deploy/nginx.conf").read_text(encoding="utf-8")

    assert "root /usr/share/nginx/html;" in nginx_configuration
    assert "proxy_pass http://api:8080;" in nginx_configuration
    assert "try_files $uri $uri/ /index.html;" not in nginx_configuration
    assert "js_content pages.html;" in nginx_configuration
    assert "location ^~ /_cid_public/ {" in nginx_configuration
    assert "proxy_pass http://api:8080/api/v1/web-releases/;" in nginx_configuration

    web_dockerfile = (repository_root / "deploy/docker/web.Dockerfile").read_text(encoding="utf-8")
    assert "find dist -type f -name '*.map' -delete" in web_dockerfile
    assert "node scripts/build-html.mjs" in web_dockerfile
    assert "/etc/nginx/cid/pages.js" in web_dockerfile


def test_deployment_preserves_shared_nginx_and_installs_only_cid_vhost() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")

    assert "/etc/nginx/conf.d/cid-insights.conf" in deployment_script
    assert "/etc/nginx/nginx.conf" not in deployment_script
    assert "systemctl enable --now nginx" in deployment_script
    assert "systemctl disable nginx" not in deployment_script
    assert "systemctl stop nginx" not in deployment_script
    assert "systemctl restart" not in deployment_script
    assert "rm -f /etc/nginx/conf.d/*.conf" not in deployment_script


def test_edge_nginx_owns_only_the_configured_cid_hostname() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    edge = (repository_root / "deploy/edge-nginx.conf").read_text(encoding="utf-8")

    assert edge.count("server_name __CID_PUBLIC_DOMAIN__;") == 2
    assert "default_server" not in edge
    assert 'server_name "";' not in edge
    assert "ssl_reject_handshake on;" not in edge
    assert "server_name pystone.net" not in edge
    assert "server_name www.pystone.net" not in edge
    assert "proxy_pass http://127.0.0.1:18080" in edge
    assert "add_header X-CID-Insights __CID_PUBLIC_DOMAIN__ always;" in edge


def test_ecs_status_reports_http_and_https_listeners() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    status_script = (repository_root / "deploy/status-ecs.sh").read_text(encoding="utf-8")

    assert "http_listener=" in status_script
    assert "https_listener=" in status_script
    assert "edge_nginx=" in status_script
    assert "web_upstream_health=" in status_script
    assert "non_cid_host_isolation=" in status_script
    assert "default_route_isolation=" in status_script
    assert "deployment_region=" in status_script


def test_deployment_requires_shared_unknown_host_and_sni_rejection() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")

    assert "cid-unmatched.invalid" in deployment_script
    assert "Shared Nginx does not reject an unknown HTTP Host" in deployment_script
    assert "Shared Nginx does not reject an unknown HTTPS SNI" in deployment_script


def test_mysql_require_mode_does_not_require_a_ca_file() -> None:
    deployment = _load_deployment_module()
    environment = {"CID_MYSQL_SSLMODE": "require"}

    assert deployment.rds_certificate_paths(environment) is None


def test_bootstrap_supports_rpm_and_debian_hosts() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    bootstrap = (repository_root / "deploy/bootstrap-ecs.sh").read_text(encoding="utf-8")

    assert "command -v dnf" in bootstrap
    assert "command -v apt-get" in bootstrap
    assert "docker-compose-v2" in bootstrap
    assert (
        "apt-get install -y -qq curl tar gzip openssl nginx ca-certificates >/dev/null" in bootstrap
    )
    docker_guard = "".join(
        [
            "if ! command -v docker >/dev/null 2>&1 ",
            "|| ! docker compose version >/dev/null 2>&1; then",
        ]
    )
    assert bootstrap.count(docker_guard) == 2


def test_deployment_accepts_only_cn() -> None:
    deployment = _load_deployment_module()

    parser = deployment.create_argument_parser()

    assert parser.parse_args(["status"]).target == "cn"
    for target in ("global", "all"):
        with pytest.raises(SystemExit):
            parser.parse_args(["deploy", "--target", target])


def test_retired_origin_cannot_load_configuration_or_deploy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deployment = _load_deployment_module()
    monkeypatch.setattr(deployment, "require_clean_repository_for_deployment", lambda: None)
    for target in ("global", "all"):
        with pytest.raises(deployment.DeploymentError, match="unsupported deployment target"):
            deployment.load_target_environment(target)
        with pytest.raises(deployment.DeploymentError, match="Only the CN"):
            deployment.deploy_release(None, {"CID_DEPLOY_REGION": target})


def test_cn_activation_restores_config_on_failure_before_switch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    deployment = _load_deployment_module()
    scripts: list[str] = []
    connection = deployment.EcsConnection(
        host="cn.example",
        port=22,
        user="root",
        private_key=tmp_path / "ssh-key",
        known_hosts=tmp_path / "known-hosts",
        service_root=deployment.PurePosixPath("/srv/cid-insights"),
    )
    environment = {
        "CID_DEPLOY_REGION": "cn",
        "CID_DEPLOY_PUBLIC_DOMAIN": "cidinsight.cn",
        "CID_DEPLOY_TLS_CERTIFICATE_FILE": __file__,
        "CID_DEPLOY_TLS_PRIVATE_KEY_FILE": __file__,
        "VITE_CID_API_BASE_URL": "https://cidinsight.cn",
        "CID_API_BASE_URL": "https://cidinsight.cn",
        "CID_API_CORS_ORIGINS": "https://cidinsight.cn",
    }
    monkeypatch.setattr(deployment, "render_remote_api_environment", lambda env: "api")
    monkeypatch.setattr(deployment, "render_remote_migration_environment", lambda env: "migration")
    monkeypatch.setattr(deployment, "rds_certificate_paths", lambda env: None)
    monkeypatch.setattr(deployment, "copy_to_ecs", lambda *args: None)
    monkeypatch.setattr(deployment, "run_ssh_script", lambda conn, script: scripts.append(script))
    deployment.activate_staged_release(
        connection,
        environment,
        release_id="test-cn",
        release_root="/srv/cid-insights/releases/test-cn",
        pins={"sums": "a" * 64, "api": "sha256:" + "b" * 64, "web": "sha256:" + "c" * 64},
    )
    script = scripts[-1]
    assert script.index("trap finish_activation EXIT") < script.index("database-migrate")
    assert script.index("database-migrate") < script.index("switch_started=true")
    assert script.index("restore_configuration") < script.index('compose "$previous_release" up')
    assert script.index("committed=true") > script.index("ln -sfnT")
    assert "/etc/cid-insights/tls/cidinsight.cn.pem" in script
    assert "/etc/cid-insights/tls/cidinsight.cn.key" in script
    assert "/etc/cid-insights/api.env" in script
    assert "/etc/cid-insights/migration.env" in script


def test_github_quality_keeps_private_data_checks_conditional() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    workflow = (repository_root / ".github/workflows/quality.yml").read_text(encoding="utf-8")

    assert workflow.count("id: publication") == 2
    assert workflow.count("if: steps.publication.outputs.available == 'true'") == 7
    assert workflow.count("actions/checkout@v6") == 4
    assert workflow.count("actions/setup-node@v6") == 2
    assert "actions/setup-python@v6" in workflow
    assert "Build production API image" in workflow
    assert "Build production Web image" in workflow
