"""Cross-platform NetHack coaching helper.

The game runs in a WezTerm pane.  This module talks to WezTerm's mux
(`wezterm cli ...`) so the same code works on Windows and macOS.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import deque
from pathlib import Path
from typing import Optional


class CoachError(RuntimeError):
    """A problem the human can act on (game not running, pane missing, ...)."""


def home_dir() -> Path:
    return Path.home()


def select_pane(
    panes: list[dict],
    preferred_id: object = None,
    title_hint: str = "nethack",
) -> dict:
    """Pick the NetHack pane from `wezterm cli list --format json`."""
    if preferred_id is not None:
        for pane in panes:
            if str(pane.get("pane_id")) == str(preferred_id):
                return pane

    hint = title_hint.lower()

    def score(pane: dict) -> int:
        title = str(pane.get("title", "")).lower()
        cwd = str(pane.get("cwd", "")).lower()
        value = 0
        if title.startswith(hint):
            value += 3
        elif hint in title:
            # Incidental mentions (an OpenCode tab titled "NetHack ...")
            # are not enough on their own.
            value += 1
        if hint in cwd:
            value += 2
        return value

    scored = [(score(pane), pane) for pane in panes]
    best = max((value for value, _ in scored), default=0)
    candidates = [pane for value, pane in scored if value == best and value >= 2]
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        active = [pane for pane in candidates if pane.get("is_active")]
        if len(active) == 1:
            return active[0]
        ids = ", ".join(str(pane.get("pane_id")) for pane in candidates)
        raise CoachError(f"multiple NetHack panes found: {ids}; pass --pane-id")
    raise CoachError(
        "no NetHack pane found; launch the game with F5, then run `panes`"
    )


def find_wezterm_binary() -> str:
    """Locate the WezTerm CLI on Windows, macOS or Linux."""
    found = shutil.which("wezterm")
    if found:
        return found

    if sys.platform.startswith("win"):
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            / "WezTerm"
            / "wezterm.exe",
            Path(os.environ.get("LOCALAPPDATA", ""))
            / "Microsoft"
            / "WindowsApps"
            / "wezterm.exe",
        ]
    elif sys.platform == "darwin":
        candidates = [Path("/Applications/WezTerm.app/Contents/MacOS/wezterm")]
    else:
        candidates = []

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise CoachError("WezTerm CLI not found; make sure `wezterm` is on PATH")


def run_wezterm(
    args: list[str],
    input_text: Optional[str] = None,
    timeout: float = 20,
) -> str:
    """Run `wezterm cli ...` and return stdout, or raise a useful error."""
    command = [find_wezterm_binary(), "cli", "--no-auto-start", *args]
    try:
        completed = subprocess.run(
            command,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as error:
        raise CoachError(f"WezTerm CLI not found: {error}") from error
    except subprocess.TimeoutExpired as error:
        raise CoachError("WezTerm CLI timed out; is WezTerm running?") from error

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise CoachError(f"`wezterm cli` failed: {detail or 'unknown error'}")
    return completed.stdout


def list_panes() -> list[dict]:
    """Return the panes known to the running WezTerm mux."""
    output = run_wezterm(["list", "--format", "json"])
    try:
        panes = json.loads(output or "[]")
    except json.JSONDecodeError as error:
        raise CoachError(f"could not parse `wezterm cli list`: {error}") from error
    if not isinstance(panes, list):
        raise CoachError("unexpected `wezterm cli list` output")
    return panes


def get_text(pane_id: object) -> str:
    """Read the current rendered screen of one pane."""
    output = run_wezterm(["get-text", "--pane-id", str(pane_id)])
    return clean_screen(output)


def send_text(pane_id: object, text: str) -> None:
    """Send literal text (NetHack keys) to one pane."""
    run_wezterm(
        ["send-text", "--no-paste", "--pane-id", str(pane_id)],
        input_text=text,
    )


def app_dir() -> Path:
    return home_dir() / ".nethack-coach"


def pane_file() -> Path:
    return app_dir() / "pane"


def read_pane_id() -> Optional[str]:
    try:
        value = pane_file().read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    return value or None


def write_pane_id(pane_id: object) -> None:
    app_dir().mkdir(parents=True, exist_ok=True)
    pane_file().write_text(str(pane_id), encoding="utf-8")


def resolve_pane(preferred_id: object = None) -> dict:
    """Find the game pane: explicit id, env, saved id, then title match."""
    pane_id = preferred_id or os.environ.get("NH_PANE_ID") or read_pane_id()
    return select_pane(list_panes(), preferred_id=pane_id)


def find_nethack_binary() -> str:
    """Locate the local NetHack 5.0 binary on Windows, macOS or Linux."""
    if sys.platform.startswith("win"):
        home = home_dir()
        candidates = [
            home / "apps" / "nethack-5.0.0" / "nethack.exe",
            *sorted((home / "apps").glob("nethack*/nethack.exe")),
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        found = shutil.which("nethack.exe")
        if found:
            return found
    else:
        found = shutil.which("nethack")
        if found:
            return found
        fallbacks = (
            ["/opt/homebrew/bin/nethack", "/usr/local/bin/nethack"]
            if sys.platform == "darwin"
            else ["/usr/games/nethack"]
        )
        for candidate in fallbacks:
            if Path(candidate).exists():
                return candidate

    raise CoachError(
        "NetHack 5.0 not found; run install.py or install it with "
        + ("`brew install nethack`" if sys.platform == "darwin" else "the official zip")
    )


DEATH_RE = re.compile(
    r"(You die|DYWYPI|Do you want your possessions identified|Rest in peace)",
    re.IGNORECASE,
)
LEVEL_UP_RE = re.compile(r"Welcome to experience level", re.IGNORECASE)
HP_RE = re.compile(r"HP:(\d+)(?:\((\d+)\))?")
DLVL_RE = re.compile(r"Dlvl:(\d+)")
TUTORIAL_RE = re.compile(r"Tutorial:(\d+)")

KEY_TOKENS = {
    "{ESC}": "\x1b",
    "{ENTER}": "\r",
    "{TAB}": "\t",
    "{SPACE}": " ",
    "{UP}": "\x1b[A",
    "{DOWN}": "\x1b[B",
    "{RIGHT}": "\x1b[C",
    "{LEFT}": "\x1b[D",
}


def decode_keys(text: str) -> str:
    """Turn human-friendly tokens such as {ESC} into terminal keys."""
    for token, value in KEY_TOKENS.items():
        text = text.replace(token, value)
    return text


def clean_screen(text: str) -> str:
    """Trim trailing spaces and trailing blank lines, keep layout."""
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def parse_status(screen: str) -> dict:
    """Extract the few status-line fields the coach needs."""
    hp: Optional[int] = None
    hp_max: Optional[int] = None
    dlvl: Optional[int] = None
    tutorial: Optional[int] = None

    match = HP_RE.search(screen)
    if match:
        hp = int(match.group(1))
        if match.group(2) is not None:
            hp_max = int(match.group(2))

    match = DLVL_RE.search(screen)
    if match:
        dlvl = int(match.group(1))

    match = TUTORIAL_RE.search(screen)
    if match:
        tutorial = int(match.group(1))

    return {"hp": hp, "hp_max": hp_max, "dlvl": dlvl, "tutorial": tutorial}


def detect_events(screen: str, state: Optional[dict]) -> tuple[list[str], dict]:
    """Return notable events and the updated watcher state."""
    state = dict(state or {})
    events: list[str] = []

    if DEATH_RE.search(screen):
        events.append("death")
    if LEVEL_UP_RE.search(screen):
        events.append("level_up")

    status = parse_status(screen)
    hp = status["hp"]
    hp_max = status["hp_max"]

    low = False
    if hp is not None:
        threshold = max(3, hp_max // 3) if hp_max else 5
        low = hp <= threshold
        if low and not state.get("low_hp_alerted"):
            events.append("low_hp")
    state["low_hp_alerted"] = low

    location = (status["dlvl"], status["tutorial"])
    if any(part is not None for part in location):
        previous = state.get("location")
        if previous is not None and location != previous:
            events.append("new_level")
        elif (
            previous is None
            and state.get("seen_screen")
            and not state.get("had_game")
        ):
            events.append("game_started")
        state["location"] = location
        state["had_game"] = True
    state["seen_screen"] = True
    state["dlvl"] = status["dlvl"]
    state["tutorial"] = status["tutorial"]

    return events, state


def watch_loop(
    read_screen,
    interval: float = 2.0,
    timeout: float = 7200,
    clock=time.monotonic,
    sleep=time.sleep,
) -> tuple[list[str], dict, list[str]]:
    """Poll the screen and return as soon as something notable happens.

    The last few screens are kept so a death can be reviewed even if the
    human clicks through the prompts.
    """
    start = clock()
    state: Optional[dict] = None
    history: deque[str] = deque(maxlen=15)

    while True:
        screen = read_screen()
        history.append(screen)
        events, state = detect_events(screen, state)
        if events:
            return events, state, list(history)
        if clock() - start >= timeout:
            return [], state, list(history)
        sleep(interval)


def save_event_bundle(
    events: list[str],
    screens: list[str],
    base: Optional[Path] = None,
) -> Path:
    """Write the event and its screen history under ~/.nethack-coach/events."""
    root = base or (app_dir() / "events")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = root / stamp
    target.mkdir(parents=True, exist_ok=True)
    for index, screen in enumerate(screens):
        (target / f"{index:02d}.txt").write_text(screen, encoding="utf-8")
    (target / "events.txt").write_text("\n".join(events), encoding="utf-8")
    return target


def config_path() -> Path:
    if sys.platform.startswith("win"):
        return home_dir() / "NetHack" / ".nethackrc"
    return home_dir() / ".nethackrc"


def doctor() -> int:
    """Print what is installed and whether the live mux can be read."""
    ok = True
    print(f"platform: {sys.platform}")
    print(f"python:   {sys.version.split()[0]}")

    try:
        print(f"wezterm:  {find_wezterm_binary()}")
    except CoachError as error:
        print(f"wezterm:  FAIL ({error})")
        ok = False

    try:
        print(f"nethack:  {find_nethack_binary()}")
    except CoachError as error:
        print(f"nethack:  FAIL ({error})")
        ok = False

    config = config_path()
    print(f"nethackrc: {config} ({'found' if config.exists() else 'missing'})")

    try:
        panes = list_panes()
        print(f"panes:    {len(panes)}")
        for pane in panes:
            print(
                "          "
                f"id={pane.get('pane_id')} "
                f"active={pane.get('is_active')} "
                f"title={pane.get('title')!r}"
            )
    except CoachError as error:
        print(f"panes:    FAIL ({error})")
        ok = False

    return 0 if ok else 1


def run_game(set_tab_title: bool = True) -> int:
    """Launch NetHack in this WezTerm pane and hold on exit."""
    executable = find_nethack_binary()
    pane_id = os.environ.get("WEZTERM_PANE")
    if pane_id:
        write_pane_id(pane_id)
        if set_tab_title:
            try:
                run_wezterm(["set-tab-title", "--pane-id", str(pane_id), "NetHack"])
            except CoachError:
                pass

    cwd = str(Path(executable).parent) if sys.platform.startswith("win") else None
    try:
        status = subprocess.call([executable], cwd=cwd)
    except OSError as error:
        raise CoachError(f"could not start NetHack: {error}") from error

    print(f"\nNetHack exited (status {status}). Press Enter to close...")
    try:
        input()
    except (EOFError, KeyboardInterrupt):
        pass
    return 0


def layout() -> int:
    """Split the current WezTerm pane: NetHack left, OpenCode right."""
    current = os.environ.get("WEZTERM_PANE")
    if not current:
        raise CoachError("layout must run inside a WezTerm pane")

    cols = 0
    for pane in list_panes():
        if str(pane.get("pane_id")) == str(current):
            cols = int(pane.get("size", {}).get("cols", 0) or 0)
            break

    args = ["split-pane", "--pane-id", str(current), "--left"]
    if cols >= 160:
        args += ["--cells", "80"]
    else:
        args += ["--percent", "50"]
    script = Path(__file__).resolve()
    args += [
        "--cwd",
        str(script.parent),
        "--",
        sys.executable,
        str(script),
        "run",
        "--no-tab-title",
    ]
    output = run_wezterm(args)
    new_pane = output.strip().splitlines()[-1] if output.strip() else "?"
    print(f"left pane {new_pane}: NetHack | right pane: OpenCode")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nhcoach",
        description="Read and drive a NetHack game running in a WezTerm pane.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    look = sub.add_parser("look", help="print the current game screen")
    look.add_argument("--pane-id")

    status = sub.add_parser("status", help="print parsed HP/level as JSON")
    status.add_argument("--pane-id")

    send = sub.add_parser("send", help="send keys to the game (opt-in!)")
    send.add_argument("text", nargs="?")
    send.add_argument("--stdin", action="store_true")
    send.add_argument("--pane-id")

    watch = sub.add_parser("watch", help="wait for death/low HP/new level")
    watch.add_argument("--pane-id")
    watch.add_argument("--interval", type=float, default=2.0)
    watch.add_argument("--timeout", type=float, default=7200)

    panes = sub.add_parser("panes", help="list WezTerm panes")
    panes.add_argument("--json", action="store_true")

    snapshot = sub.add_parser("snapshot", help="save the current screen")
    snapshot.add_argument("--pane-id")

    sub.add_parser("doctor", help="check Python, WezTerm and NetHack")
    run = sub.add_parser("run", help="launch NetHack in the current pane")
    run.add_argument(
        "--no-tab-title",
        action="store_true",
        help="do not rename the whole tab (used when splitting)",
    )
    sub.add_parser(
        "layout",
        help="split the current pane: NetHack left, OpenCode right",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "run":
            return run_game(set_tab_title=not args.no_tab_title)

        if args.command == "layout":
            return layout()

        if args.command == "doctor":
            return doctor()

        if args.command == "panes":
            panes = list_panes()
            if args.json:
                print(json.dumps(panes, indent=2, ensure_ascii=False))
            else:
                for pane in panes:
                    print(
                        f"{pane.get('pane_id')}\t"
                        f"{'*' if pane.get('is_active') else ' '}\t"
                        f"{pane.get('title', '')}\t{pane.get('cwd', '')}"
                    )
            return 0

        pane = resolve_pane(args.pane_id)

        if args.command == "look":
            print(get_text(pane["pane_id"]))
            return 0

        if args.command == "status":
            print(json.dumps(parse_status(get_text(pane["pane_id"])), ensure_ascii=False))
            return 0

        if args.command == "send":
            text = sys.stdin.read() if args.stdin else args.text
            if not text:
                raise CoachError("send needs text or --stdin")
            send_text(pane["pane_id"], decode_keys(text))
            return 0

        if args.command == "snapshot":
            text = get_text(pane["pane_id"])
            target = app_dir() / "snapshots"
            target.mkdir(parents=True, exist_ok=True)
            path = target / f"{time.strftime('%Y%m%d-%H%M%S')}.txt"
            path.write_text(text, encoding="utf-8")
            print(path)
            return 0

        if args.command == "watch":
            events, state, history = watch_loop(
                lambda: get_text(pane["pane_id"]),
                interval=args.interval,
                timeout=args.timeout,
            )
            if events:
                bundle = save_event_bundle(events, history)
                print(f"EVENT: {', '.join(events)}")
                print(f"SNAPSHOT: {bundle}")
                if history:
                    print("--- last screen ---")
                    print(history[-1])
                return 0
            print("EVENT: timeout")
            return 4

        raise CoachError(f"unknown command: {args.command}")
    except CoachError as error:
        print(f"nhcoach: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
