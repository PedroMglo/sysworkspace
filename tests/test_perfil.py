"""Testes da CLI perfil com powerprofilesctl, dms e hyprctl simulados (não muda a energia real)."""
from repo_sources import source as repo_source
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = repo_source('.local/bin/perfil')
PERFIS_LUA = repo_source('.config/hypr/conf/perfis.lua')


def load():
    loader = SourceFileLoader("perfil", str(SCRIPT))
    module = module_from_spec(spec_from_loader("perfil", loader))
    loader.exec_module(module)
    return module


class FakeSys:
    def __init__(self, energia="balanced", dms_ok=True):
        self.calls = []
        self.energia = energia
        self.dms_ok = dms_ok

    def run(self, cmd, **kw):
        cmd = list(cmd)
        self.calls.append(list(cmd))
        if cmd[:2] == ["powerprofilesctl", "set"]:
            self.energia = cmd[2]
        if cmd[:2] == ["powerprofilesctl", "get"]:
            return SimpleNamespace(returncode=0, stdout=self.energia + "\n", stderr="")
        if cmd[0] == "dms" and not self.dms_ok:
            return SimpleNamespace(returncode=1, stdout="", stderr="No running instances")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def named(self, prog):
        return [c for c in self.calls if c[0] == prog]


class PerfilTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {"XDG_STATE_HOME": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.fake = FakeSys()
        p = patch.object(self.mod.subprocess, "run", side_effect=self.fake.run)
        p.start()
        self.addCleanup(p.stop)
        self.state = Path(self.tmp.name) / "hypr/perfil"

    def call(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = self.mod.main(list(args))
        return rc, out.getvalue()

    def test_default_state_without_file(self):
        rc, out = self.call("--json")
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["perfil"], "equilibrado")
        self.assertEqual({p["id"] for p in data["perfis"]},
                         {"equilibrado", "autonomia", "desempenho", "apresentacao"})

    def test_autonomia_sets_power_saver_and_reloads(self):
        self.call("autonomia")
        self.assertIn(["powerprofilesctl", "set", "power-saver"], self.fake.calls)
        self.assertIn(["hyprctl", "reload"], self.fake.calls)
        self.assertEqual(self.state.read_text(), "perfil\tautonomia\nanterior\tequilibrado\n")

    def test_same_look_does_not_reload(self):
        self.call("desempenho")
        self.assertIn(["powerprofilesctl", "set", "performance"], self.fake.calls)
        self.assertNotIn(["hyprctl", "reload"], self.fake.calls)

    def test_apresentacao_enables_and_leaving_disables_dnd(self):
        self.call("apresentacao")
        dms = self.fake.named("dms")
        self.assertIn(["dms", "ipc", "call", "notifications", "enableDoNotDisturbIndefinitely"], dms)
        self.assertIn(["dms", "ipc", "call", "inhibit", "enable"], dms)
        self.fake.calls.clear()
        self.call("voltar")
        dms = self.fake.named("dms")
        self.assertIn(["dms", "ipc", "call", "notifications", "disableDoNotDisturb"], dms)
        self.assertIn(["dms", "ipc", "call", "inhibit", "disable"], dms)
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))

    def test_alternar(self):
        self.call("alternar")
        self.assertTrue(self.state.read_text().startswith("perfil\tautonomia\n"))
        self.call("alternar")
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))
        self.call("desempenho")
        self.call("alternar")
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))

    def test_arrancar_reapplies_energy(self):
        self.call("autonomia")
        self.fake.calls.clear()
        self.fake.energia = "balanced"
        self.call("arrancar")
        self.assertEqual(self.fake.calls, [["powerprofilesctl", "set", "power-saver"]])

    def test_arrancar_ends_apresentacao(self):
        self.call("autonomia")
        self.call("apresentacao")
        self.fake.calls.clear()
        self.call("arrancar")
        self.assertTrue(self.state.read_text().startswith("perfil\tautonomia\n"))
        self.assertIn(["powerprofilesctl", "set", "power-saver"], self.fake.calls)
        self.assertIn(["hyprctl", "reload"], self.fake.calls)
        self.assertIn(["dms", "ipc", "call", "notifications", "disableDoNotDisturb"], self.fake.calls)

    def test_arrancar_gives_up_when_dms_absent(self):
        self.call("apresentacao")
        self.fake.dms_ok = False
        self.fake.calls.clear()
        with patch.object(self.mod.time, "sleep"), \
                patch.object(self.mod.time, "monotonic", side_effect=[0, 10, 20, 40, 40, 40]):
            rc, _ = self.call("arrancar")
        self.assertEqual(rc, 1)
        self.assertEqual(len(self.fake.named("dms")), 4)
        self.assertEqual(self.fake.named('dms')[-1], ['dms', 'ipc', 'call', 'inhibit', 'disable'])
        self.assertTrue(self.state.read_text().startswith("perfil\tapresentacao\n"))
        self.fake.dms_ok = True
        self.assertEqual(self.call('arrancar')[0], 0)
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))

    def test_unknown_profile_in_file_falls_back(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("perfil\tturbo\nanterior\tautonomia\n")
        rc, out = self.call("--json")
        data = json.loads(out)
        self.assertEqual((data["perfil"], data["anterior"]), ("equilibrado", "autonomia"))

    def test_external_saving_mode_updates_appearance_without_resetting_energy(self):
        self.fake.energia = 'power-saver'
        self.assertEqual(self.call('sincronizar')[0], 0)
        self.assertEqual(self.mod.ler()[0], 'autonomia')
        self.assertEqual(self.fake.named('powerprofilesctl'), [['powerprofilesctl', 'get']])
        self.assertEqual(self.fake.named('hyprctl'), [['hyprctl', 'reload']])
        self.fake.calls.clear()
        self.assertEqual(self.call('sincronizar')[0], 0)
        self.assertEqual(self.fake.named('hyprctl'), [])

    def test_external_profiles_are_adopted_in_both_directions_without_power_writes(self):
        for energy, expected in [('power-saver', 'autonomia'),
                                 ('performance', 'desempenho'), ('balanced', 'equilibrado')]:
            self.fake.energia = energy
            self.assertEqual(self.call('sincronizar')[0], 0)
            self.assertEqual(self.mod.ler()[0], expected)
        self.assertFalse(any(c[:2] == ['powerprofilesctl', 'set'] for c in self.fake.calls))

    def test_balanced_signal_preserves_presentation(self):
        self.call('apresentacao')
        self.fake.calls.clear()
        self.assertEqual(self.call('sincronizar')[0], 0)
        self.assertEqual(self.mod.ler()[0], 'apresentacao')
        self.assertFalse(self.fake.named('dms'))

    def test_unknown_external_profile_does_not_change_local_state(self):
        self.call('autonomia')
        self.fake.energia = 'unknown'
        self.assertEqual(self.call('sincronizar')[0], 1)
        self.assertEqual(self.mod.ler()[0], 'autonomia')

    def test_read_only_status_does_not_create_state_or_acquire_an_action_lock(self):
        with patch.object(self.mod.fcntl, 'flock', side_effect=AssertionError('Read-only status cannot lock')):
            self.assertEqual(self.call('--json')[0], 0)
        self.assertFalse(self.state.exists())
        self.assertFalse(self.state.with_suffix('.lock').exists())

    def test_action_lock_is_held_until_dispatch_returns_and_closed_after_failure(self):
        lock = self.state.with_suffix('.lock')
        observed = []
        def dispatch(args):
            self.assertEqual(args, ['sincronizar'])
            self.assertTrue(lock.is_file())
            self.assertFalse(observed[0].closed)
            raise ValueError('Synthetic action failure')
        def acquired(stream, mode):
            observed.append(stream)
            self.assertEqual(mode, self.mod.fcntl.LOCK_EX)
        with patch.object(self.mod.fcntl, 'flock', side_effect=acquired), patch.object(
                self.mod, 'dispatch', side_effect=dispatch), self.assertRaisesRegex(ValueError, 'Synthetic action failure'):
            self.mod.main(['sincronizar'])
        self.assertEqual(len(observed), 1)
        self.assertTrue(observed[0].closed)

    def test_text_status_warns_about_external_change(self):
        self.call("autonomia")
        self.fake.energia = "performance"
        rc, out = self.call()
        self.assertIn("Autonomia", out)
        self.assertIn("o perfil pede power-saver", out)

    def test_bad_argument(self):
        rc, _ = self.call("turbo")
        self.assertEqual(rc, 2)

    def test_energy_failure_is_reported_and_balanced_fallback_remains_supported(self):
        original = self.fake.run
        def unavailable(cmd, **kwargs):
            cmd = list(cmd)
            if cmd[:2] == ['powerprofilesctl', 'set'] and cmd[2] == 'performance':
                self.fake.calls.append(list(cmd))
                return SimpleNamespace(returncode=1, stdout='', stderr='unsupported')
            return original(cmd, **kwargs)
        with patch.object(self.mod.subprocess, 'run', side_effect=unavailable):
            rc, _ = self.call('desempenho')
        self.assertEqual(rc, 0)
        self.assertEqual(self.fake.energia, 'balanced')
        self.assertEqual(self.fake.calls[:2], [['powerprofilesctl', 'set', 'performance'],
                                             ['powerprofilesctl', 'set', 'balanced']])
        with patch.object(self.mod.subprocess, 'run', side_effect=OSError('missing client')):
            rc, _ = self.call('arrancar')
        self.assertEqual(rc, 1)

    def test_failed_energy_does_not_skip_presentation_cleanup(self):
        self.call('apresentacao')
        original = self.fake.run
        def unavailable(cmd, **kwargs):
            cmd = list(cmd)
            if cmd[0] == 'powerprofilesctl':
                self.fake.calls.append(list(cmd))
                return SimpleNamespace(returncode=1, stdout='', stderr='unavailable')
            return original(cmd, **kwargs)
        self.fake.calls.clear()
        with patch.object(self.mod.subprocess, 'run', side_effect=unavailable):
            rc, _ = self.call('arrancar')
        self.assertEqual(rc, 1)
        self.assertIn(['dms', 'ipc', 'call', 'notifications', 'disableDoNotDisturb'], self.fake.calls)
        self.assertIn(['dms', 'ipc', 'call', 'inhibit', 'disable'], self.fake.calls)

    def test_inhibit_cleanup_is_independent_of_notification_failure(self):
        self.call('apresentacao')
        original = self.fake.run
        def unavailable(cmd, **kwargs):
            cmd = list(cmd)
            if cmd[:4] == ['dms', 'ipc', 'call', 'notifications']:
                self.fake.calls.append(list(cmd))
                return SimpleNamespace(returncode=1, stdout='', stderr='notification endpoint failed')
            return original(cmd, **kwargs)
        with patch.object(self.mod.subprocess, 'run', side_effect=unavailable), \
                patch.object(self.mod.time, 'monotonic', side_effect=[0, 31, 31]):
            rc, _ = self.call('arrancar')
        self.assertEqual(rc, 1)
        self.assertIn(['dms', 'ipc', 'call', 'inhibit', 'disable'], self.fake.calls)

    def test_interactive_failures_are_not_reported_as_success(self):
        self.fake.dms_ok = False
        self.assertEqual(self.call('apresentacao')[0], 1)
        self.assertFalse(self.state.exists())
        self.fake.dms_ok = True
        self.assertEqual(self.call('apresentacao')[0], 0)
        self.fake.dms_ok = False
        self.fake.calls.clear()
        self.assertEqual(self.call('voltar')[0], 1)
        self.assertTrue(self.state.read_text().startswith('perfil\tapresentacao\n'))
        self.assertEqual(self.fake.named('hyprctl'), [])
        self.assertEqual(self.fake.named('notify-send'), [])

    def test_cli_startup_failure_uses_only_isolated_clients_and_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binaries = root / 'bin'
            binaries.mkdir()
            log = root / 'calls.jsonl'
            client = '''#!/usr/bin/python3 -I
import json,os,sys
from pathlib import Path
with open(os.environ['PERFIL_TEST_LOG'],'a') as f:
    f.write(json.dumps([Path(sys.argv[0]).name,*sys.argv[1:]])+'\\n')
raise SystemExit(1 if Path(sys.argv[0]).name=='powerprofilesctl' else 0)
'''
            for name in ('powerprofilesctl', 'dms', 'hyprctl', 'notify-send'):
                path = binaries / name
                path.write_text(client)
                path.chmod(0o700)
            state = root / 'state/hypr/perfil'
            state.parent.mkdir(parents=True)
            state.write_text('perfil\tapresentacao\nanterior\tautonomia\n')
            env = dict(os.environ, HOME=str(root), XDG_STATE_HOME=str(root / 'state'),
                       PATH=str(binaries), PERFIL_TEST_LOG=str(log), PYTHONPATH='')
            # The per-test module mock must not intercept this actual isolated child.
            execute = subprocess.Popen
            with execute(['/usr/bin/python3', '-I', str(SCRIPT), 'arrancar'], env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
                _, errors = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 1)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertIn(['dms', 'ipc', 'call', 'inhibit', 'disable'], calls)
            self.assertIn(['dms', 'ipc', 'call', 'notifications', 'disableDoNotDisturb'], calls)
            self.assertEqual(state.read_text(), 'perfil\tautonomia\nanterior\tapresentacao\n')
            self.assertIn('não foi possível', errors)

    def test_unit_uses_session_manager_ordering_and_declares_bounded_failure_budget(self):
        unit = repo_source('.config/systemd/user/perfil-sessao.service').read_text()
        after = next(line for line in unit.splitlines() if line.startswith('After='))
        self.assertNotIn('power-profiles-daemon.service', after)
        self.assertIn('dms.service', after)
        self.assertIn('TimeoutStartSec=90', unit)

    def test_dms_owns_power_source_transitions_and_low_battery_saving(self):
        manifest = json.loads((ROOT / 'manifests/files.json').read_text())
        entry = next(e for e in manifest['files'] if e['target'] == '.config/dms/settings.json')
        source = json.loads((ROOT / entry['source']).read_text())
        expected = {'acProfileName': '2', 'batteryProfileName': '1',
                    'batteryAutoPowerSaver': True, 'batteryLowThreshold': 20}
        for key, value in expected.items():
            self.assertIn(key, entry['json_keys'])
            self.assertEqual(source[key], value)

    def test_catalog_separates_user_ordering_system_client_and_deployment_scope(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from workstation_core import catalog
        data = catalog.build()
        component = catalog.resolve(data, 'perfil')
        self.assertEqual(component['id'], 'component:profiles')
        self.assertFalse(any(r['id'] == 'service:user:power-profiles-daemon.service' for r in data['resources']))
        backend = catalog.resolve(data, 'service:system:power-profiles-daemon.service')
        self.assertFalse(backend['declarative'])
        self.assertNotIn('desired', backend)
        helper = 'home:.local/bin/perfil'
        requests = [edge for edge in data['relations'] if edge['source'] == helper and edge['relation'] == 'requests-profile']
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]['target'], backend['id'])
        self.assertFalse(requests[0]['effective'])
        self.assertIn(helper, catalog.members(data, component['id']))
        self.assertNotIn(helper, catalog.members(data, 'service:user:perfil-sessao.service'))

    def test_lua_reads_same_state_format(self):
        lua = PERFIS_LUA.read_text()
        self.assertIn('"/hypr/perfil"', lua)
        self.assertIn('match("perfil\\t(%a+)")', lua)
        self.assertIn('atual == "autonomia"', lua)


if __name__ == "__main__":
    unittest.main()
