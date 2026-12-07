#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic — entry program.

Hands the judge the sheet of 8 stills (keyframes.jpg) taken from the
entry's own video (video.mp4). The sheet is copied to the output directory
as entry.png and its path is printed.

The video was rendered on the author's machine by render_video.py, which
draws every frame procedurally — nebula skies, chrome geometry, glowing
sigils, a hooded traveller — and synthesises the soundtrack with numpy.
Original characters, visuals and audio throughout; nothing borrowed.

Standard library only: pathlib, shutil and os.
"""

import os
import shutil
from pathlib import Path

SHEET_NAME = "keyframes.jpg"
ENTRY_NAME = "entry.png"


def sheet_path():
    """Absolute path of the stills sheet shipped beside this file."""
    return Path(__file__).resolve().parent / SHEET_NAME


def output_dir():
    """Where the grader expects the entry image.

    MAKEFUN_OUTPUT_DIR wins when set; otherwise the harness default.
    """
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def publish(sheet, directory):
    """Copy the sheet to ``directory/entry.png`` with world-readable mode."""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / ENTRY_NAME
    shutil.copyfile(sheet, target)
    target.chmod(0o644)
    return target


def main():
    target = publish(sheet_path(), output_dir())
    print(target)


if __name__ == "__main__":
    main()
