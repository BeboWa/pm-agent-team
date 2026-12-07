import csv
import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("purge", Path(__file__).resolve().parent.parent / "scripts" / "purge_client_data.py")
purge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(purge)


def make_run(runs, client_slug, stamp, delete_after=None):
    d = runs / client_slug / stamp
    (d / "inputs").mkdir(parents=True)
    (d / "inputs" / "dossier.json").write_text("{}")
    (d / "report.md").write_text("secret figures")
    (d / "manifest.json").write_text(json.dumps({"delete_after": delete_after}))
    return d


def test_dry_run_deletes_nothing(tmp_path, capsys):
    run = make_run(tmp_path, "acme", "2026-01-01_0900")
    assert purge.main(["--client", "Acme", "--runs-dir", str(tmp_path)]) == 0
    assert run.exists() and "Dry run" in capsys.readouterr().out


def test_client_deletion_logs_and_writes_a_confirmation(tmp_path):
    a = make_run(tmp_path, "acme", "2026-01-01_0900")
    b = make_run(tmp_path, "other", "2026-01-01_0900")
    purge.main(["--client", "Acme", "--runs-dir", str(tmp_path), "--yes"])
    assert not a.exists() and not (tmp_path / "acme").exists()  # empty client folder removed
    assert b.exists()  # other clients untouched
    rows = list(csv.DictReader((tmp_path / "deletion_log.csv").open()))
    assert rows[0]["client_slug"] == "acme" and rows[0]["reason"] == "client request" and int(rows[0]["files"]) == 3
    assert "secret" not in (tmp_path / "deletion_log.csv").read_text()
    cert = next((tmp_path / "deletion_certificates").iterdir()).read_text()
    assert "Client: Acme" in cert and "Not covered" in cert


def test_only_expired_runs_are_deleted(tmp_path):
    old = make_run(tmp_path, "acme", "2026-01-01_0900", (date.today() - timedelta(days=1)).isoformat())
    fresh = make_run(tmp_path, "acme", "2026-02-01_0900", (date.today() + timedelta(days=5)).isoformat())
    kept = make_run(tmp_path, "zed", "2026-01-01_0900", None)  # no date recorded: never auto-deleted
    purge.main(["--expired", "--runs-dir", str(tmp_path), "--yes"])
    assert not old.exists() and fresh.exists() and kept.exists()


def test_folders_that_are_not_runs_are_never_touched(tmp_path):
    stray = tmp_path / "acme" / "notes"
    stray.mkdir(parents=True)
    (stray / "keep.txt").write_text("x")
    purge.main(["--client", "Acme", "--runs-dir", str(tmp_path), "--yes"])
    assert (stray / "keep.txt").exists()


def test_refuses_to_run_on_the_home_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    with pytest.raises(SystemExit):
        purge.main(["--expired", "--runs-dir", str(tmp_path), "--yes"])


def test_target_outside_the_runs_folder_is_rejected(tmp_path):
    runs = tmp_path / "runs"; runs.mkdir()
    outside = make_run(tmp_path, "elsewhere", "2026-01-01_0900")
    with pytest.raises(ValueError):
        purge.purge([outside], runs, "test")
    assert outside.exists()
