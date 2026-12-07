import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "preflight_security.sh"


def _repo(tmp_path, gitignore="runs/\noutputs/\n.env\n", extra=None):
    git = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "me@example.com"); git("config", "user.name", "Me")
    (tmp_path / ".gitignore").write_text(gitignore)
    (tmp_path / "README.md").write_text("hello")
    for name, text in (extra or {}).items():
        (tmp_path / name).write_text(text)
    git("add", "-A"); git("commit", "-qm", "init")
    return tmp_path


def _run(path):
    return subprocess.run(["bash", str(SCRIPT)], cwd=path, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin:/usr/local/bin"})


def test_clean_repo_passes(tmp_path):
    r = _run(_repo(tmp_path))
    assert r.returncode == 0, r.stdout
    assert "No API key found in your files" in r.stdout and "no blocking problems" in r.stdout


def test_planted_api_key_fails(tmp_path):
    r = _run(_repo(tmp_path, extra={"notes.txt": "key = sk-ant-api03-" + "x" * 30}))
    assert r.returncode == 1 and "FAIL" in r.stdout and "API key" in r.stdout


def test_missing_gitignore_entries_fail(tmp_path):
    r = _run(_repo(tmp_path, gitignore="*.pyc\n"))
    assert r.returncode == 1 and ".gitignore does not cover runs" in r.stdout


def test_tracked_client_output_fails(tmp_path):
    repo = _repo(tmp_path)
    (repo / "outputs").mkdir()
    (repo / "outputs" / "r.md").write_text("client figures")
    subprocess.run(["git", "add", "-f", "outputs/r.md"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "oops"], cwd=repo, check=True, capture_output=True)
    r = _run(repo)
    assert r.returncode == 1 and "tracked by git" in r.stdout
