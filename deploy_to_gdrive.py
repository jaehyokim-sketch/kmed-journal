# -*- coding: utf-8 -*-
"""
deploy_to_gdrive.py - Sync 실습관리 HTML files between Local (C:\\workspace\\평가체계\\실습관리)
and Google Drive (강의\\실습 관리 플랫폼 자료\\실습일지).

Usage:
    python deploy_to_gdrive.py              # Local -> Google Drive (default, safe: never overwrites newer Drive files)
    python deploy_to_gdrive.py --dry-run    # Preview Local -> Google Drive changes
    python deploy_to_gdrive.py --pull       # Google Drive -> Local (pull tracked HTML files from Drive)
    python deploy_to_gdrive.py --pull --dry-run
"""
import argparse
import atexit
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LOCAL_REPO = os.path.dirname(os.path.abspath(__file__))
REL_DRIVE_SUBPATH = os.path.join("강의", "실습 관리 플랫폼 자료", "실습일지")
DEFAULT_DEST = os.path.join(r"G:\내 드라이브", REL_DRIVE_SUBPATH)

TRACKED_FILES = [
    "study-log.html",
    "vitalsign_CNT.html",
    "checklist.html",
    "group-journal.html",
    "index.html",
    "README.html",
    "curriculum.html",
]


def resolve_gdrive_dest():
    for letter in ["D", "G", "H", "E", "F"]:
        d_path = os.path.join(f"{letter}:\\", REL_DRIVE_SUBPATH)
        if os.path.exists(d_path):
            return d_path
        g_path = os.path.join(f"{letter}:\\내 드라이브", REL_DRIVE_SUBPATH)
        if os.path.exists(g_path):
            return g_path
    return DEFAULT_DEST


GDRIVE_DEST = resolve_gdrive_dest()

IGNORE_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "node_modules",
    ".venv",
    "venv",
    ".idea",
    ".vscode",
    "Claude outputs",
}

IGNORE_EXTENSIONS = {
    ".pyc",
    ".pyo",
    ".tmp",
    ".lock",
    ".swp",
    ".bak",
}

GOOGLE_LINK_EXTENSIONS = {
    ".gdoc",
    ".gsheet",
    ".gslides",
    ".gscript",
    ".gform",
    ".gdraw",
    ".gmap",
    ".gsite",
    ".gjam",
    ".gtable",
}

IGNORE_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}
RULE_FILES = {"CLAUDE.md", "AGENTS.md", "GEMINI.md"}
RULE_DIRS = {".claude", ".agents"}
NEWER_ON_DRIVE = []


def is_ignored_dir(dname):
    return dname in IGNORE_DIRS or dname.startswith(".")


def is_ignored_file(fname):
    ext = os.path.splitext(fname)[1].lower()
    return (
        fname.startswith("~$")
        or fname in IGNORE_FILES
        or ext in IGNORE_EXTENSIONS
        or ext in GOOGLE_LINK_EXTENSIONS
    )


def is_rule_path(rel_path):
    parts = rel_path.replace("\\", "/").split("/")
    return parts[0] in RULE_DIRS or (len(parts) == 1 and parts[0] in RULE_FILES)


def _report_newer_on_drive():
    if NEWER_ON_DRIVE:
        print(f"[주의] Drive 쪽이 더 새로운 파일 {len(NEWER_ON_DRIVE)}개는 덮어쓰지 않았습니다:")
        for p in NEWER_ON_DRIVE[:30]:
            print(f"  [DRIVE NEWER] {p}")


atexit.register(_report_newer_on_drive)


def same_content(src, dst):
    try:
        with open(src, "rb") as f1, open(dst, "rb") as f2:
            b1 = f1.read()
            b2 = f2.read()
        if b1 == b2 or b1.replace(b"\r\n", b"\n") == b2.replace(b"\r\n", b"\n"):
            return True
    except OSError:
        return False
    return False


def safe_copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, "rb") as f_in, open(dst, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    try:
        shutil.copystat(src, dst)
    except Exception:
        pass


def pull_from_gdrive(dry_run=False):
    if not os.path.exists(GDRIVE_DEST):
        print(f"[SKIP] Google Drive 경로가 연결되어 있지 않습니다: {GDRIVE_DEST}")
        return 1

    copied = 0
    skipped = 0
    missing = []
    for fname in TRACKED_FILES:
        src = os.path.join(GDRIVE_DEST, fname)
        dst = os.path.join(LOCAL_REPO, fname)
        if not os.path.exists(src):
            missing.append(fname)
            continue
        if os.path.exists(dst) and same_content(src, dst):
            skipped += 1
            continue
        if dry_run:
            print(f"[DRY-RUN PULL] {fname}")
        else:
            safe_copy(src, dst)
            print(f"[PULLED] {fname}")
        copied += 1

    print(f"Source : {GDRIVE_DEST}")
    print(f"Local  : {LOCAL_REPO}")
    print(f"Copied/Updated : {copied} (Up-to-date: {skipped})")
    if missing:
        print(f"[MISSING ON DRIVE] {', '.join(missing)}")
    return 0


def push_to_gdrive(dry_run=False):
    drive_parent = os.path.dirname(GDRIVE_DEST)
    if not os.path.exists(drive_parent):
        print(f"[SKIP] Google Drive 경로가 연결되어 있지 않습니다: {drive_parent}")
        return 0

    if not dry_run:
        os.makedirs(GDRIVE_DEST, exist_ok=True)

    copied = 0
    for root, dirs, files in os.walk(LOCAL_REPO):
        dirs[:] = sorted(d for d in dirs if not is_ignored_dir(d))
        for fname in sorted(files):
            if is_ignored_file(fname):
                continue
            src = os.path.join(root, fname)
            rel = os.path.relpath(src, LOCAL_REPO)
            if is_rule_path(rel):
                continue
            dst = os.path.join(GDRIVE_DEST, rel)

            if os.path.exists(dst):
                src_mtime = os.path.getmtime(src)
                dst_mtime = os.path.getmtime(dst)
                if same_content(src, dst):
                    continue
                if dst_mtime > src_mtime + 2:
                    NEWER_ON_DRIVE.append(rel)
                    continue

            if dry_run:
                print(f"[DRY-RUN COPY] {rel}")
            else:
                safe_copy(src, dst)
            copied += 1

    print(f"Dest : {GDRIVE_DEST}")
    print(f"Copied/Updated : {copied}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="평가체계/실습관리 <-> Google Drive 동기화")
    ap.add_argument("--pull", action="store_true", help="Google Drive -> 로컬 동기화 (핵심 HTML)")
    ap.add_argument("--dry-run", action="store_true", help="복사 없이 대상만 출력")
    args = ap.parse_args()

    if args.pull:
        return pull_from_gdrive(dry_run=args.dry_run)
    return push_to_gdrive(dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
