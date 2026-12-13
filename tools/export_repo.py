#!/usr/bin/env python3
"""Export the tracked working tree into a clone of the private repository.

Usage:
    python tools/export_repo.py --dest ../Xiaoban-repo

The working copy and the repository use the same layout, so this is a filtered
copy: untracked runtime directories, caches, binaries and third-party documents
are skipped.
"""
import argparse
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INCLUDE = [
    "server", "voice", "patches", "deploy", "legacy", "firmware", "web",
    "knowledge_base", "tools", "docs",
]
FILES_EXTRA = [".github"]
FILES = [
    "AGENTS.md", "README.md", "README.zh-CN.md", "CHANGELOG.md",
    "CONTRIBUTING.md", "NOTICE", "LICENSE", ".gitignore", ".gitattributes",
    "requirements.txt", "requirements-tools.txt",
]
SKIP_DIRS = {
    "__pycache__", "work", "tmp", "build", "data", "workspace", ".git",
    ".claude", ".infinite-canvas", "node_modules", "codex", "textbooks",
    "competition", "invite_audio", "reading_hints", "poem_audio", "before",
    "source", "figures",
}
SKIP_EXT = {".bin", ".db", ".sqlite", ".sqlite3", ".pdf", ".doc", ".docx",
            ".pptx", ".xlsx", ".xls", ".wav", ".mp3", ".pcm", ".opus", ".zip",
            ".a4", ".pyc"}
EXPLICIT = {
    "knowledge_base/source/yuwen_g3s/question_bank.json",
    "knowledge_base/source/yuwen_g3s/voice_copy_overrides.json",
}


def wanted(rel: Path) -> bool:
    if rel.as_posix() in EXPLICIT:
        return True
    if any(part in SKIP_DIRS for part in rel.parts):
        return False
    if rel.parts and rel.parts[0] == "docs":
        if rel.parts[1:2] == ("devlog",) and rel.suffix.lower() != ".md":
            return False
        if rel.suffix.lower() in {".png", ".jpg", ".jpeg", ".obj", ".err",
                                  ".out", ".jsonl", ".log", ".tsv", ".csv"}:
            return False
    if rel.parts[:2] == ("docs", "hardware") and rel.suffix.lower() in {".png", ".jpg", ".jpeg"}:
        return False
    return rel.suffix.lower() not in SKIP_EXT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True, help="clone of the repository")
    args = ap.parse_args()
    dest = Path(args.dest).resolve()
    if not (dest / ".git").is_dir():
        raise SystemExit(f"{dest} is not a git clone")

    copied = 0
    for name in FILES:
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, dest / name)
            copied += 1
    for top in INCLUDE + FILES_EXTRA:
        src_root = ROOT / top
        if not src_root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(src_root):
            rel_dir = Path(dirpath).relative_to(ROOT)
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            target_dir = dest / rel_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            for f in filenames:
                rel = rel_dir / f
                if not wanted(rel):
                    continue
                shutil.copy2(Path(dirpath) / f, target_dir / f)
                copied += 1
    print(f"exported {copied} files to {dest}")


if __name__ == "__main__":
    main()
