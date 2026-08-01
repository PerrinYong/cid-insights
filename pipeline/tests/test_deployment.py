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


def test_remote_api_environment_contains_only_runtime_keys() -> None:
    deployment = _load_deployment_module()
    environment = {
        name: f"value-{index}" for index, name in enumerate(deployment.REMOTE_API_ENV_KEYS)
    }
    environment["CID_API_WRITE_TOKEN"] = "a" * 32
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
    }

    local_path, remote_path = deployment.rds_certificate_paths(environment)

    assert local_path == certificate_path
    assert str(remote_path) == environment["CID_MYSQL_SSLROOTCERT"]


def test_archive_excludes_private_and_runtime_directories() -> None:
    deployment = _load_deployment_module()

    paths = {path.as_posix() for path in deployment.repository_files()}

    assert "deploy/cid-insights-api.service" in paths
    assert "deploy/nginx.conf" in paths
    assert "scripts/deployment.py" in paths
    assert not any(path.startswith(".local/") for path in paths)
    assert not any(path.startswith("data/") for path in paths)
    assert not any(path.startswith("public/") for path in paths)


def test_runtime_secret_directory_allows_service_group_traversal() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    bootstrap_script = (repository_root / "deploy/bootstrap-ecs.sh").read_text(encoding="utf-8")
    deployment_script = (repository_root / "scripts/deployment.py").read_text(encoding="utf-8")

    assert 'install -d -m 0750 -o root -g "$SERVICE_USER" /etc/cid-insights' in bootstrap_script
    assert "install -d -m 0750 -o root -g cid-insights /etc/cid-insights" in deployment_script


def test_database_status_runs_inside_ecs_with_migration_environment(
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
    assert ". /etc/cid-insights/migration.env" in scripts[0]
    assert "/current/venv/bin/cid-insights mysql-status" in scripts[0]


def test_nginx_compresses_large_api_and_web_payloads() -> None:
    repository_root = Path(__file__).resolve().parents[2]
    nginx_configuration = (repository_root / "deploy/nginx.conf").read_text(encoding="utf-8")

    assert "gzip on;" in nginx_configuration
    assert "gzip_proxied any;" in nginx_configuration
    assert "application/json" in nginx_configuration
    assert "application/javascript" in nginx_configuration
    assert "text/css" in nginx_configuration
