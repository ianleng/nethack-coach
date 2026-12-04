# nethack-coach

A local, cross-platform NetHack 5.0 teaching system for **Windows** and
**macOS**, driven through **WezTerm**.

The game runs natively on each machine. The coach reads the live game pane
with `wezterm cli get-text` and, only when asked, sends keys with
`wezterm cli send-text`. No WSL, no remote server, no screen scraping.

```
Windows: nethack.exe ─┐
                      ├─ WezTerm pane ── wezterm cli ── nhcoach.py ── OpenCode
macOS:   nethack     ─┘
```

## What is in the box

- **`nhcoach.py`** — the only cross-platform tool: `run`, `look`, `watch`,
  `send`, `status`, `snapshot`, `panes`, `doctor`.
- **`skills/nethack-coach/SKILL.md`** — the OpenCode skill: coaching protocol,
  spoiler levels, death post-mortems, watch mode, safety rules.
- **`curriculum.md`** — phase 0–3 lesson plan.
- **`reference/`** — symbol, command, and post-mortem cheat sheets.
- **`wezterm/nethack.lua`** — F5 launcher.
- **`install.py`** — installs NetHack 5.0.0 and the shared `.nethackrc`.
- **`tests/`** — unit tests; CI runs on Windows and macOS.

## Requirements

- WezTerm (already the terminal on both machines).
- Python 3.10+ (`python` on Windows, `python3` on macOS).
- Windows 10/11 or macOS (Homebrew for the macOS NetHack install).
- OpenCode, with this repo's `skills/` directory added to its config.

## Install (each machine, once)

```bash
git clone <this-repo> ~/apps/nethack-coach
cd ~/apps/nethack-coach
python install.py        # Windows
python3 install.py       # macOS
```

`install.py` does four things:

1. Windows: downloads the official NetHack 5.0.0 zip, verifies its SHA-256,
   and extracts it to `~/apps/nethack-5.0.0`.
   macOS: runs `brew install nethack` (the formula is 5.0.0).
2. Creates `%USERPROFILE%\NetHack\.nethackrc` or `~/.nethackrc` from
   `config/nethackrc.common` (never overwrites an existing file).
3. Creates `~/.nethack-coach/progress.md` from the template.
4. Runs `doctor` and prints the two small config snippets below.

### WezTerm

Add to `~/.config/wezterm/wezterm.lua` on **both** machines, before
`return config`:

```lua
local ok, nh = pcall(dofile, wezterm.home_dir .. '/apps/nethack-coach/wezterm/nethack.lua')
if ok and type(nh) == 'function' then nh(config) end
```

F5 now opens a NetHack tab. The tab stays open after the game exits so the
final screen can be read.

### OpenCode

Add this to `~/.config/opencode/opencode.json` (or `.jsonc`):

```jsonc
"skills": ["~/apps/nethack-coach/skills"]
```

The skill is discovered automatically; no restart is needed. It triggers when
you mention NetHack or ask for coaching.

## Play

- Press **F5** in WezTerm to start the game.
- Ask the coach “看看我现在” to read the screen.
- Ask “盯着点” to run the watcher in the background.
- Ask “帮我按 i” only if you want the coach to send keys; the default is
  read-only.

The coach prints advice in OpenCode, not inside the game window.

## Side-by-side layout

If you want the Nvim-style arrangement — NetHack on the left, OpenCode on the
right — ask the coach, or run this from the OpenCode pane:

```bash
python nhcoach.py layout
```

It splits the current tab to the left (80 cells when the window is wide, 50%
otherwise), launches NetHack there, and leaves OpenCode on the right. It does
not rename the tab, so the OpenCode title stays intact.

Pane navigation is handled by WezTerm, so it works even while OpenCode is
focused:

| Key | Action |
| --- | ------ |
| `Alt+h` / `Alt+l` | focus the left / right pane |
| `Alt+j` / `Alt+k` | focus the pane below / above |
| `Ctrl+\` | cycle panes (with two panes: toggle game ↔ OpenCode) |

On macOS, `Alt` is `Option`; if the IME eats it, use the default
`Ctrl+Shift+Arrow` pane bindings instead.

## CLI

```text
python nhcoach.py doctor
python nhcoach.py look
python nhcoach.py status
python nhcoach.py layout
python nhcoach.py watch --interval 2
python nhcoach.py send "i"
python nhcoach.py snapshot
python nhcoach.py panes
```

- `look` prints the current screen, cleaned of trailing spaces.
- `watch` returns on `death`, `low_hp`, `new_level`, or `level_up`, and writes
  a screen-history snapshot under `~/.nethack-coach/events/`.
- `send` sends literal keys through WezTerm; use it only on request.
- `doctor` checks Python, WezTerm, NetHack, the config file, and the mux.

## Data locations

| Data | Location |
| ---- | -------- |
| NetHack (Windows) | `~/apps/nethack-5.0.0` |
| NetHack (macOS) | Homebrew (`brew --prefix nethack`) |
| NetHack config | `%USERPROFILE%\NetHack\.nethackrc` / `~/.nethackrc` |
| Coach progress | `~/.nethack-coach/progress.md` |
| Event snapshots | `~/.nethack-coach/events/` |
| Pane id | `~/.nethack-coach/pane` |

Saves stay with the game and are **not** synced between Windows and macOS;
NetHack saves are platform-specific. Sync the repo and, if you want, a private
progress file; do not sync saves.

## Troubleshooting

**`look` says no NetHack pane found.**
Press F5 in WezTerm. If the game is already running, run
`python nhcoach.py panes` and pass `--pane-id`.

**`wezterm cli` fails / no server.**
Start WezTerm (a GUI window, not just an SSH session). The helper uses
`--no-auto-start` so it will not create a hidden mux server.

**`get-text` returns an empty or shell screen.**
The game must be in a WezTerm pane, in the tty interface. Check
`config/nethackrc.common` has `OPTIONS=windowtype:tty`.

**NetHack version is not 5.0.0.**
Windows: re-download the official zip. macOS: `brew upgrade nethack` or
`brew reinstall nethack`. `doctor` prints the version path.

**Python not found on macOS.**
Install Xcode Command Line Tools (`xcode-select --install`) or
`brew install python`.

**F5 is already used.**
Edit `wezterm/nethack.lua` and change the key; the module skips the binding
with a warning instead of silently overriding an existing one.

## Design notes

- The OS boundary is WezTerm's mux, not the terminal API. Windows ConPTY and
  macOS PTYs are both hidden behind `wezterm cli`.
- `get-text` is plain text; color is lost. When blessed/cursed status matters,
  the coach asks you to open inventory with `i`.
- The watcher is a sentinel, not a per-second commentator: it exits on a
  notable event and the agent then reads the snapshot.

## License

Original code and documentation: MIT. NetHack itself is not included and is
distributed under the NetHack General Public License.
