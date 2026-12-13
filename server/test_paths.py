# -*- coding: utf-8 -*-
"""Resolve module locations that differ between the working copy and the repo.

The operator working copy keeps voice modules under
``firmware/xiaozhi_tutor/server/``; the repository keeps them under ``voice/``.
Tests must pass in both layouts.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def first_existing(*relative):
    for rel in relative:
        path = ROOT / rel
        if path.exists():
            return path
    return ROOT / relative[0]


def voice_dir():
    return first_existing("voice", "firmware/xiaozhi_tutor/server")


def voice_module(name):
    return first_existing(f"voice/{name}", f"firmware/xiaozhi_tutor/server/{name}")


def source_file(relative):
    return first_existing(f"drafts/{relative}", f"knowledge_base/source/{relative}")
