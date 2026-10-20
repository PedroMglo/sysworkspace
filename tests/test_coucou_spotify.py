"""The explicit playback launcher must preserve existing windows and focus."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


PATH = Path(__file__).resolve().parents[1] / "domains/desktop/home/.local/bin/coucou-spotify-background"
loader = importlib.machinery.SourceFileLoader("spotify_background", str(PATH))
spec = importlib.util.spec_from_loader(loader.name, loader)
helper = importlib.util.module_from_spec(spec)
loader.exec_module(helper)


class BackgroundSpotifyTests(unittest.TestCase):
    @patch.dict(helper.os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "test"})
    @patch.object(helper.shutil, "which", return_value="/usr/bin/available")
    @patch.object(helper.subprocess, "check_output")
    @patch.object(helper.subprocess, "run")
    def test_existing_window_is_never_moved_or_raised(self, run, output, which):
        output.return_value = json.dumps([{"initialClass": "Spotify", "address": "0x123"}]).encode()
        self.assertEqual(helper.main(), 0)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0], ["flatpak", "info", "com.spotify.Client"])

    @patch.dict(helper.os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "test"})
    @patch.object(helper.shutil, "which", return_value="/usr/bin/available")
    @patch.object(helper.subprocess, "check_output", return_value=b"[]")
    @patch.object(helper.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "ok\n"))
    def test_launch_rule_is_silent_and_applies_only_to_new_process(self, run, output, which):
        self.assertEqual(helper.main(), 0)
        args = run.call_args.args[0]
        self.assertEqual(args[:2], ["hyprctl", "eval"])
        self.assertIn('workspace="special:spotify silent"', args[2])
        self.assertIn("no_initial_focus=true", args[2])
        self.assertIn('match={class="^(spotify|Spotify)$"}', args[2])
        self.assertIn("timeout=15000", args[2])
        self.assertIn("sysworkspaceSpotifyBackgroundRule:set_enabled(false)", args[2])

    @patch.dict(helper.os.environ, {}, clear=True)
    @patch.object(helper.subprocess, "run")
    def test_unsupported_desktop_does_not_launch_anything(self, run):
        self.assertEqual(helper.main(), 1)
        run.assert_not_called()
