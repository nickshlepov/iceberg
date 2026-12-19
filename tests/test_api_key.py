"""Where Arm A finds its API key: only in the file named by ICEBERG_ENV_FILE.

Made-up files and values only (demo-...), in pytest's temporary folder. Every
test starts with ICEBERG_ENV_FILE and ANTHROPIC_API_KEY removed and the working
folder moved to the temporary folder, so the real variable, the real key file
and the project folder are never touched. Only read_api_key() is called, never
make_client(): the old make_client read the project folder's .env.
"""
import os

import pytest

from src.arms import arm_a

VAR = "ICEBERG_ENV_FILE"


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.delenv(VAR, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)


def key_file(tmp_path, text="ANTHROPIC_API_KEY=demo-not-a-key\n", name="demo-keys.env"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def stops(tmp_path, *words):
    """read_api_key stops; the message names the variable and holds no path or made-up value."""
    with pytest.raises(SystemExit) as e:
        arm_a.read_api_key()
    msg = str(e.value.code)
    assert VAR in msg
    for secret in (str(tmp_path), tmp_path.name, str(arm_a.REPO), "demo-"):
        assert secret not in msg, f"message shows {secret!r}"
    for w in words:
        assert w in msg
    return msg


def test_variable_set_and_file_present(monkeypatch, tmp_path):
    monkeypatch.setenv(VAR, str(key_file(tmp_path)))
    assert arm_a.read_api_key() == "demo-not-a-key"
    assert "ANTHROPIC_API_KEY" not in os.environ  # read from the file, not copied into the environment


def test_variable_unset(tmp_path):
    stops(tmp_path, "not set")


def test_variable_set_but_file_missing(monkeypatch, tmp_path):
    monkeypatch.setenv(VAR, str(tmp_path / "demo-missing.env"))
    stops(tmp_path, "no file")


def test_dotenv_in_working_folder_is_ignored(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("ANTHROPIC_API_KEY=demo-from-dotenv\n", encoding="utf-8")
    stops(tmp_path, "not set")
    monkeypatch.setenv(VAR, str(key_file(tmp_path)))
    assert arm_a.read_api_key() == "demo-not-a-key"


def test_key_already_in_environment_is_not_used(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "demo-from-environment")
    monkeypatch.setenv(VAR, str(key_file(tmp_path, text="OTHER=demo-other\n")))
    stops(tmp_path, "ANTHROPIC_API_KEY")


def test_empty_key_line(monkeypatch, tmp_path):
    monkeypatch.setenv(VAR, str(key_file(tmp_path, text="ANTHROPIC_API_KEY=\n")))
    stops(tmp_path, "ANTHROPIC_API_KEY")


def test_relative_path_refused(monkeypatch, tmp_path):
    key_file(tmp_path)  # exists in the working folder, so only the relative form can refuse it
    monkeypatch.setenv(VAR, "demo-keys.env")
    stops(tmp_path, "full path")


def test_path_inside_project_refused(monkeypatch, tmp_path):
    # Checked from the path alone: no file is written in the project.
    monkeypatch.setenv(VAR, str(arm_a.REPO / "demo-keys.env"))
    stops(tmp_path, "project folder")


def test_path_inside_project_refused_whatever_the_case(monkeypatch, tmp_path):
    # Neither folder exists, so resolving keeps the case as written and only a
    # case-blind comparison sees that they are the same folder on Windows.
    monkeypatch.setattr(arm_a, "REPO", tmp_path / "Demo-Project")
    monkeypatch.setenv(VAR, str(tmp_path / "DEMO-PROJECT" / "demo-keys.env"))
    stops(tmp_path, "project folder")
