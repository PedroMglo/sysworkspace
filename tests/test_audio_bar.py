"""Microphone changes preserve playback even when Bluetooth replaces its nodes."""
from repo_sources import source as repo_source
from copy import deepcopy
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SONY = 'bluez_input.sony'
OUTPUT = 'bluez_output.sony.1'
USB = 'usb-output'
CARD = 'bluez_card.sony'


class AudioServer:
    def __init__(self, bluetooth=False):
        self.now = 0
        self.commands = []
        self.default_sink = OUTPUT
        self.default_source = 'old-mic'
        self.data = {
            'sources': [
                {'index': 1, 'name': 'old-mic'},
                {'index': 2, 'name': SONY if bluetooth else 'selected-mic',
                 'properties': {'device.name': CARD}},
                {'index': 50, 'name': OUTPUT + '.monitor'},
            ],
            'source-outputs': [
                {'index': 11, 'source': 1, 'client': 100, 'properties': {'application.name': 'Browser input'}},
                {'index': 12, 'source': 50, 'client': 101, 'properties': {'application.name': 'OBS'}},
                {'index': 13, 'source': 2, 'client': 102, 'properties': {'application.name': 'Call'}},
                {'index': 14, 'source': 1, 'client': 103, 'properties': {'application.name': 'System monitor'}},
            ],
            'sinks': [{'index': 5, 'name': OUTPUT}, {'index': 6, 'name': USB}],
            'sink-inputs': [
                {'index': 21, 'sink': 5, 'client': 100},
                {'index': 22, 'sink': 6, 'client': 200},
            ],
            'cards': [{'index': 9, 'name': CARD, 'active_profile': 'headset-head-unit',
                       'properties': {'device.description': 'WF-1000XM6'},
                       'profiles': {'headset-head-unit-msbc': {
                           'description': 'Headset Head Unit (HSP/HFP, codec MSBC)', 'available': True}}}],
        }
        self.fail_capture = False
        self.disconnect = False
        self.late_rebuild = False
        self.rebuilt = False

    def rebuild_output(self):
        self.data['sinks'][0]['index'] = 25
        self.default_sink = USB
        self.data['sink-inputs'][0]['sink'] = 6
        self.rebuilt = True

    def sleep(self, seconds):
        self.now += seconds
        if self.late_rebuild and not self.rebuilt and self.now >= 2.5:
            self.rebuild_output()

    def run(self, args):
        self.commands.append(args)
        result = ''
        if args[1:3] == ['--format=json', 'list']:
            result = json.dumps(deepcopy(self.data[args[3]]))
        elif args[1] == 'get-default-sink':
            result = self.default_sink
        elif args[1] == 'set-default-sink':
            self.default_sink = args[2]
        elif args[1] == 'set-default-source':
            self.default_source = args[2]
        elif args[1] == 'set-card-profile':
            self.data['cards'][0]['active_profile'] = args[3]
            self.data['sources'][1]['index'] = 20
            self.data['sources'][2]['index'] = 250
            self.data['source-outputs'][1]['source'] = 250  # OBS follows a recreated monitor.
            self.rebuild_output()
            if self.disconnect:
                del self.data['sources'][1]
        elif args[1] == 'move-source-output':
            if self.fail_capture:
                raise subprocess.CalledProcessError(1, args, stderr='capture failed')
            target = next(s['index'] for s in self.data['sources'] if s['name'] == args[3])
            next(s for s in self.data['source-outputs'] if s['index'] == int(args[2]))['source'] = target
        elif args[1] == 'move-sink-input':
            target = next(s['index'] for s in self.data['sinks'] if s['name'] == args[3])
            next(s for s in self.data['sink-inputs'] if s['index'] == int(args[2]))['sink'] = target
        else:
            raise AssertionError(args)
        return subprocess.CompletedProcess(args, 0, result, '')


class AudioBarTests(unittest.TestCase):
    def setUp(self):
        loader = SourceFileLoader('audio_bar', str(repo_source('.local/bin/audio-barra')))
        self.mod = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(self.mod)

    def route(self, server, name):
        with patch.object(self.mod, 'run', side_effect=server.run), \
                patch.object(self.mod.time, 'monotonic', side_effect=lambda: server.now), \
                patch.object(self.mod.time, 'sleep', side_effect=server.sleep):
            return self.mod.route_input(name)

    @staticmethod
    def mutations(server, verb):
        return [c for c in server.commands if c[1] == verb]

    def test_missing_input_never_changes_any_route(self):
        server = AudioServer()
        with self.assertRaises(ValueError):
            self.route(server, 'unplugged')
        self.assertEqual(len(server.commands), 1)

    def test_monitor_cannot_be_selected_as_microphone(self):
        server = AudioServer()
        with self.assertRaises(ValueError):
            self.route(server, OUTPUT + '.monitor')
        self.assertEqual(len(server.commands), 1)

    def test_only_mic_streams_move_preserving_desktop_capture_and_existing_target(self):
        server = AudioServer()
        self.assertEqual(self.route(server, 'selected-mic'), {'ok': True, 'moved': 1})
        self.assertEqual(self.mutations(server, 'move-source-output'),
                         [['pactl', 'move-source-output', '11', 'selected-mic']])
        self.assertEqual(server.default_source, 'selected-mic')
        self.assertFalse(self.mutations(server, 'set-card-profile'))
        self.assertFalse(self.mutations(server, 'move-sink-input'))

    def test_route_failure_is_not_reported_as_success(self):
        server = AudioServer()
        server.fail_capture = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.route(server, 'selected-mic')

    def test_bluetooth_recreation_restores_default_and_per_app_output(self):
        server = AudioServer(bluetooth=True)
        result = self.route(server, SONY)
        self.assertTrue(result['ok'])
        self.assertEqual(server.default_sink, OUTPUT)
        self.assertEqual([s['sink'] for s in server.data['sink-inputs']], [25, 6])
        self.assertEqual(self.mutations(server, 'set-card-profile'),
                         [['pactl', 'set-card-profile', CARD, 'headset-head-unit-msbc']])
        self.assertEqual(server.data['source-outputs'][0]['source'], 20)
        self.assertEqual(server.data['source-outputs'][1]['source'], 250)
        self.assertFalse(any(c[1].startswith(('set-sink-mute', 'set-sink-volume')) for c in server.commands))

    def test_delayed_a2dp_restore_is_covered_when_leaving_bluetooth_microphone(self):
        server = AudioServer()
        server.data['sources'][0]['name'] = 'bluez_input.previous'
        server.late_rebuild = True
        self.route(server, 'selected-mic')
        self.assertTrue(server.rebuilt)
        self.assertEqual(server.default_sink, OUTPUT)
        self.assertEqual(server.data['sink-inputs'][0]['sink'], 25)

    def test_unrelated_headset_profile_is_preserved(self):
        server = AudioServer(bluetooth=True)
        server.data['cards'][0]['properties']['device.description'] = 'MOMENTUM 4'
        self.route(server, SONY)
        self.assertFalse(self.mutations(server, 'set-card-profile'))

    def test_unavailable_msbc_profile_is_not_selected(self):
        server = AudioServer(bluetooth=True)
        server.data['cards'][0]['profiles']['headset-head-unit-msbc']['available'] = False
        self.route(server, SONY)
        self.assertFalse(self.mutations(server, 'set-card-profile'))

    def test_failed_capture_move_still_restores_playback(self):
        server = AudioServer(bluetooth=True)
        server.fail_capture = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.route(server, SONY)
        self.assertEqual(server.default_sink, OUTPUT)
        self.assertEqual(server.data['sink-inputs'][0]['sink'], 25)

    def test_disconnected_microphone_does_not_change_default_input(self):
        server = AudioServer(bluetooth=True)
        server.disconnect = True
        with self.assertRaises(ValueError):
            self.route(server, SONY)
        self.assertEqual(server.default_source, 'old-mic')
        self.assertEqual(server.default_sink, OUTPUT)

    def test_missing_old_output_is_reported_without_moving_apps_to_another_output(self):
        server = AudioServer(bluetooth=True)
        server.default_sink = 'unplugged-output'
        result = self.route(server, SONY)
        self.assertIn('warning', result)
        self.assertFalse(self.mutations(server, 'set-default-sink'))
        self.assertEqual(server.default_sink, USB)

    def test_closed_and_new_playback_streams_are_left_alone(self):
        server = AudioServer(bluetooth=True)
        snapshot = (OUTPUT, [(21, 100, OUTPUT), (22, 200, USB)])
        server.data['sink-inputs'] = [
            {'index': 21, 'sink': 6, 'client': 999},  # A different client is not an old stream.
            {'index': 33, 'sink': 6, 'client': 300},
        ]
        with patch.object(self.mod, 'run', side_effect=server.run):
            self.mod.restore_playback(snapshot)
        self.assertFalse(self.mutations(server, 'move-sink-input'))

    def test_disconnected_per_app_output_is_reported(self):
        server = AudioServer()
        snapshot = (OUTPUT, [(21, 100, 'disconnected-headphones')])
        with patch.object(self.mod, 'run', side_effect=server.run):
            warnings = self.mod.restore_playback(snapshot)
        self.assertTrue(warnings)
        self.assertFalse(self.mutations(server, 'move-sink-input'))

    def test_translated_profile_description_does_not_break_model_workaround(self):
        card = AudioServer(bluetooth=True).data['cards'][0]
        card['profiles']['headset-head-unit-msbc']['description'] = 'Perfil de chamadas'
        self.assertEqual(self.mod.compatible_profile(card), 'headset-head-unit-msbc')


if __name__ == '__main__':
    unittest.main()
