"""protonvpn-app-session com módulos Proton/GTK simulados: cada patch aplica-se,
deteta quando o upstream muda e o estado distingue reconexão de cosmético."""
from repo_sources import source as repo_source
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

SCRIPT = repo_source('.local/bin/protonvpn-app-session')
BASE = 'proton.vpn.app.gtk'


def load():
    loader = importlib.machinery.SourceFileLoader('pvpn_session', str(SCRIPT))
    spec = importlib.util.spec_from_loader('pvpn_session', loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def fake_proton(**broken):
    """Árvore mínima com a mesma forma do proton-vpn-gtk-app 4.18.x."""
    mods = {}

    def module(name, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        mods[name] = m
        return m

    for name in ('proton', 'proton.vpn', 'proton.vpn.app', BASE, f'{BASE}.services', f'{BASE}.services.reconnector',
                 f'{BASE}.widgets', f'{BASE}.widgets.main'):
        module(name)

    nm = module(f'{BASE}.services.reconnector.network_monitor')
    exec('def check_for_network_connectivity():\n    return True\n'
         'class NetworkMonitor:\n    def _poll_network_state(self):\n'
         + ('        return True\n' if broken.get('network') else '        return check_for_network_connectivity()\n'),
         nm.__dict__)

    class VPNReconnector:
        def _calculate_retry_delay_in_milliseconds(self):
            return 600_000

        def schedule_reconnection(self):
            return self._calculate_retry_delay_in_milliseconds()
    if broken.get('retry'):
        del VPNReconnector._calculate_retry_delay_in_milliseconds
    module(f'{BASE}.services.reconnector.reconnector', VPNReconnector=VPNReconnector)

    class App:
        def __init__(self):
            self._start_minimized_from_cli = True
    if not broken.get('minimize'):
        App._start_app_minimized = property(lambda self: self._start_minimized_from_cli)
    module(f'{BASE}.app', App=App)

    class SNI:
        def __init__(self, bus):
            self.bus = bus
            self.registered = 0
            self._register_to_watcher()

        def _register_to_watcher(self):
            self.registered += 1
    module(f'{BASE}.widgets.main.tray_icon', _StatusNotifierItem=SNI, SNW_BUS_NAME='org.kde.StatusNotifierWatcher')

    class Window:
        def __init__(self):
            self.titlebar = None

        def get_realized(self):
            return False

        def get_decorated(self):
            return True

        def get_titlebar(self):
            return self.titlebar

        def set_titlebar(self, bar):
            self.titlebar = bar

        def present(self):
            return 'presented'

        def set_visible(self, visible):
            return visible
    gtk = types.SimpleNamespace(Window=Window, HeaderBar=lambda: 'headerbar')
    module('gi', require_version=lambda *_a: None)
    module('gi.repository', Gtk=gtk)
    return mods


class ProtonSessionTests(unittest.TestCase):
    def test_late_dock_gets_a_clock_window_after_its_first_uplink(self):
        now = [0.0]
        with mock.patch.object(self.s, 'physical_uplink', side_effect=lambda: now[0] >= 38), \
                mock.patch.object(self.s, 'clock_synchronized', side_effect=lambda: now[0] >= 134), \
                mock.patch.object(self.s.time, 'monotonic', side_effect=lambda: now[0]), \
                mock.patch.object(self.s.time, 'sleep', side_effect=lambda n: now.__setitem__(0, now[0] + n)):
            result = self.s.wait_for_startup()
        self.assertFalse(result['deadline_expired'])
        self.assertEqual(now[0], 134)

    def test_flapping_uplink_cannot_extend_the_clock_wait_repeatedly(self):
        now = [0.0]
        with mock.patch.object(self.s, 'physical_uplink', side_effect=lambda: now[0] % 4 == 2), \
                mock.patch.object(self.s, 'clock_synchronized', return_value=False), \
                mock.patch.object(self.s.time, 'monotonic', side_effect=lambda: now[0]), \
                mock.patch.object(self.s.time, 'sleep', side_effect=lambda n: now.__setitem__(0, now[0] + n)):
            result = self.s.wait_for_startup(timeout=10)
        self.assertTrue(result['deadline_expired'])
        self.assertEqual(now[0], 12)

    def test_missing_uplink_keeps_the_original_bounded_bootstrap_deadline(self):
        now = [0.0]
        with mock.patch.object(self.s, 'physical_uplink', return_value=False), \
                mock.patch.object(self.s, 'clock_synchronized', return_value=False), \
                mock.patch.object(self.s.time, 'monotonic', side_effect=lambda: now[0]), \
                mock.patch.object(self.s.time, 'sleep', side_effect=lambda n: now.__setitem__(0, now[0] + n)):
            result = self.s.wait_for_startup(timeout=5)
        self.assertTrue(result['deadline_expired'])
        self.assertEqual(now[0], 5)

    def test_autostart_waits_for_clock_after_uplink_without_changing_wall_time(self):
        now = [0.0]
        with mock.patch.object(self.s, 'physical_uplink', return_value=True), \
                mock.patch.object(self.s, 'clock_synchronized', side_effect=[False, False, True]), \
                mock.patch.object(self.s.time, 'monotonic', side_effect=lambda: now[0]), \
                mock.patch.object(self.s.time, 'sleep', side_effect=lambda n: now.__setitem__(0, now[0] + n)):
            result = self.s.wait_for_startup(timeout=10)
        self.assertTrue(result['ntp_synchronized'])
        self.assertFalse(result['deadline_expired'])
        self.assertEqual(now[0], 4)

    def test_unavailable_clock_is_unknown_and_wait_has_a_monotonic_deadline(self):
        now = [0.0]
        with mock.patch.object(self.s, 'physical_uplink', return_value=True), \
                mock.patch.object(self.s, 'clock_synchronized', return_value=None), \
                mock.patch.object(self.s.time, 'monotonic', side_effect=lambda: now[0]), \
                mock.patch.object(self.s.time, 'sleep', side_effect=lambda n: now.__setitem__(0, now[0] + n)):
            result = self.s.wait_for_startup(timeout=5)
        self.assertIsNone(result['ntp_synchronized'])
        self.assertTrue(result['deadline_expired'])
        self.assertEqual(now[0], 5)

    def test_clock_failure_does_not_prevent_vpn_bootstrap_and_check_never_waits(self):
        native = types.ModuleType(f'{BASE}.__main__')
        native.main = mock.Mock(return_value=0)
        startup = {'physical_uplink': True, 'ntp_synchronized': False, 'deadline_expired': True}
        status = {'patches': [], 'tested': True, 'versions': {}}
        with mock.patch.dict(sys.modules, {f'{BASE}.__main__': native}), \
                mock.patch.object(sys, 'argv', ['x', '--start-minimized']), \
                mock.patch.object(self.s, 'wait_for_startup', return_value=startup), \
                mock.patch.object(self.s, 'apply_patches', return_value=status), \
                mock.patch.object(self.s, 'save_status') as save:
            self.assertEqual(self.s.main(), 0)
        native.main.assert_called_once()
        self.assertEqual(save.call_args.args[0]['startup'], startup)
        with mock.patch.object(sys, 'argv', ['x', '--check']), \
                mock.patch.object(self.s, 'apply_patches', return_value=status), \
                mock.patch.object(self.s, 'wait_for_startup', side_effect=AssertionError('unexpected wait')), \
                mock.patch('builtins.print'):
            self.assertEqual(self.s.main(), 0)

    def run_patches(self, **broken):
        mods = fake_proton(**broken)
        with mock.patch.dict(sys.modules, mods), mock.patch.object(self.s, 'versions', lambda: {'proton-vpn-gtk-app': '4.18.6'}):
            return self.s.apply_patches(), mods

    def setUp(self):
        self.s = load()
        self.s._log = lambda _msg: None

    def test_all_patches_apply_on_known_layout(self):
        status, mods = self.run_patches()
        self.assertEqual([p['status'] for p in status['patches']], ['aplicado'] * 5)
        nm = mods[f'{BASE}.services.reconnector.network_monitor']
        self.assertIs(nm.check_for_network_connectivity, self.s.physical_uplink)
        rec = mods[f'{BASE}.services.reconnector.reconnector'].VPNReconnector()
        self.assertEqual(rec.schedule_reconnection(), 60_000)
        app = mods[f'{BASE}.app'].App()
        self.assertEqual((app._start_app_minimized, app._start_app_minimized), (True, False))
        win = mods['gi.repository'].Gtk.Window()
        win.present()
        self.assertEqual(win.titlebar, 'headerbar')
        self.assertTrue(status['tested'])
        self.assertEqual(self.s.degraded(status), [])

    def test_tray_reregisters_when_watcher_changes_owner(self):
        _, mods = self.run_patches()
        callbacks = []
        bus = types.SimpleNamespace(get_name_owner=lambda _n: ':1.10',
                                    watch_name_owner=lambda _n, cb: callbacks.append(cb))
        item = mods[f'{BASE}.widgets.main.tray_icon']._StatusNotifierItem(bus)
        self.assertEqual(item.registered, 1)
        callbacks[0](':1.10')
        callbacks[0]('')
        callbacks[0](':1.99')
        self.assertEqual(item.registered, 2)

    def test_upstream_refactor_is_reported_with_impact(self):
        status, mods = self.run_patches(network=True, minimize=True)
        by = {p['name']: p for p in status['patches']}
        self.assertEqual(by['rede-fisica']['status'], 'alvo-ausente')
        self.assertIn('já não usa check_for_network_connectivity', by['rede-fisica']['detail'])
        self.assertEqual(by['rede-fisica']['impact'], 'reconexão')
        self.assertEqual(by['minimizar-so-no-arranque']['status'], 'alvo-ausente')
        self.assertEqual(by['espera-max-60s']['status'], 'aplicado')
        nm = mods[f'{BASE}.services.reconnector.network_monitor']
        self.assertIsNot(nm.check_for_network_connectivity, self.s.physical_uplink, 'não aplica patch sem efeito')

    def test_missing_retry_method_is_reconnection_degradation(self):
        status, _ = self.run_patches(retry=True)
        bad = self.s.degraded(status)
        self.assertEqual([(p['name'], p['impact']) for p in bad], [('espera-max-60s', 'reconexão')])

    def test_check_exit_codes_and_notification(self):
        for broken, rc in (({}, 0), ({'minimize': True}, 2), ({'network': True}, 1)):
            mods = fake_proton(**broken)
            with mock.patch.dict(sys.modules, mods), mock.patch.object(sys, 'argv', ['x', '--check']), \
                    mock.patch.object(self.s, 'versions', lambda: {}), mock.patch('builtins.print'):
                self.assertEqual(self.s.main(), rc, broken)
        status, _ = self.run_patches(network=True)
        with mock.patch.object(self.s.subprocess, 'Popen') as popen:
            self.s.report(status)
        self.assertIn('reconexão degradada', ' '.join(popen.call_args[0][0]))
        status, _ = self.run_patches(minimize=True)
        with mock.patch.object(self.s.subprocess, 'Popen') as popen:
            self.s.report(status)
        popen.assert_not_called()

    def test_untested_version_and_status_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(sys.modules, fake_proton()), \
                mock.patch.object(self.s, 'versions', lambda: {'proton-vpn-gtk-app': '4.19.0'}), \
                mock.patch.object(self.s, 'STATUS', Path(tmp) / 'x/status.json'):
            status = self.s.apply_patches()
            self.s.save_status(status)
            saved = json.loads((Path(tmp) / 'x/status.json').read_text())
        self.assertFalse(saved['tested'])
        self.assertEqual(saved['versions'], {'proton-vpn-gtk-app': '4.19.0'})

    def test_physical_uplink_ignores_killswitch_dummy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'proc').mkdir()
            route = 'Iface\tDestination\tGateway\tFlags\n{dev}\t00000000\t0101A8C0\t0003\n'
            for dev, physical in (('wlp1s0', True), ('pvpnksintrf0', False), ('ipv6leakintrf0', False)):
                (root / 'sys' / dev).mkdir(parents=True)
                (root / 'sys' / dev / 'operstate').write_text('up\n')
                if physical:
                    (root / 'sys' / dev / 'device').mkdir()
            (root / 'proc/ipv6_route').write_text('')
            with mock.patch.object(self.s, 'PROC_NET', root / 'proc'), mock.patch.object(self.s, 'SYS_NET', root / 'sys'):
                (root / 'proc/route').write_text(route.format(dev='pvpnksintrf0'))
                self.assertFalse(self.s.physical_uplink())
                (root / 'proc/route').write_text(route.format(dev='wlp1s0'))
                self.assertTrue(self.s.physical_uplink())
                (root / 'sys/wlp1s0/operstate').write_text('down\n')
                self.assertFalse(self.s.physical_uplink())


if __name__ == '__main__':
    unittest.main()
