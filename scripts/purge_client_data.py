#!/usr/bin/env python3
"""Delete client run folders, on request or when their retention date has passed.

Usage:
  python scripts/purge_client_data.py --client "Acme Inc"            # show what would be deleted
  python scripts/purge_client_data.py --client "Acme Inc" --yes      # delete it, log it, write a confirmation
  python scripts/purge_client_data.py --expired                      # show runs past their delete-after date
  python scripts/purge_client_data.py --expired --yes                # delete them

Safe by default: it only shows what it would do until you add --yes. It only touches folders that
contain a manifest.json inside the runs folder, and it never deletes your home folder or the filesystem root.
It records each deletion (no client content) in <runs-dir>/deletion_log.csv.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.paths import slugify  # noqa: E402


def default_runs_dir() -> Path:
    return Path(os.environ.get("PM_RUNS_DIR", "runs")).expanduser()


def _is_run(p: Path) -> bool:
    return p.is_dir() and (p / "manifest.json").exists()


def _size(p: Path):
    files = total = 0
    for f in p.rglob("*"):
        if f.is_file():
            files += 1
            total += f.stat().st_size
    return files, total


def check_runs_dir(runs_dir: Path) -> Path:
    r = runs_dir.resolve()
    if r == Path(r.anchor) or r == Path.home().resolve():
        raise SystemExit(f"Refusing to work on {r}: that is your home folder or the filesystem root. Point --runs-dir at your client runs folder.")
    return r


def find_client_targets(runs_dir: Path, client: str):
    base = runs_dir / slugify(client)
    return sorted(p for p in base.iterdir() if _is_run(p)) if base.is_dir() else []


def find_expired_targets(runs_dir: Path, today=None):
    today = today or date.today()
    out = []
    for m in sorted(runs_dir.glob("*/*/manifest.json")):
        try:
            d = json.loads(m.read_text()).get("delete_after")
            if d and date.fromisoformat(d) < today:
                out.append(m.parent)
        except Exception:
            continue
    return out


def purge(targets, runs_dir: Path, reason: str):
    root = check_runs_dir(runs_dir)
    records = []
    for t in targets:
        t = t.resolve()
        t.relative_to(root)  # raises ValueError if the target is outside the runs folder
        if not _is_run(t):
            continue
        files, size = _size(t)
        slug, folder = t.parent.name, t.name
        shutil.rmtree(t)
        if t.parent != root and not any(t.parent.iterdir()):
            t.parent.rmdir()
        records.append({"timestamp": datetime.now().isoformat(timespec="seconds"), "client_slug": slug,
                        "run_folder": folder, "files": files, "bytes": size, "reason": reason})
    if records:
        log = root / "deletion_log.csv"
        new = not log.exists()
        with log.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
            if new:
                w.writeheader()
            w.writerows(records)
    return records


def certificate(client: str, records) -> str:
    files = sum(r["files"] for r in records)
    return (
        "Deletion confirmation\n\n"
        f"Client: {client}\nDate: {date.today():%B %d, %Y}\n\n"
        f"Deleted: {len(records)} working folder(s) ({files} files) holding the figures you supplied and every report generated from them.\n"
        "Method: files removed from our working folder; the device uses full-disk encryption.\n\n"
        "Not covered by this confirmation: copies you hold; the original file you sent us (we delete it separately); "
        "and any retention by our AI provider under its published terms.\n"
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Delete client run folders (dry run unless --yes).")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--client", help="Delete every run for this client")
    g.add_argument("--expired", action="store_true", help="Delete runs whose delete-after date has passed")
    ap.add_argument("--runs-dir", default=None, help="Client runs folder (default: $PM_RUNS_DIR, else ./runs)")
    ap.add_argument("--yes", action="store_true", help="Actually delete (otherwise only shows what would be deleted)")
    a = ap.parse_args(argv)

    runs_dir = Path(a.runs_dir).expanduser() if a.runs_dir else default_runs_dir()
    if not runs_dir.is_dir():
        print(f"No runs folder at {runs_dir}. Nothing to do.")
        return 0
    check_runs_dir(runs_dir)
    targets = find_client_targets(runs_dir, a.client) if a.client else find_expired_targets(runs_dir)
    if not targets:
        print("Nothing to delete.")
        return 0
    print(("Would delete" if not a.yes else "Deleting") + f" {len(targets)} run folder(s):")
    for t in targets:
        files, size = _size(t)
        print(f"  {t}  ({files} files, {size / 1024:.0f} KB)")
    if not a.yes:
        print("\nDry run only. Add --yes to delete.")
        return 0
    records = purge(targets, runs_dir, "client request" if a.client else "retention expired")
    print(f"\nDeleted {len(records)} folder(s). Logged in {runs_dir.resolve() / 'deletion_log.csv'}.")
    if a.client:
        cert = certificate(a.client, records)
        cdir = runs_dir.resolve() / "deletion_certificates"
        cdir.mkdir(exist_ok=True)
        cpath = cdir / f"{slugify(a.client)}_{date.today().isoformat()}.txt"
        cpath.write_text(cert)
        print(f"Confirmation for the client saved to {cpath}")
    print("\nAlso delete: the original file the client sent (Downloads, email, chat), and any copies you made.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
