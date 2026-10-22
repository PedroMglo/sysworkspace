"""Manual bundle recovery fixtures never become a native runtime installer."""
import contextlib
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
ws = importlib.import_module('workstation')


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'automation/testing' / (name + '.py'))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


bundle = module('ollama_bundle')
rebuild = module('fedora_rebuild')


class OllamaBundleTests(unittest.TestCase):
    def header(self):
        return (b'-rwxr-xr-x 0/0 3 2026-01-01 00:00:00 bin/ollama\n'
                b'drwxr-xr-x 0/0 0 2026-01-01 00:00:00 lib/ollama/\n'
                b'-rw-r--r-- 0/0 3 2026-01-01 00:00:00 lib/ollama/libfixture.so.1\n'
                b'lrwxrwxrwx 0/0 0 2026-01-01 00:00:00 lib/ollama/libfixture.so -> libfixture.so.1\n')

    def test_host_entrypoint_refuses_before_any_input_or_process(self):
        for root, uid, home in [(Path('/native-worktree'), 1000, Path('/tmp/account')),
                                (Path('/workspace'), 0, Path('/tmp/account')),
                                (Path('/workspace'), 1000, Path('/native-home'))]:
            with self.subTest(root=root, uid=uid, home=home), patch.object(bundle, 'ROOT', root), \
                    patch.object(bundle.os, 'getuid', return_value=uid), patch.object(bundle.Path, 'home', return_value=home), \
                    patch.object(bundle, 'exercise', side_effect=AssertionError('No host exercise')), \
                    patch.object(bundle.subprocess, 'run', side_effect=AssertionError('No process')), self.assertRaises(ValueError):
                bundle.main()

    def test_public_footprint_refuses_escaping_duplicates_unknown_types_and_privileges(self):
        valid = self.header()
        cases = [valid + valid.splitlines(keepends=True)[0], valid.replace(b'bin/ollama', b'../bin/ollama'),
                 valid.replace(b'bin/ollama', b'/bin/ollama'), valid.replace(b'bin/ollama', b'./bin/ollama'),
                 valid.replace(b'lib/ollama/', b'lib//ollama/'), valid.replace(b'-rwx', b'-rws'),
                 valid.replace(b'0/0', b'1000/0'), valid.replace(b'-rw-r--r--', b'hrw-r--r--'),
                 valid.replace(b' -> libfixture.so.1', b' -> ../../outside'),
                 valid.replace(b' -> libfixture.so.1', b' -> libfixture.so'),
                 valid.replace(b' 3 ', b' 6000000000 '), b'']
        for raw in cases:
            with self.subTest(raw=raw[:70]), self.assertRaises(ValueError):
                bundle.members(raw)
        self.assertEqual(len(bundle.members(valid)), 4)

    def test_metadata_rejects_symlink_as_parent_and_nonlibrary_payload(self):
        for extra in [b'-rw-r--r-- 0/0 1 2026-01-01 00:00:00 etc/secret\n',
                      b'-rw-r--r-- 0/0 1 2026-01-01 00:00:00 lib/ollama/libfixture.so/child\n']:
            with self.assertRaises(ValueError):
                bundle.members(self.header() + extra)

    def test_sibling_library_link_chains_end_at_regular_file_and_cycles_are_refused(self):
        header = self.header().replace(b' -> libfixture.so.1', b' -> libfixture.so.0')
        extra = b'lrwxrwxrwx 0/0 0 2026-01-01 00:00:00 lib/ollama/libfixture.so.0 -> libfixture.so.1\n'
        self.assertEqual(len(bundle.members(header + extra)), 5)
        for changed in (extra.replace(b' -> libfixture.so.1', b' -> libfixture.so'),
                        extra.replace(b' -> libfixture.so.1', b' -> missing.so')):
            with self.assertRaises(ValueError):
                bundle.members(header + changed)

    def fixture(self, root):
        if not all(shutil.which(name) for name in ('tar', 'zstd', 'cp', 'mv')):
            self.skipTest('Native archive fixture tools unavailable')
        archive = root / 'fixture.tar'
        with tarfile.open(archive, 'w') as output:
            for name in ('bin/ollama', 'lib/ollama/libfixture.so.1'):
                info = tarfile.TarInfo(name)
                info.mode = 0o755
                info.size = 3
                output.addfile(info, io.BytesIO(b'app'))
            link = tarfile.TarInfo('lib/ollama/libfixture.so')
            link.type = tarfile.SYMTYPE
            link.linkname = 'libfixture.so.1'
            link.mode = 0o777
            output.addfile(link)
        compressed = root / 'fixture.tar.zst'
        with compressed.open('wb') as output:
            subprocess.run(['/usr/bin/zstd', '--quiet', '--stdout', str(archive)], stdout=output, check=True)
        return compressed, dict(artifact_size=compressed.stat().st_size,
            artifact_sha256=hashlib.sha256(compressed.read_bytes()).hexdigest(),
            member_sha256=hashlib.sha256(b'app').hexdigest(), version='0.24.0')

    def test_real_tar_cp_mv_recover_full_fixture_without_executing_fixture_binary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact, spec = self.fixture(root)
            work = root / 'work'
            work.mkdir()
            native_run = bundle.subprocess.run
            def dispatch(argv, **kwargs):
                if argv[-1] == '--version':
                    return subprocess.CompletedProcess(argv, 0, b'Warning: could not connect to a running Ollama instance\nWarning: client version is 0.24.0\n', b'')
                return native_run(argv, **kwargs)
            with patch.object(bundle.subprocess, 'run', side_effect=dispatch):
                result = bundle.exercise(work, artifact, spec)
            self.assertTrue(result['passed'])
            self.assertTrue(result['prepublication_recovery'])
            self.assertTrue(result['postpublication_recovery'])
            self.assertTrue(result['original_generation_restored'])
            self.assertEqual(result['regular_files'], 2)
            self.assertEqual(result['library_symlinks'], 1)
            self.assertEqual(result['inventory']['lib/ollama/libfixture.so']['link'], 'libfixture.so.1')

    def test_version_requires_the_pinned_upstream_client_warning_not_server_or_errors(self):
        good = subprocess.CompletedProcess([], 0, b'Warning: client version is 0.24.0\n', b'')
        self.assertEqual(bundle.client_version(good, '0.24.0'), '0.24.0')
        for code, text in [(1, good.stdout), (0, b'ollama version is 0.24.0\n'),
                           (0, b'Warning: client version is 0.23.0\n'), (0, good.stdout * 2), (127, b'PRIVATE_DIAGNOSTIC')]:
            with self.subTest(code=code, text=text), self.assertRaises(ValueError) as error:
                bundle.client_version(subprocess.CompletedProcess([], code, text, b''), '0.24.0')
            self.assertNotIn('PRIVATE_DIAGNOSTIC', str(error.exception))

    def test_input_hash_or_symlink_fails_before_tar_or_target_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = root / 'candidate'
            artifact.write_bytes(b'bad')
            link = root / 'link'
            link.symlink_to(artifact)
            for target in (artifact, link):
                work = root / ('work-' + target.name)
                work.mkdir()
                spec = dict(artifact_size=3, artifact_sha256='0' * 64)
                with self.subTest(target=target), patch.object(bundle, 'run') as run, self.assertRaises((ValueError, OSError)):
                    bundle.exercise(work, target, spec)
                run.assert_not_called()
                self.assertFalse((work / 'prefix').exists())

    def test_inventory_rejects_foreign_paths_and_symlinks_before_hashing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prefix = root / 'prefix'
            (prefix / 'bin').mkdir(parents=True)
            target = prefix / 'bin/ollama'
            target.write_bytes(b'app')
            entries = {'bin/ollama': dict(kind='-', size=3, link=None)}
            (prefix / 'extra').write_bytes(b'PRIVATE_FIXTURE')
            with patch.object(bundle, 'digest', side_effect=AssertionError('No hash')), self.assertRaises(ValueError):
                bundle.inventory(prefix, entries)
            (prefix / 'extra').unlink()
            target.unlink()
            target.symlink_to(root / 'private')
            with patch.object(bundle, 'digest', side_effect=AssertionError('No hash')), self.assertRaises(ValueError):
                bundle.inventory(prefix, entries)
            alias = root / 'alias'
            alias.symlink_to(prefix)
            with self.assertRaises(ValueError):
                bundle.inventory(alias, entries)

    def test_bundle_container_is_private_disk_backed_and_default_stays_read_only(self):
        spec = rebuild.environment()
        command = rebuild.bundle_command(spec, 'fixture')
        for option in ('--network=none', '--http-proxy=false', '--user=1000:1000', '--cap-drop=all', '--security-opt=no-new-privileges'):
            self.assertIn(option, command)
        self.assertFalse(any(x.startswith(('--mount', '--volume', '--privileged', '--device', '--tmpfs=')) for x in command))
        self.assertNotIn('--read-only', command)
        self.assertIn('--read-only', rebuild.create_command(spec, 'fixture'))
        self.assertEqual(command[-3:], ['automation/testing/ollama_bundle.py', '--artifact', '/artifact.tar.zst'])

    def test_cli_and_direct_preview_never_read_artifact_or_start_processes(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'container', '--scenario', 'ollama-bundle',
                                     '--candidate', '/missing/archive', '--json']), 0)
        self.assertFalse(json.loads(output.getvalue())['execute'])
        run.assert_not_called()
        with patch.object(rebuild, 'execute', side_effect=AssertionError('Preview only')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rebuild.main(['--scenario', 'ollama-bundle', '--candidate', '/missing/archive']), 0)
        for options in (['--environment', 'container', '--candidate', '/missing/archive'],
                        ['--environment', 'vm', '--scenario', 'ollama-bundle']):
            with patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['test', *options, '--json'])
            run.assert_not_called()

    def test_mismatched_bundle_report_invalidates_success_and_removes_exact_container(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = json.loads((ROOT / bundle.RECIPE).read_text())
            for name, content in [(bundle.RECIPE, json.dumps(recipe)), ('domains/services/OLLAMA.md', 'Fixture')]:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            report = root / 'local/fedora-ollama-bundle-report.json'
            report.parent.mkdir()
            report.write_text('{"passed":true}')
            calls = []
            container = 'c' * 64
            def execute(argv, *args, **kwargs):
                calls.append(argv)
                if argv[0] == 'git':
                    return 'a' * 40
                if argv[:3] == ['podman', 'image', 'inspect']:
                    return 'b' * 64
                if argv[:2] == ['podman', 'create']:
                    return container
                if argv[:2] == ['podman', 'start']:
                    return '{"passed":true,"artifact_sha256":"wrong"}'
                if argv[:2] == ['podman', 'inspect']:
                    return '{"ExitCode":0}'
                return ''
            def snapshot(source, destination, **kwargs):
                destination.write_bytes(b'public fixture')
            with patch.object(rebuild, 'ROOT', root), patch.object(rebuild, 'environment', return_value=rebuild.environment()), \
                    patch.object(rebuild, 'export_index', return_value='d' * 40), patch.object(rebuild, 'execute', side_effect=execute), \
                    patch('workstation_core.artifact_review.snapshot', side_effect=snapshot), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rebuild.main(['--run', '--scenario', 'ollama-bundle', '--candidate', '/explicit/archive']), 1)
            self.assertFalse(json.loads(report.read_text())['passed'])
            self.assertIn(['podman', 'rm', '--force', container], calls)
            self.assertEqual(report.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
