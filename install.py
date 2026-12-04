#!/usr/bin/env python3
"""Install NetHack 5.0.0 and the shared coach configuration.

This script intentionally does not edit WezTerm or OpenCode configs; it
prints the two small snippets to add on each machine.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parent
WIN_URL = "https://nethack.org/download/5.0.0/nethack-500-win-x64-4.zip"
WIN_SHA256 = "0c45a45051dddfdbc30ca2f8da7b3e7b4f260f2dea70917eb812aa63912ee058"
DEFAULT_WIN_DIR = Path.home() / "apps" / "nethack-5.0.0"
CONFIG_TEMPLATE = REPO / "config" / "nethackrc.common"
PROGRESS_TEMPLATE = REPO / "skills" / "nethack-coach" / "progress-template.md"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url}")
    with urllib.request.urlopen(url, timeout=120) as response:
        with destination.open("wb") as handle:
            shutil.copyfileobj(response, handle)
    return destination


def extract_windows_zip(zip_path: Path, target: Path) -> Path:
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(target)

    if not (target / "nethack.exe").exists():
        top_level = [entry for entry in target.iterdir() if entry.is_dir()]
        if len(top_level) == 1:
            inner = top_level[0]
            for child in inner.iterdir():
                shutil.move(str(child), str(target / child.name))
            inner.rmdir()

    if not (target / "nethack.exe").exists():
        raise RuntimeError("the zip did not contain nethack.exe")
    return target


def config_target(home: Path, platform: str) -> Path:
    if platform.startswith("win"):
        return home / "NetHack" / ".nethackrc"
    return home / ".nethackrc"


def ensure_nethackrc(
    home: Path,
    platform: str,
    template: Path = CONFIG_TEMPLATE,
) -> Path:
    target = config_target(home, platform)
    if target.exists():
        print(f"keeping existing {target}")
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template, target)
    print(f"created {target}")
    return target


def ensure_progress(home: Path) -> Path:
    target = home / ".nethack-coach" / "progress.md"
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PROGRESS_TEMPLATE, target)
    print(f"created {target}")
    return target


def install_windows(zip_path: Optional[Path] = None, target: Path = DEFAULT_WIN_DIR) -> Path:
    if (target / "nethack.exe").exists():
        print(f"NetHack already installed at {target}")
        return target

    if zip_path is None:
        zip_path = Path(tempfile.gettempdir()) / "nethack-500-win-x64-4.zip"
        if not zip_path.exists():
            download(WIN_URL, zip_path)

    actual = sha256_file(zip_path)
    if actual.lower() != WIN_SHA256:
        raise RuntimeError(
            f"checksum mismatch for {zip_path}: {actual} != {WIN_SHA256}"
        )
    return extract_windows_zip(zip_path, target)


def install_macos() -> None:
    if shutil.which("nethack"):
        print("NetHack already installed")
        return
    brew = shutil.which("brew")
    if not brew:
        raise RuntimeError(
            "Homebrew not found; install it from https://brew.sh then re-run"
        )
    print("installing NetHack 5.0.0 with Homebrew")
    subprocess.run([brew, "install", "nethack"], check=True)


def print_integration() -> None:
    print()
    print("Add this to ~/.config/wezterm/wezterm.lua (both machines):")
    print()
    print(
        "local ok, nh = pcall(dofile, wezterm.home_dir .. "
        "'/apps/nethack-coach/wezterm/nethack.lua')"
    )
    print("if ok and type(nh) == 'function' then nh(config) end")
    print()
    print("Add this to ~/.config/opencode/opencode.json (both machines):")
    print()
    print('"skills": ["~/apps/nethack-coach/skills"]')
    print()
    print("Then press F5 in WezTerm to start the game.")


def run_doctor() -> int:
    sys.path.insert(0, str(REPO / "skills" / "nethack-coach"))
    import nhcoach

    return nhcoach.doctor()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only run doctor")
    parser.add_argument("--skip-game", action="store_true")
    parser.add_argument("--skip-config", action="store_true")
    parser.add_argument("--zip", type=Path, help="use an already-downloaded Windows zip")
    args = parser.parse_args(argv)

    if args.check:
        return run_doctor()

    if not args.skip_game:
        if sys.platform.startswith("win"):
            install_windows(args.zip)
        elif sys.platform == "darwin":
            install_macos()
        else:
            print("unsupported platform; install NetHack 5.0.0 manually")

    if not args.skip_config:
        ensure_nethackrc(home=Path.home(), platform=sys.platform)
        ensure_progress(home=Path.home())

    print_integration()
    print()
    return run_doctor()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001 - installer should print a clean error
        print(f"install: {error}", file=sys.stderr)
        sys.exit(1)
