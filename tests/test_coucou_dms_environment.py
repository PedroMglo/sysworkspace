"""Synthetic endpoint metadata only: no live DMS, app launch or host changes."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "home/.local/libexec/coucou-dms-environment"
loader = importlib.machinery.SourceFileLoader("coucou_dms_environment", str(SOURCE))
spec = importlib.util.spec_from_loader(loader.name, loader)
module = importlib.util.module_from_spec(spec)
loader.exec_module(module)
SOCKET = "/run/user/1000/danklinux-42.sock"


def payload(socket=SOCKET):
    return json.dumps({"schemaVersion": 1, "dmsSocket": socket}).encode()


def owned_socket(_path):
    return SimpleNamespace(st_mode=stat.S_IFSOCK | 0o600, st_uid=1000)


class EnvironmentTests(unittest.TestCase):
    def test_current_native_socket_name_keeps_owner_and_type_checks(self):
        current = "/run/user/1000/dms-2096996.sock"
        self.assertEqual(module.parse_socket(payload(current), 1000, owned_socket), current)
        for path in ["/tmp/dms-42.sock", "/run/user/1001/dms-42.sock", "/run/user/1000/dms-.sock",
                     "/run/user/1000/dms-１２.sock", current + "\n", current + ".extra"]:
            self.assertIsNone(module.parse_socket(payload(path), 1000, owned_socket))
        self.assertIsNone(module.parse_socket(payload(current), 1000,
                          lambda _: SimpleNamespace(st_mode=stat.S_IFLNK, st_uid=1000)))
        self.assertIsNone(module.parse_socket(payload(current), 1000,
                          lambda _: SimpleNamespace(st_mode=stat.S_IFSOCK, st_uid=1001)))

    def test_exact_native_endpoint_only(self):
        self.assertEqual(module.parse_socket(payload(), 1000, owned_socket), SOCKET)
        invalid = [b"[]", b"null", b"x" * 4097,
                   b'{"schemaVersion":true,"dmsSocket":"' + SOCKET.encode() + b'"}',
                   b'{"schemaVersion":1,"schemaVersion":1,"dmsSocket":"' + SOCKET.encode() + b'"}',
                   b'{"schemaVersion":1,"dmsSocket":["' + SOCKET.encode() + b'"]}',
                   b'{"schemaVersion":1,"dmsSocket":"' + SOCKET.encode() + b'","token":"never"}']
        invalid += [payload(x) for x in ["", "../../other.sock", "/tmp/danklinux-42.sock",
                                        "/run/user/1001/danklinux-42.sock", SOCKET + "\n",
                                        "/run/user/1000/danklinux-１２.sock"]]
        for value in invalid:
            with self.subTest(value=value):
                self.assertIsNone(module.parse_socket(value, 1000, owned_socket))

    def test_regular_files_symlinks_wrong_owner_and_missing_are_rejected(self):
        for mode, uid in [(stat.S_IFREG, 1000), (stat.S_IFLNK, 1000), (stat.S_IFSOCK, 1001)]:
            self.assertIsNone(module.parse_socket(payload(), 1000,
                              lambda _: SimpleNamespace(st_mode=mode, st_uid=uid)))
        def missing(_):
            raise FileNotFoundError
        self.assertIsNone(module.parse_socket(payload(), 1000, missing))

    def test_startup_retry_uses_only_fixed_readonly_target(self):
        calls, clock = [], [0.0]
        def run(command, **options):
            calls.append((command, options))
            return SimpleNamespace(returncode=0, stdout=b"not ready" if len(calls) == 1 else payload())
        def sleep(seconds):
            clock[0] += seconds
        value = module.discover_socket(1000, run=run, stat_fn=owned_socket,
                                      monotonic=lambda: clock[0], sleep=sleep)
        self.assertEqual(value, SOCKET)
        self.assertEqual(len(calls), 2)
        for command, options in calls:
            self.assertEqual(command, module.COMMAND)
            self.assertLessEqual(options["timeout"], 1)
            self.assertEqual(options["stderr"], subprocess.DEVNULL)

    def test_absent_provider_exhausts_budget_without_action(self):
        clock, calls = [0.0], []
        def run(command, **_options):
            calls.append(command)
            raise subprocess.TimeoutExpired(command, 1)
        def sleep(_seconds):
            clock[0] += 1
        self.assertIsNone(module.discover_socket(1000, run=run,
                          monotonic=lambda: clock[0], sleep=sleep))
        self.assertEqual(len(calls), 3)

    def test_qml_exports_only_endpoint_and_autostart_uses_same_launcher(self):
        from test_coucou_system_center import function
        body = function("backendEnvironment")
        script = ("const calls=[];const Quickshell={env:k=>{calls.push(k);return '" + SOCKET
                  + "';}};const result=(" + body + ")();console.log(JSON.stringify({result,calls}));")
        value = json.loads(subprocess.check_output(["node", "-e", script], text=True))
        self.assertEqual(value, {"result": {"schemaVersion": 1, "dmsSocket": SOCKET},
                                 "calls": ["DMS_SOCKET"]})
        launcher = (ROOT / "home/.local/bin/coucou").read_text()
        self.assertIn('if [ -z "${DMS_SOCKET:-}" ]; then', launcher)
        self.assertIn('export DMS_SOCKET="$coucou_dms_socket"', launcher)
        desktop = (ROOT / "home/.config/autostart/Coucou.desktop").read_text()
        self.assertIn("Exec=@HOME@/.local/bin/coucou --autostart", desktop)
