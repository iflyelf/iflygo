#!/usr/bin/env python3
"""Sync the CrossDesk Web Client upstream into web/crossdesk.

Usage (from repository root):
    python3 scripts/sync_crossdesk_web.py [--base COMMIT] [--target COMMIT] [--allow-conflicts]

Behavior:
  - third_party/crossdesk-web-client is the upstream git submodule;
  - web/crossdesk is the embedded static application (with iFlyGo patches);
  - unchanged local files are replaced by the target version;
  - locally modified files are merged three-way (base = previous upstream
    commit stored in web/crossdesk/.upstream-commit);
  - files added by iFlyGo (audio_pcm.js, mic_pcm.js, frame_view.js, NOTICE)
    are left untouched.

Conflicts are written with merge markers and the script exits non-zero unless
--allow-conflicts is set. Review and resolve them before committing.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPSTREAM = os.path.join(ROOT, "third_party", "crossdesk-web-client")
DEST = os.path.join(ROOT, "web", "crossdesk")
MARKER = os.path.join(DEST, ".upstream-commit")

# Runtime files copied into the embedded web application. Upstream docs,
# tests, CI scripts and repository metadata are intentionally excluded.
TOP_FILES = {
    "clipboard.js",
    "control.js",
    "display_resolutions.js",
    "favicon.ico",
    "file_browser.js",
    "file_download.js",
    "file_download_sw.js",
    "file_manager.css",
    "file_manager.js",
    "file_transfer.js",
    "index.html",
    "LICENSE",
    "manifest.json",
    "README.md",
    "README_EN.md",
    "session_controls.js",
    "sponsors.js",
    "styles.css",
    "turn_credentials.js",
    "web_client.js",
}
TOP_DIRS = ("icons/", "vendor/")


def run(args, cwd=ROOT, check=True):
    return subprocess.run(args, cwd=cwd, check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def git_show(commit, path):
    p = run(["git", "show", f"{commit}:{path}"], cwd=UPSTREAM, check=False)
    if p.returncode != 0:
        return None
    return p.stdout


def rev_parse(rev):
    p = run(["git", "rev-parse", rev], cwd=UPSTREAM)
    return p.stdout.decode().strip()


def ensure_base(base):
    p = run(["git", "cat-file", "-e", f"{base}^{{commit}}"], cwd=UPSTREAM, check=False)
    if p.returncode == 0:
        return
    # actions/checkout may clone submodules shallowly; fetch the previous base.
    run(["git", "fetch", "--depth", "1", "origin", base], cwd=UPSTREAM, check=False)


def wanted(path):
    return path in TOP_FILES or any(path.startswith(d) for d in TOP_DIRS)


def list_tree(commit):
    p = run(["git", "ls-tree", "-r", "--name-only", commit], cwd=UPSTREAM)
    return {line for line in p.stdout.decode().splitlines() if wanted(line)}


def write_file(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def merge_file(ours_path, base_data, target_data, path):
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "base")
        target = os.path.join(td, "target")
        merged = os.path.join(td, "merged")
        write_file(base, base_data)
        write_file(target, target_data)
        p = subprocess.run(
            ["git", "merge-file", "-p", "--diff3", ours_path, base, target],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        write_file(merged, p.stdout)
        if p.returncode == 0:
            shutil.copyfile(merged, ours_path)
            return True
        # Keep conflict markers for manual review, but do not hide the failure.
        shutil.copyfile(merged, ours_path)
        print(f"CONFLICT: {path}", file=sys.stderr)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="previous upstream commit (default: .upstream-commit)")
    ap.add_argument("--target", default="HEAD", help="target upstream commit/tag (default: HEAD)")
    ap.add_argument("--allow-conflicts", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(os.path.join(UPSTREAM, ".git")):
        sys.exit(f"缺少上游子模块: {UPSTREAM}")

    target = rev_parse(args.target)
    if args.base:
        base = rev_parse(args.base)
    elif os.path.exists(MARKER):
        with open(MARKER, "r", encoding="utf-8") as f:
            base = f.read().strip()
    else:
        # First import: treat target as base, preserving all local changes.
        base = target
    ensure_base(base)

    base_paths = list_tree(base)
    target_paths = list_tree(target)
    conflicts = []
    updated = []
    removed = []
    kept = []

    for path in sorted(base_paths | target_paths):
        ours = os.path.join(DEST, path)
        base_data = git_show(base, path) if path in base_paths else None
        target_data = git_show(target, path) if path in target_paths else None
        ours_data = None
        if os.path.isfile(ours):
            with open(ours, "rb") as f:
                ours_data = f.read()

        if target_data is None:
            if ours_data is None:
                continue
            if base_data is not None and ours_data == base_data:
                os.remove(ours)
                removed.append(path)
            else:
                kept.append(path)
            continue

        if ours_data is None:
            write_file(ours, target_data)
            updated.append(path)
            continue
        if ours_data == target_data:
            continue
        if base_data is None:
            # Upstream added a file but a local file already exists: keep local.
            kept.append(path)
            continue
        if ours_data == base_data:
            write_file(ours, target_data)
            updated.append(path)
            continue
        if target_data == base_data:
            continue
        if b"\x00" in base_data or b"\x00" in target_data or b"\x00" in ours_data:
            kept.append(path)
            print(f"SKIP binary conflict: {path}", file=sys.stderr)
            continue
        if merge_file(ours, base_data, target_data, path):
            updated.append(path)
        else:
            conflicts.append(path)

    print(f"upstream: {base[:12]} -> {target[:12]}")
    if updated:
        print("updated: " + ", ".join(updated))
    if removed:
        print("removed: " + ", ".join(removed))
    if kept:
        print("kept local: " + ", ".join(kept))
    if conflicts:
        print("conflicts: " + ", ".join(conflicts), file=sys.stderr)
        print("upstream marker not advanced; resolve conflicts and set "
              "web/crossdesk/.upstream-commit manually", file=sys.stderr)
        if not args.allow_conflicts:
            return 1
        return 0

    with open(MARKER, "w", encoding="utf-8") as f:
        f.write(target + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
