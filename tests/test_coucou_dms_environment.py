"""Synthetic endpoint metadata only: no live DMS, app launch or host changes."""
from repo_sources import source as repo_source
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = repo_source(".local/libexec/coucou-dms-environment")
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
    def test_exact_native_endpoint_only(self):
        for socket in [SOCKET, "/run/user/1000/dms-42.sock"]:
            self.assertEqual(module.parse_socket(payload(socket), 1000, owned_socket), socket)
        invalid = [b"[]", b"null", b"x" * 4097,
                   b'{"schemaVersion":true,"dmsSocket":"' + SOCKET.encode() + b'"}',
                   b'{"schemaVersion":1,"schemaVersion":1,"dmsSocket":"' + SOCKET.encode() + b'"}',
                   b'{"schemaVersion":1,"dmsSocket":["' + SOCKET.encode() + b'"]}',
                   b'{"schemaVersion":1,"dmsSocket":"' + SOCKET.encode() + b'","token":"never"}']
        invalid += [payload(x) for x in ["", "../../other.sock", "/tmp/danklinux-42.sock",
                                        "/run/user/1001/danklinux-42.sock", "/run/user/1001/dms-42.sock",
                                        "/run/user/1000/dms-other.sock", SOCKET + "\n",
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

    def test_launcher_preserves_an_existing_endpoint_and_uses_the_declared_helper(self):
        launcher = repo_source(".local/bin/coucou").read_text()
        self.assertIn('if [ -z "${DMS_SOCKET:-}" ]; then', launcher)
        self.assertIn('export DMS_SOCKET="$coucou_dms_socket"', launcher)
        self.assertIn('"$HOME/.local/libexec/coucou-dms-environment"', launcher)
        self.assertIn('"$@"', launcher)
