import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "nethack-coach"))

import nhcoach


class CleanScreenTests(unittest.TestCase):
    def test_strips_trailing_spaces_but_keeps_leading(self):
        raw = "  ####   \n  #  @   \n\n"
        self.assertEqual(nhcoach.clean_screen(raw), "  ####\n  #  @")

    def test_keeps_internal_blank_lines(self):
        raw = "a\n\nb\n\n\n"
        self.assertEqual(nhcoach.clean_screen(raw), "a\n\nb")


class ParseStatusTests(unittest.TestCase):
    def test_parses_hp_and_depth(self):
        screen = (
            "  -----\n"
            "  |@..|\n"
            "Valkyrie  St:16 Dx:14 Co:16 In:8 Wi:7 Ch:8  Neutral  "
            "Dlvl:1 $:0 HP:12(18) Pw:3(3) AC:7  Xp:2/15 T:42\n"
        )
        status = nhcoach.parse_status(screen)
        self.assertEqual(status["hp"], 12)
        self.assertEqual(status["hp_max"], 18)
        self.assertEqual(status["dlvl"], 1)

    def test_parses_hp_without_max(self):
        screen = "Hero  Dlvl:3 HP:5 Pw:0 AC:9\n"
        status = nhcoach.parse_status(screen)
        self.assertEqual(status["hp"], 5)
        self.assertIsNone(status["hp_max"])
        self.assertEqual(status["dlvl"], 3)

    def test_parses_tutorial_location(self):
        screen = "Hero  Tutorial:1 $:0 HP:14(14) Pw:5(5) AC:4\n"
        status = nhcoach.parse_status(screen)
        self.assertEqual(status["tutorial"], 1)
        self.assertIsNone(status["dlvl"])


class DetectEventTests(unittest.TestCase):
    def test_detects_death(self):
        events, _ = nhcoach.detect_events("You die...\n", None)
        self.assertIn("death", events)

    def test_detects_low_hp_once(self):
        screen = "Hero Dlvl:2 HP:3(18) Pw:0 AC:9\n"
        events, state = nhcoach.detect_events(screen, None)
        self.assertIn("low_hp", events)
        events, state = nhcoach.detect_events(screen, state)
        self.assertNotIn("low_hp", events)

    def test_detects_new_level(self):
        first = "Hero Dlvl:2 HP:18(18) Pw:0 AC:9\n"
        second = "Hero Dlvl:3 HP:18(18) Pw:0 AC:9\n"
        _, state = nhcoach.detect_events(first, None)
        events, _ = nhcoach.detect_events(second, state)
        self.assertIn("new_level", events)

    def test_detects_level_up(self):
        events, _ = nhcoach.detect_events("Welcome to experience level 3!\n", None)
        self.assertIn("level_up", events)

    def test_detects_tutorial_level_change(self):
        first = "Hero Tutorial:1 HP:14(14)\n"
        second = "Hero Tutorial:2 HP:14(14)\n"
        _, state = nhcoach.detect_events(first, None)
        events, _ = nhcoach.detect_events(second, state)
        self.assertIn("new_level", events)

    def test_detects_game_started_after_character_selection(self):
        selection = "Pick a role or profession\nWho are you? Leng\n"
        game = "Leng the Valkyrie  Dlvl:1 HP:16(16) Pw:0 AC:7\n"
        events, state = nhcoach.detect_events(selection, None)
        self.assertNotIn("game_started", events)
        events, _ = nhcoach.detect_events(game, state)
        self.assertIn("game_started", events)

    def test_midgame_first_screen_is_not_game_started(self):
        game = "Leng the Valkyrie  Dlvl:1 HP:16(16) Pw:0 AC:7\n"
        events, _ = nhcoach.detect_events(game, None)
        self.assertNotIn("game_started", events)


def pane(pid, title, cwd="/home/me", active=False):
    return {"pane_id": pid, "title": title, "cwd": cwd, "is_active": active}


class SelectPaneTests(unittest.TestCase):
    def test_preferred_id_wins(self):
        panes = [pane(1, "pwsh"), pane(2, "nethack")]
        self.assertEqual(nhcoach.select_pane(panes, preferred_id=1)["pane_id"], 1)

    def test_matches_title(self):
        panes = [pane(1, "pwsh"), pane(2, "NetHack.exe")]
        self.assertEqual(nhcoach.select_pane(panes)["pane_id"], 2)

    def test_matches_cwd(self):
        panes = [pane(1, "pwsh"), pane(2, "pwsh", cwd="/Users/me/apps/nethack-5.0.0")]
        self.assertEqual(nhcoach.select_pane(panes)["pane_id"], 2)

    def test_prefers_active_when_ambiguous(self):
        panes = [pane(1, "nethack"), pane(2, "nethack", active=True)]
        self.assertEqual(nhcoach.select_pane(panes)["pane_id"], 2)

    def test_raises_when_ambiguous_without_active(self):
        panes = [pane(1, "nethack"), pane(2, "nethack")]
        with self.assertRaises(nhcoach.CoachError):
            nhcoach.select_pane(panes)

    def test_raises_when_missing(self):
        with self.assertRaises(nhcoach.CoachError):
            nhcoach.select_pane([pane(1, "pwsh")])

    def test_game_title_beats_incidental_mention(self):
        panes = [
            pane(7, "OC | NetHack 实时指导", cwd="/Users/me/project"),
            pane(11, "NetHack.exe", cwd="/Users/me/apps/nethack-5.0.0"),
        ]
        self.assertEqual(nhcoach.select_pane(panes)["pane_id"], 11)

    def test_cwd_beats_incidental_title(self):
        panes = [
            pane(7, "OC | NetHack 实时指导", cwd="/Users/me/project"),
            pane(11, "pwsh.exe", cwd="/Users/me/apps/nethack-5.0.0"),
        ]
        self.assertEqual(nhcoach.select_pane(panes)["pane_id"], 11)

    def test_incidental_mention_alone_is_not_enough(self):
        panes = [pane(7, "OC | NetHack 实时指导", cwd="/Users/me/project")]
        with self.assertRaises(nhcoach.CoachError):
            nhcoach.select_pane(panes)


class WezTermTests(unittest.TestCase):
    def test_find_wezterm_on_path(self):
        with mock.patch.object(nhcoach.shutil, "which", return_value="/usr/bin/wezterm"):
            self.assertEqual(nhcoach.find_wezterm_binary(), "/usr/bin/wezterm")

    def test_list_panes_parses_json(self):
        payload = '[{"pane_id": 7, "title": "nethack"}]'
        with mock.patch.object(nhcoach, "run_wezterm", return_value=payload) as run:
            panes = nhcoach.list_panes()
        self.assertEqual(panes[0]["pane_id"], 7)
        args = run.call_args.args[0]
        self.assertIn("list", args)
        self.assertIn("json", args)

    def test_get_text_cleans_screen(self):
        with mock.patch.object(nhcoach, "run_wezterm", return_value="a   \n\n"):
            self.assertEqual(nhcoach.get_text(3), "a")

    def test_send_text_uses_no_paste_and_stdin(self):
        with mock.patch.object(nhcoach, "run_wezterm", return_value="") as run:
            nhcoach.send_text(5, "i")
        args, kwargs = run.call_args
        self.assertIn("--no-paste", args[0])
        self.assertEqual(kwargs["input_text"], "i")

    def test_run_wezterm_reports_failure(self):
        failed = mock.Mock(returncode=1, stdout="", stderr="no server")
        with mock.patch.object(nhcoach, "find_wezterm_binary", return_value="wezterm"):
            with mock.patch.object(nhcoach.subprocess, "run", return_value=failed):
                with self.assertRaises(nhcoach.CoachError):
                    nhcoach.run_wezterm(["list"])

    def test_resolve_pane_uses_saved_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(nhcoach, "home_dir", return_value=Path(tmp)):
                nhcoach.app_dir().mkdir()
                nhcoach.pane_file().write_text("9")
                panes = [pane(1, "pwsh"), pane(9, "nethack")]
                with mock.patch.object(nhcoach, "list_panes", return_value=panes):
                    self.assertEqual(nhcoach.resolve_pane()["pane_id"], 9)


class DecodeKeysTests(unittest.TestCase):
    def test_decodes_escape_and_enter(self):
        self.assertEqual(nhcoach.decode_keys("i{ESC}"), "i\x1b")
        self.assertEqual(nhcoach.decode_keys("{ENTER}"), "\r")

    def test_leaves_unknown_tokens_alone(self):
        self.assertEqual(nhcoach.decode_keys("abc{XYZ}"), "abc{XYZ}")

    def test_plain_text_unchanged(self):
        self.assertEqual(nhcoach.decode_keys("hjkl"), "hjkl")


class WatchLoopTests(unittest.TestCase):
    def test_returns_event_and_history(self):
        screens = iter(["Hero Dlvl:2 HP:18(18)\n", "Hero Dlvl:2 HP:3(18)\n"])
        ticks = iter(range(100))
        events, state, history = nhcoach.watch_loop(
            lambda: next(screens),
            interval=1,
            timeout=10,
            clock=lambda: next(ticks),
            sleep=lambda _: None,
        )
        self.assertEqual(events, ["low_hp"])
        self.assertEqual(len(history), 2)
        self.assertEqual(state["dlvl"], 2)

    def test_times_out_without_events(self):
        ticks = iter(range(100))
        events, _, history = nhcoach.watch_loop(
            lambda: "Hero Dlvl:2 HP:18(18)\n",
            interval=1,
            timeout=3,
            clock=lambda: next(ticks),
            sleep=lambda _: None,
        )
        self.assertEqual(events, [])
        self.assertEqual(len(history), 3)


class EventBundleTests(unittest.TestCase):
    def test_writes_screens_and_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = nhcoach.save_event_bundle(
                ["death"], ["one", "two"], base=Path(tmp)
            )
            self.assertEqual((target / "00.txt").read_text(), "one")
            self.assertEqual((target / "01.txt").read_text(), "two")
            self.assertEqual((target / "events.txt").read_text(), "death")


class ConfigPathTests(unittest.TestCase):
    def test_windows_path(self):
        with mock.patch.object(nhcoach.sys, "platform", "win32"):
            with mock.patch.object(nhcoach, "home_dir", return_value=Path("/home/u")):
                self.assertEqual(
                    nhcoach.config_path(), Path("/home/u/NetHack/.nethackrc")
                )

    def test_macos_path(self):
        with mock.patch.object(nhcoach.sys, "platform", "darwin"):
            with mock.patch.object(nhcoach, "home_dir", return_value=Path("/home/u")):
                self.assertEqual(nhcoach.config_path(), Path("/home/u/.nethackrc"))


class RunGameTests(unittest.TestCase):
    def test_writes_pane_and_runs_binary(self):
        with mock.patch.object(nhcoach, "find_nethack_binary", return_value="/exe/nethack.exe"):
            with mock.patch.object(nhcoach, "write_pane_id") as write:
                with mock.patch.object(nhcoach, "run_wezterm"):
                    with mock.patch.object(nhcoach.subprocess, "call", return_value=0) as call:
                        with mock.patch("builtins.input", return_value=""):
                            with mock.patch.dict(os.environ, {"WEZTERM_PANE": "11"}):
                                code = nhcoach.run_game()
        self.assertEqual(code, 0)
        write.assert_called_once_with("11")
        call.assert_called_once()
        self.assertEqual(call.call_args.args[0][0], "/exe/nethack.exe")

    def test_can_skip_tab_title_for_a_split(self):
        with mock.patch.object(nhcoach, "find_nethack_binary", return_value="/exe/nethack.exe"):
            with mock.patch.object(nhcoach, "write_pane_id"):
                with mock.patch.object(nhcoach, "run_wezterm") as run:
                    with mock.patch.object(nhcoach.subprocess, "call", return_value=0):
                        with mock.patch("builtins.input", return_value=""):
                            with mock.patch.dict(os.environ, {"WEZTERM_PANE": "11"}):
                                nhcoach.run_game(set_tab_title=False)
        run.assert_not_called()


class LayoutTests(unittest.TestCase):
    def test_layout_splits_left_with_80_cells_on_wide_pane(self):
        panes = [{"pane_id": 7, "size": {"cols": 287}}]
        with mock.patch.dict(os.environ, {"WEZTERM_PANE": "7"}):
            with mock.patch.object(nhcoach, "list_panes", return_value=panes):
                with mock.patch.object(nhcoach, "run_wezterm", return_value="12") as run:
                    code = nhcoach.main(["layout"])
        self.assertEqual(code, 0)
        args = run.call_args.args[0]
        self.assertIn("split-pane", args)
        self.assertIn("--left", args)
        self.assertIn("--cells", args)
        self.assertIn("run", args)
        self.assertIn("--no-tab-title", args)

    def test_layout_uses_percent_on_narrow_pane(self):
        panes = [{"pane_id": 7, "size": {"cols": 120}}]
        with mock.patch.dict(os.environ, {"WEZTERM_PANE": "7"}):
            with mock.patch.object(nhcoach, "list_panes", return_value=panes):
                with mock.patch.object(nhcoach, "run_wezterm", return_value="12") as run:
                    nhcoach.main(["layout"])
        args = run.call_args.args[0]
        self.assertIn("--percent", args)
        self.assertNotIn("--cells", args)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = nhcoach.main(argv)
        return code, buffer.getvalue()

    def test_look_prints_screen(self):
        with mock.patch.object(nhcoach, "resolve_pane", return_value={"pane_id": 3}):
            with mock.patch.object(nhcoach, "get_text", return_value="MAP"):
                code, output = self.run_cli(["look"])
        self.assertEqual(code, 0)
        self.assertEqual(output.strip(), "MAP")

    def test_status_prints_json(self):
        with mock.patch.object(nhcoach, "resolve_pane", return_value={"pane_id": 3}):
            with mock.patch.object(nhcoach, "get_text", return_value="Hero Dlvl:2 HP:5(10)"):
                code, output = self.run_cli(["status"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["hp"], 5)

    def test_send_passes_text(self):
        with mock.patch.object(nhcoach, "resolve_pane", return_value={"pane_id": 3}):
            with mock.patch.object(nhcoach, "send_text") as send:
                code, _ = self.run_cli(["send", "i"])
        self.assertEqual(code, 0)
        send.assert_called_once_with(3, "i")

    def test_watch_reports_events(self):
        with mock.patch.object(nhcoach, "resolve_pane", return_value={"pane_id": 3}):
            with mock.patch.object(
                nhcoach,
                "watch_loop",
                return_value=(["death"], {}, ["final screen"]),
            ):
                code, output = self.run_cli(["watch"])
        self.assertEqual(code, 0)
        self.assertIn("death", output)


class FindBinaryTests(unittest.TestCase):
    def test_finds_windows_portable_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            exe = home / "apps" / "nethack-5.0.0" / "nethack.exe"
            exe.parent.mkdir(parents=True)
            exe.write_text("")
            with mock.patch.object(nhcoach.sys, "platform", "win32"):
                with mock.patch.object(nhcoach, "home_dir", return_value=home):
                    with mock.patch.object(nhcoach.shutil, "which", return_value=None):
                        path = nhcoach.find_nethack_binary()
                        self.assertEqual(Path(path), exe)

    def test_finds_macos_nethack_on_path(self):
        with mock.patch.object(nhcoach.sys, "platform", "darwin"):
            with mock.patch.object(nhcoach.shutil, "which", return_value="/opt/homebrew/bin/nethack"):
                self.assertEqual(nhcoach.find_nethack_binary(), "/opt/homebrew/bin/nethack")

    def test_raises_when_nethack_missing(self):
        with mock.patch.object(nhcoach.sys, "platform", "linux"):
            with mock.patch.object(nhcoach.shutil, "which", return_value=None):
                with self.assertRaises(nhcoach.CoachError):
                    nhcoach.find_nethack_binary()


if __name__ == "__main__":
    unittest.main()
