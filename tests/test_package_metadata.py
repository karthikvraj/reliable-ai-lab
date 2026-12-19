import importlib.util
import shutil
from pathlib import Path

import pytest

tomllib = pytest.importorskip("tomllib")  # the check uses tomllib, which needs Python 3.11 or later

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
OTHER_VERSION = f"{int(VERSION.split('.')[0]) + 1}.0.0"
SCRIPT = ROOT / "scripts" / "check_package_metadata.py"


def load():
    spec = importlib.util.spec_from_file_location("check_package_metadata", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def staged(tmp_path, pyproject_edit=None, init_edit=None):
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(ROOT / name, tmp_path / name)
    package = tmp_path / "reliable_ai_lab"
    package.mkdir()
    init_text = (ROOT / "reliable_ai_lab" / "__init__.py").read_text(encoding="utf-8")
    (package / "__init__.py").write_text(init_edit(init_text) if init_edit else init_text, encoding="utf-8")
    if pyproject_edit:
        path = tmp_path / "pyproject.toml"
        path.write_text(pyproject_edit(path.read_text(encoding="utf-8")), encoding="utf-8")
    return tmp_path


def test_the_repository_passes():
    assert load().check(ROOT) == []


def test_wrong_distribution_name_is_reported(tmp_path):
    root = staged(tmp_path, pyproject_edit=lambda s: s.replace('name = "kv-reliable-ai-lab"', 'name = "reliable-ai-lab"', 1))
    assert any("distribution name" in p for p in load().check(root))


def test_version_mismatch_is_reported(tmp_path):
    root = staged(tmp_path, init_edit=lambda s: s.replace(VERSION, OTHER_VERSION, 1))
    assert any("does not match" in p for p in load().check(root))


def test_non_semver_version_is_reported(tmp_path):
    root = staged(tmp_path,
                  pyproject_edit=lambda s: s.replace(f'version = "{VERSION}"', 'version = "0.2"', 1),
                  init_edit=lambda s: s.replace(VERSION, "0.2", 1))
    assert any("MAJOR.MINOR.PATCH" in p for p in load().check(root))


def test_missing_license_classifier_is_reported(tmp_path):
    root = staged(tmp_path, pyproject_edit=lambda s: s.replace('"License :: OSI Approved :: MIT License",', ""))
    assert any("MIT license" in p for p in load().check(root))


def test_non_https_url_is_reported(tmp_path):
    root = staged(tmp_path, pyproject_edit=lambda s: s.replace('Issues = "https://', 'Issues = "http://', 1))
    assert any("Issues" in p for p in load().check(root))


def test_cli_exit_codes(tmp_path, capsys):
    module = load()
    assert module.main([str(ROOT)]) == 0
    bad = staged(tmp_path, init_edit=lambda s: s.replace(VERSION, OTHER_VERSION, 1))
    assert module.main([str(bad)]) == 1
    assert "metadata problem" in capsys.readouterr().err
