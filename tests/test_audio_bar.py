"""Audio routing touches only microphone recording streams after an explicit choice."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class AudioBarTests(unittest.TestCase):
    def setUp(self):
        loader = SourceFileLoader('audio_bar', str(ROOT / 'home/.local/bin/audio-barra'))
        self.mod = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(self.mod)

    @staticmethod
    def response(data):
        return subprocess.CompletedProcess([], 0, json.dumps(data), '')

    def test_missing_input_never_changes_any_route(self):
        with patch.object(self.mod, 'run', return_value=self.response([])) as run:
            with self.assertRaises(ValueError):
                self.mod.route_input('unplugged')
            self.assertEqual(run.call_count, 1)

    def test_monitor_cannot_be_selected_as_microphone(self):
        with patch.object(self.mod, 'run', return_value=self.response([{'index': 1, 'name': 'output.monitor'}])) as run:
            with self.assertRaises(ValueError):
                self.mod.route_input('output.monitor')
            self.assertEqual(run.call_count, 1)

    def test_only_mic_streams_move_preserving_desktop_capture_and_existing_target(self):
        sources = [{'index': 1, 'name': 'selected-mic'}, {'index': 2, 'name': 'old-mic'},
                   {'index': 3, 'name': 'output.monitor'}]
        streams = [
            {'index': 11, 'source': 2, 'properties': {'application.name': 'Browser input'}},
            {'index': 12, 'source': 3, 'properties': {'application.name': 'OBS'}},
            {'index': 13, 'source': 1, 'properties': {'application.name': 'Call'}},
            {'index': 14, 'source': 2, 'properties': {'application.name': 'System monitor'}},
        ]
        with patch.object(self.mod, 'run', side_effect=[self.response(sources), self.response(streams), self.response({})]) as run:
            self.assertEqual(self.mod.route_input('selected-mic'), {'ok': True, 'moved': 1})
        self.assertEqual(run.call_args.args[0], ['pactl', 'move-source-output', '11', 'selected-mic'])
        self.assertEqual(run.call_count, 3)

    def test_route_failure_is_not_reported_as_success(self):
        sources = [{'index': 1, 'name': 'mic'}]
        streams = [{'index': 10, 'source': 2, 'properties': {}}]
        with patch.object(self.mod, 'run', side_effect=[self.response(sources), self.response(streams),
                                                      subprocess.CalledProcessError(1, 'pactl')]):
            with self.assertRaises(subprocess.CalledProcessError):
                self.mod.route_input('mic')


if __name__ == '__main__':
    unittest.main()
