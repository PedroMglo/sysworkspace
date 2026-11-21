from pathlib import Path
from contextlib import redirect_stdout
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from workstation_core import asus_power  # noqa: E402


class AsusPowerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.values = {'acProfileName': '', 'batteryProfileName': '',
                       'batteryAutoPowerSaver': True, 'batteryLowThreshold': 20}
        self.config = {'PlatformProfileOnBattery': 0, 'ChangePlatformProfileOnBattery': True,
                       'PlatformProfileOnAc': 1, 'ChangePlatformProfileOnAc': True}
        self.ppd = 'balanced'
        self.write('repo/domains/desktop/home/.config/dms/settings.json', json.dumps(self.values))
        for path, value in [('class/dmi/id/product_name', asus_power.PRODUCT), ('class/power_supply/AC0/online', 0),
                            ('class/power_supply/BAT0/capacity', 32), ('class/power_supply/BAT0/status', 'Discharging'),
                            ('firmware/acpi/platform_profile', 'balanced')]:
            self.write('sys/' + path, value)
        self.write('state/hypr/perfil', 'perfil\tequilibrado\nanterior\tautonomia')
        self.cpu(0, 1, 5157895, 5157000)
        self.cpu(4, 1, 3289474, 3289474)

    def write(self, path, value):
        path = self.base / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value))

    def cpu(self, index, boost, hardware, effective):
        for name, value in [('boost', boost), ('cpuinfo_max_freq', hardware), ('scaling_max_freq', effective)]:
            self.write(f'sys/devices/system/cpu/cpufreq/policy{index}/{name}', value)

    def run_readonly(self, argv):
        if argv[0] == '/usr/bin/dms':
            self.assertEqual(argv[1:-1], ['ipc', 'call', 'settings', 'get'])
            return json.dumps(self.values.get(argv[-1]))
        self.assertEqual(argv[:6], ['/usr/bin/busctl', '--system', '--auto-start=no',
                                    '--allow-interactive-authorization=no', '--json=short', 'get-property'])
        if argv[-1] == 'ActiveProfile':
            return json.dumps({'type': 's', 'data': self.ppd})
        return '\n'.join(json.dumps({'type': t, 'data': self.config.get(k)})
                         for k, t in asus_power.ASUS_PROPERTIES.items())

    def snapshot(self, run=None):
        return asus_power.snapshot(self.base / 'repo', self.base / 'sys', self.base / 'state',
                                   run if run is not None else self.run_readonly)

    def test_balanced_and_manual_power_saver_above_threshold(self):
        result = self.snapshot()
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['runtime']['session_matches_ppd'])
        self.assertFalse(result['runtime']['automatic_saver_condition'])
        self.assertFalse(any(g['historical_2ghz_signature'] for g in result['runtime']['cpufreq']))
        self.ppd = 'power-saver'
        self.write('sys/firmware/acpi/platform_profile', 'quiet')
        self.cpu(0, 0, 2000000, 2000000)
        self.cpu(4, 0, 2000000, 2000000)
        result = self.snapshot()
        self.assertEqual(result['status'], 'ok')
        self.assertFalse(result['runtime']['session_matches_ppd'])
        self.assertFalse(result['runtime']['cpufreq'][0]['historical_2ghz_signature'])

    def test_threshold_and_active_supply(self):
        for pct, online, status, matches in [(21, 0, 'Discharging', False), (20, 0, 'Discharging', True),
                                              (19, 0, 'Discharging', True), (19, 1, 'Charging', False)]:
            with self.subTest(pct=pct, online=online):
                self.write('sys/class/power_supply/BAT0/capacity', pct)
                self.write('sys/class/power_supply/AC0/online', online)
                self.write('sys/class/power_supply/BAT0/status', status)
                result = self.snapshot()
                self.assertIs(result['runtime']['automatic_saver_condition'], matches)
                self.assertEqual(result['status'], 'ok')

    def test_drift_is_persistent_and_historical_cap_is_observed(self):
        self.config['ChangePlatformProfileOnBattery'] = False
        self.values['batteryLowThreshold'] = 12
        self.cpu(4, 1, 3289474, 2000000)
        result = self.snapshot()
        self.assertEqual(result['status'], 'drift')
        self.assertEqual({k for k, v in result['policy'].items() if v['status'] == 'drift'},
                         {'ChangePlatformProfileOnBattery', 'batteryLowThreshold'})
        self.assertEqual(result['runtime']['cpufreq'][1]['policies'], [4])
        self.assertTrue(result['runtime']['cpufreq'][1]['historical_2ghz_signature'])

    def test_unavailable_and_partial_telemetry(self):
        result = self.snapshot(lambda _: '')
        self.assertEqual(result['status'], 'unknown')
        self.assertIsNone(result['runtime']['ppd'])
        self.assertIsNone(result['runtime']['automatic_saver_condition'])
        (self.base / 'sys/devices/system/cpu/cpufreq/policy0/boost').unlink()
        self.assertIsNone(self.snapshot()['runtime']['cpufreq'][0]['historical_2ghz_signature'])
        self.write('sys/class/dmi/id/product_name', 'Other machine')
        self.assertEqual(self.snapshot(lambda _: self.fail('other machine queried'))['status'], 'not-applicable')


    def test_cli_routes_read_only_and_reports_drift(self):
        import workstation
        self.values['batteryAutoPowerSaver'] = False
        result = self.snapshot()
        stream = io.StringIO()
        with patch.object(asus_power, 'snapshot', return_value=result) as query, redirect_stdout(stream):
            self.assertEqual(workstation.main(['power-status', '--json']), 1)
        self.assertEqual(query.call_args.args[:2], (ROOT, Path('/sys')))
        self.assertEqual(json.loads(stream.getvalue()), result)

    def test_incomplete_source_and_malformed_bool(self):
        self.write('repo/domains/desktop/home/.config/dms/settings.json', '{}')
        self.config['ChangePlatformProfileOnBattery'] = 1
        data = self.snapshot()
        self.assertEqual(data['status'], 'unknown')
        self.assertIsNone(data['policy']['ChangePlatformProfileOnBattery']['actual'])
        self.assertIs(data['policy']['batteryLowThreshold']['expected'], None)


if __name__ == '__main__':
    unittest.main()
