"""Exercise local CI and release promotion without a production environment or Docker."""

import importlib.util
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
RID = "ci-42-cn"


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, ROOT / script)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runner = load("ci_runner", "scripts/cicd/run.py")
deploy = load("ci_deployment", "scripts/deployment.py")


def test_every_step_has_a_standalone_dry_run():
    for name in runner.PHASES:
        command = [sys.executable, str(ROOT / f"scripts/cicd/{name}.py"), "--dry-run"]
        if name in runner.RELEASE_STEPS:
            command.extend(["--release-id", RID])
        output = subprocess.check_output(command, text=True)
        assert json.loads(output.splitlines()[0])["steps"] == [name]


def test_deploy_entry_requires_existing_id_and_never_rebuilds():
    entry = [sys.executable, str(ROOT / "scripts/cicd/deploy.py"), "--jenkins", "--dry-run"]
    assert subprocess.run(entry, capture_output=True).returncode == 2
    output = subprocess.check_output([*entry, "--release-id", RID], text=True)
    assert json.loads(output.splitlines()[0])["steps"] == [
        "check",
        "stage",
        "activate",
        "status",
        "smoke",
    ]
    assert "ecsbuild" not in output and "ecsdeploy" not in output
    assert output.splitlines()[-1].endswith(f"ecssmoke --target cn --release-id {RID}")
    assert runner.plan(["smoke"], None)[1][0][-1] == "cn"
    assert runner.plan(["smoke"], RID)[1][0][-1] == RID


def test_pipeline_separates_secrets_and_pins_archive():
    pipeline = (ROOT / "Jenkinsfile").read_text(encoding="utf-8")
    assert "name: 'DEPLOY_CN', defaultValue: false" in pipeline
    assert "disableConcurrentBuilds()" in pipeline
    assert "disableRestartFromStage()" in pipeline
    build, delivery = pipeline.split("stage('Deploy and verify CN')")
    assert "withCredentials" not in build
    assert "archiveArtifacts artifacts: env.CID_ARCHIVE" in build
    assert "submitter: 'cid-release-managers'" in build
    assert "refs/remotes/origin/main" in delivery
    assert "build.py" not in delivery
    assert delivery.index("unarchive ") < delivery.index("sha256sum --check")
    assert delivery.index("sha256sum --check") < delivery.index("withCredentials")
    assert delivery.index("withCredentials") < delivery.index("scripts/cicd/deploy.py")
    for variable in runner.JENKINS_FILES:
        assert f"variable: '{variable}'" in delivery


def test_jenkins_file_bindings_fail_closed_and_restore(tmp_path, monkeypatch):
    workspace = tmp_path / "checkout"
    local = workspace / ".local"
    local.mkdir(parents=True)
    monkeypatch.setattr(runner, "ROOT", workspace)
    for variable in runner.JENKINS_FILES:
        source = tmp_path / variable
        source.write_text("fixture")
        monkeypatch.setenv(variable, str(source))
    # Symlinks may require Developer Mode on a Windows workstation.
    probe = local / "probe"
    try:
        probe.symlink_to(source)
    except OSError:
        pytest.skip("Agent lacks symlink permission")
    probe.unlink()
    with pytest.raises(RuntimeError, match="stage failed"), runner.jenkins_files():
        assert all((local / name).is_symlink() for name in runner.JENKINS_FILES.values())
        raise RuntimeError("stage failed")
    assert not list(local.iterdir())
    existing = local / "known_hosts"
    existing.write_text("keep")
    with pytest.raises(ValueError, match="occupied"), runner.jenkins_files():
        pytest.fail("Must preserve existing files")
    assert list(local.iterdir()) == [existing] and existing.read_text() == "keep"
    monkeypatch.delenv("CID_PRODUCTION_FILE")
    with pytest.raises(ValueError, match="binding"), runner.jenkins_files():
        pytest.fail("Missing binding must not use local defaults")


def test_plan_uses_only_registered_phases_and_one_release():
    catalog = json.loads((ROOT / "scripts/control-steps.json").read_text(encoding="utf-8"))
    assert set(runner.PHASES.values()) <= {step["id"] for step in catalog["steps"]}
    rid, commands = runner.plan(
        ["verify-api", "build-api", "build-web", "package", "check", "stage", "activate"], None
    )
    assert rid.endswith("-cn")
    assert all(cmd[-2:] == ["--release-id", rid] for cmd in commands[1:])
    assert [cmd[2] for cmd in commands[1:]] == [
        "ecsbuildapi",
        "ecsbuildweb",
        "ecspackage",
        "ecscheck",
        "ecsstage",
        "ecsactivate",
    ]
    assert all("--target" in cmd and "cn" in cmd for cmd in commands)


@pytest.mark.parametrize(
    "steps,rid",
    [
        ("stage", None),
        ("activate", None),
        ("stage", "../bad-cn"),
        ("smoke", "../bad-cn"),
        ("stage smoke", RID),
        ("smoke activate", RID),
        ("activate", "web-global"),
        ("build build-api", RID),
        ("package build-web", RID),
        ("activate stage", RID),
        ("build activate", RID),
        ("status status", None),
        ("publishonline", None),
    ],
)
def test_unsafe_or_ambiguous_plans_fail_before_execution(steps, rid):
    with pytest.raises(ValueError):
        runner.plan(steps.split(), rid)


def test_dry_run_and_fail_fast(monkeypatch):
    calls = []

    def execute(cmd, **kwargs):
        calls.append(cmd[2])
        return SimpleNamespace(returncode=9)

    monkeypatch.setattr(runner.subprocess, "run", execute)
    monkeypatch.setattr(
        sys, "argv", ["run.py", "stage", "activate", "--release-id", RID, "--dry-run"]
    )
    assert runner.main() == 0
    assert calls == []
    sys.argv.pop()
    assert runner.main() == 9
    assert calls == ["ecsstage"]


def add_bytes(archive, name, data):
    entry = tarfile.TarInfo(name)
    entry.size = len(data)
    archive.addfile(entry, io.BytesIO(data))


@pytest.fixture
def build(tmp_path, monkeypatch):
    env = deploy.load_environment(ROOT / "deploy/build.cn.env")
    env.update(CID_DEPLOY_REGION="cn", CID_MYSQL_DSN="not-for-the-build")
    monkeypatch.setattr(deploy, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(deploy, "release_revision", lambda: "a" * 40)
    monkeypatch.setattr(deploy, "source_tree_fingerprint", lambda: "f" * 64)
    monkeypatch.setattr(deploy, "repository_is_dirty", lambda: False)
    monkeypatch.setattr(deploy, "docker_command", lambda: "docker")
    monkeypatch.setattr(
        deploy,
        "rds_certificate_paths",
        lambda env: (Path("ca"), deploy.PurePosixPath(env["CID_DEPLOY_RDS_CA_DESTINATION"])),
    )
    calls = []
    labels = deploy.image_labels(env)

    def run(cmd):
        calls.append(cmd)
        if cmd[1] == "save":
            records = []
            with tarfile.open(cmd[3], "w") as tar:
                for index, tag in enumerate(cmd[4:]):
                    name = f"config-{index}.json"
                    data = {"architecture": "amd64", "os": "linux", "config": {"Labels": labels}}
                    add_bytes(tar, name, json.dumps(data).encode())
                    records.append({"RepoTags": [tag], "Config": name})
                add_bytes(tar, "manifest.json", json.dumps(records).encode())
                index = {
                    "manifests": [
                        {
                            "digest": "sha256:" + "1" * 64,
                            "annotations": {"io.containerd.image.name": "docker.io/" + cmd[4]},
                        }
                    ]
                }
                add_bytes(tar, "index.json", json.dumps(index).encode())

    monkeypatch.setattr(deploy, "run_local", run)
    monkeypatch.setattr(deploy, "remove_local_release_images", lambda *args: calls.append(args))
    return SimpleNamespace(env=env, path=deploy.release_path(RID), calls=calls, labels=labels)


def test_formami_build_inputs_are_public_and_bound_to_release(build):
    website = "18cddd3b-a9ca-4d27-bb8b-73ec0817b8ae"
    assert build.env["CID_FORMAMI_PRODUCTION_ID"] == website
    env = dict(build.env, FORMAMI_API_TOKEN="private-test")
    with pytest.raises(deploy.DeploymentError, match="Formami"):
        deploy.build_image("web", RID, dict(env, CID_FORMAMI_PRODUCTION_ID="wrong"))
    with pytest.raises(deploy.DeploymentError, match="Formami"):
        deploy.formami_website(dict(env, VITE_CID_API_BASE_URL="https://example.org"))
    disabled = dict(env, CID_FORMAMI_PRODUCTION_ID="")
    deploy.build_image("web", RID, disabled)
    assert not any("CID_FORMAMI_" in arg for arg in build.calls[0])
    deploy.build_target_release(env, release_id=RID, destination=build.path)
    assert f"CID_FORMAMI_PRODUCTION_ID={website}" in build.calls[2]
    assert "CID_FORMAMI_VERSION=" + "a" * 40 in build.calls[2]
    assert "private-test" not in repr(build.calls)
    with pytest.raises(deploy.DeploymentError, match="settings"):
        deploy.check_archive(build.path, RID, disabled, production=False)


def test_build_check_and_promote_do_not_rebuild(build, monkeypatch):
    deploy.build_target_release(build.env, release_id=RID, destination=build.path)
    assert [cmd[1] for cmd in build.calls[:3]] == ["build", "build", "save"]
    assert "not-for-the-build" not in repr(build.calls)
    with pytest.raises(deploy.DeploymentError, match="already exists"):
        deploy.package_images(build.env, RID, build.path)
    with pytest.raises(deploy.DeploymentError, match="mismatch"):
        deploy.check_archive(build.path, "other-cn", build.env, production=False)
    with pytest.raises(deploy.DeploymentError, match="settings"):
        deploy.check_archive(
            build.path, RID, {**build.env, "VITE_CID_ICP_NUMBER": "changed"}, production=False
        )
    connection = SimpleNamespace(service_root=deploy.PurePosixPath("/srv/cid-insights"))
    uploaded, scripts = [], []
    monkeypatch.setattr(deploy, "copy_to_ecs", lambda _, path, dest: uploaded.append(path.name))
    monkeypatch.setattr(deploy, "run_ssh_script", lambda _, script: scripts.append(script))
    monkeypatch.setattr(deploy, "validate_tls_material", lambda config: None)
    monkeypatch.setattr(deploy, "render_remote_api_environment", lambda env: "api")
    monkeypatch.setattr(deploy, "render_remote_migration_environment", lambda env: "migration")
    monkeypatch.setattr(
        deploy.TlsConfiguration,
        "from_environment",
        lambda env: SimpleNamespace(
            local_certificate=Path("tls.pem"),
            local_private_key=Path("tls.key"),
            remote_certificate="/etc/cid-insights/tls/site.pem",
            remote_private_key="/etc/cid-insights/tls/site.key",
            public_domain="cidinsight.cn",
        ),
    )
    deploy.stage_release(connection, build.env, release_id=RID)
    assert uploaded == [build.path.name]
    stage = scripts[-1]
    assert "docker load" in stage and "database-migrate" not in stage
    assert "|sha256:" + "1" * 64 in stage
    assert stage.index("flock -n") < stage.index("tar -xzf")
    deploy.promote_release(connection, build.env, RID)
    assert uploaded.count(build.path.name) == 1 and len(build.calls) == 4
    activation = scripts[-1]
    assert "|sha256:" + "1" * 64 in activation
    assert "docker load" not in activation
    for guard in (
        "flock -n",
        "readlink -f /srv/cid-insights/staged",
        "sha256sum --check",
        "docker image inspect",
    ):
        assert activation.index(guard) < activation.index("database-migrate")


def test_dirty_or_stale_build_never_uploaded(build, monkeypatch):
    deploy.package_images(build.env, RID, build.path)
    monkeypatch.setattr(deploy, "release_revision", lambda: "b" * 40)
    with pytest.raises(deploy.DeploymentError, match="checked-out commit"):
        deploy.stage_release(None, build.env, release_id=RID)
    monkeypatch.setattr(deploy, "repository_is_dirty", lambda: True)
    with pytest.raises(deploy.DeploymentError, match="clean Git"):
        deploy.promote_release(None, build.env, RID)


def test_smoke_checks_current_pointer_and_both_running_images(build, monkeypatch):
    deploy.package_images(build.env, RID, build.path)
    scripts = []
    monkeypatch.setattr(deploy, "run_ssh_script", lambda _, script: scripts.append(script))
    connection = SimpleNamespace(service_root=deploy.PurePosixPath("/srv/cid-insights"))
    deploy.origin_smoke(connection, build.env, RID)
    script = scripts[0]
    assert f'readlink -f /srv/cid-insights/current)" = /srv/cid-insights/releases/{RID}' in script
    for name in ("api", "web"):
        assert f"cid-insights/{name}:{RID}" in script
        assert f"docker inspect -f '{{{{.Image}}}}' cid-insights-{name}-1" in script
    assert script.count("{{.State.Health.Status}}") == 2
    assert script.index("verified_release=") < script.index("smoke=healthy")
    assert "docker load" not in script and "database-migrate" not in script


def test_package_rejects_mixed_images(build):
    build.labels["cid.source"] = "stale"
    with pytest.raises(deploy.DeploymentError, match="checkout"):
        deploy.package_images(build.env, RID, build.path)
    assert not build.path.exists()


@pytest.mark.parametrize("bad", ["../escape", "images.tar", "release-manifest.json"])
def test_archive_rejects_unexpected_duplicate_or_corrupted_files(build, bad):
    deploy.package_images(build.env, RID, build.path)
    other = build.path.with_suffix(".invalid")
    with tarfile.open(build.path) as src, tarfile.open(other, "w:gz") as dest:
        for member in src:
            content = src.extractfile(member).read()
            if bad == "release-manifest.json" and member.name == bad:
                content += b" "
            add_bytes(dest, member.name, content)
        if bad != "release-manifest.json":
            add_bytes(dest, bad, b"invalid")
    with pytest.raises(deploy.DeploymentError, match="duplicate|checksums"):
        deploy.check_archive(other, RID, build.env, production=False)
