"""Compile minimal upstream functions with proposed guards, without DRM/session access.

This checks the specific null dereferences, not complete Hyprland/Aquamarine,
RPM packaging, plugin ABI, GPU behavior or physical dock stability.
"""
import hashlib
import contextlib
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / 'domains/desktop/recipes/hotplug-guards'
FIXTURES = ROOT / 'tests/fixtures/hotplug-guards'
COMPILER = shutil.which('c++')

WORKSPACE_HEADER = '''
#include <memory>
#include <sys/resource.h>
struct CWorkspace;
struct Monitor {
    std::shared_ptr<CWorkspace> m_activeWorkspace, m_activeSpecialWorkspace;
};
struct CWorkspace {
    int m_id = 1;
    std::weak_ptr<Monitor> m_monitor;
    bool isVisibleNotCovered();
};
'''
WORKSPACE_MAIN = '''
int main() {
    const rlimit no_core{0, 0};
    if (setrlimit(RLIMIT_CORE, &no_core)) return 90;
    CWorkspace ws;
    if (ws.isVisibleNotCovered()) return 1;
    auto monitor = std::make_shared<Monitor>();
    ws.m_monitor = monitor;
    if (ws.isVisibleNotCovered()) return 2; // null active workspace: original fails here
    monitor->m_activeWorkspace = std::make_shared<CWorkspace>();
    if (!ws.isVisibleNotCovered()) return 3;
    monitor->m_activeWorkspace->m_id = 2;
    if (ws.isVisibleNotCovered()) return 4;
    monitor->m_activeSpecialWorkspace = std::make_shared<CWorkspace>();
    if (!ws.isVisibleNotCovered()) return 5;
    monitor->m_activeSpecialWorkspace->m_id = 3;
    if (ws.isVisibleNotCovered()) return 6;
}
'''
AQUAMARINE_HEADER = '''
#include <memory>
#include <vector>
#include <sys/resource.h>
namespace Aquamarine {
struct Output { bool asyncCommitEventPending = false; int emitted = 0; };
struct Connector { std::shared_ptr<Output> output; };
struct CDRMBackend {
    std::vector<std::shared_ptr<Connector>> connectors;
    void emitAsyncCommitEvent(std::shared_ptr<Output> output) { ++output->emitted; }
    void flushAsyncCommitEvents();
};
}
'''
AQUAMARINE_MAIN = '''
int main() {
    const rlimit no_core{0, 0};
    if (setrlimit(RLIMIT_CORE, &no_core)) return 90;
    Aquamarine::CDRMBackend backend;
    backend.flushAsyncCommitEvents();
    auto empty = std::make_shared<Aquamarine::Connector>();
    auto active = std::make_shared<Aquamarine::Connector>();
    auto idle = std::make_shared<Aquamarine::Connector>();
    active->output = std::make_shared<Aquamarine::Output>();
    idle->output = std::make_shared<Aquamarine::Output>();
    active->output->asyncCommitEventPending = true;
    backend.connectors = {nullptr, empty, active, idle};
    backend.flushAsyncCommitEvents(); // original fails on null connector
    return active->output->emitted == 1 && idle->output->emitted == 0 ? 0 : 1;
}
'''


@unittest.skipUnless(COMPILER and shutil.which('git'), 'C++ compiler and Git required for isolated guard regression')
class HotplugGuardTests(unittest.TestCase):
    def check_function(self, name, header, main):
        source = json.loads((RECIPE / 'source.json').read_text())['sources'][name]
        patch = RECIPE / source['patch']
        self.assertEqual(hashlib.sha256(patch.read_bytes()).hexdigest(), source['patch_sha256'])
        self.assertEqual(hashlib.sha256((FIXTURES / (name + '.cpp')).read_bytes()).hexdigest(), source['fixture_sha256'])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            function = root / source['path']
            function.parent.mkdir(parents=True)
            function.write_bytes((FIXTURES / (name + '.cpp')).read_bytes())

            def run_function(label):
                translation = root / 'probe.cpp'
                translation.write_text(header + '\n' + function.read_text() + '\n' + main)
                binary = root / label
                built = subprocess.run([COMPILER, '-std=c++20', '-O1', '-fsanitize=undefined',
                    '-fsanitize-undefined-trap-on-error', '-fno-sanitize-recover=all', str(translation), '-o', str(binary)],
                    capture_output=True, text=True, timeout=30, check=False)
                self.assertEqual(built.returncode, 0, built.stderr)
                return subprocess.run([str(binary)], capture_output=True, text=True, timeout=5,
                    env=dict(os.environ, UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=0'), check=False)

            original = run_function('before')
            self.assertEqual(original.returncode, -signal.SIGILL)  # UBSan trap, core dumps disabled in fixture main.
            result = subprocess.run(['git', 'apply', '--', str(patch)], cwd=root,
                                    capture_output=True, text=True, timeout=5, check=False,
                                    env={k: v for k, v in os.environ.items() if not k.startswith('GIT_')})
            self.assertEqual(result.returncode, 0, result.stderr)
            guarded = run_function('after')
            self.assertEqual(guarded.returncode, 0, guarded.stderr)
            self.assertEqual(guarded.stderr, '')

    def test_workspace_without_active_workspace_and_existing_visibility_cases(self):
        self.check_function('hyprland', WORKSPACE_HEADER, WORKSPACE_MAIN)

    def test_teardown_null_connector_and_pending_output_delivery(self):
        self.check_function('aquamarine', AQUAMARINE_HEADER, AQUAMARINE_MAIN)


class BuildRecipeSafetyTests(unittest.TestCase):
    def load_recipe(self, name):
        spec = spec_from_file_location(name.replace('-', '_'), RECIPE / (name + '.py'))
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_container_builder_refuses_host_before_any_package_command(self):
        module = self.load_recipe('build-rpms')
        with patch.dict(os.environ, {}, clear=True), patch.object(module, 'run', side_effect=AssertionError('Host mutation')):
            with self.assertRaisesRegex(ValueError, 'disposable recipe image'):
                module.main()

    def test_cache_publication_is_complete_private_idempotent_and_preserves_collisions_and_links(self):
        module = self.load_recipe('prepare-build')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'input'
            module.publish(path, b'public fixture')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            module.publish(path, b'public fixture')
            with self.assertRaisesRegex(ValueError, 'differs'):
                module.publish(path, b'different proposal')
            self.assertEqual(path.read_bytes(), b'public fixture')
            link = Path(temp) / 'link'
            link.symlink_to(path)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                module.publish(link, b'replacement')
            self.assertEqual(path.read_bytes(), b'public fixture')

    def test_digest_refuses_changed_source_and_never_reads_through_a_link(self):
        module = self.load_recipe('build-rpms')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'source'
            path.write_bytes(b'reviewed')
            expected = hashlib.sha256(b'reviewed').hexdigest()
            module.digest(path, expected)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'reviewed digest'):
                module.digest(path, expected)
            path.unlink()
            path.symlink_to('/not-to-be-read')
            with patch.object(Path, 'read_bytes', side_effect=AssertionError('Followed link')):
                with self.assertRaises(ValueError):
                    module.digest(path, expected)

    def test_preparation_defaults_to_plan_without_network_or_writes(self):
        module = self.load_recipe('prepare-build')
        with patch('sys.argv', ['prepare-build.py']), \
                patch.object(module, 'HTTPSConnection', side_effect=AssertionError('Network')), \
                patch.object(module, 'publish', side_effect=AssertionError('Write')), contextlib.redirect_stdout(io.StringIO()) as output:
            module.main()
        self.assertIn('Plan only', output.getvalue())
        self.assertIn('No host RPM changes', output.getvalue())

    def test_download_follows_only_reviewed_https_origins_and_does_not_expose_redirect_tokens(self):
        module = self.load_recipe('prepare-build')
        first = Mock()
        first.getresponse.return_value.status = 301
        first.getresponse.return_value.getheader.return_value = 'https://packages.redhat.com/public-package'
        second = Mock()
        second.getresponse.return_value.status = 302
        second.getresponse.return_value.getheader.return_value = 'https://copr-pulp-prod.s3.amazonaws.com/artifact?opaque-fixture'
        final = Mock()
        final.getresponse.return_value.status = 200
        final.getresponse.return_value.read.return_value = b'public fixture'
        with patch.object(module, 'HTTPSConnection', side_effect=[first, second, final]) as client:
            self.assertEqual(module.download('https://download.copr.fedorainfracloud.org/package'), b'public fixture')
        self.assertEqual([c.args[0] for c in client.call_args_list], [
            'download.copr.fedorainfracloud.org', 'packages.redhat.com', 'copr-pulp-prod.s3.amazonaws.com'])
        final.request.assert_called_once_with('GET', '/artifact?opaque-fixture')
        for connection in (first, second, final):
            connection.close.assert_called_once_with()
        for destination in ('http://packages.redhat.com/plain', 'https://unreviewed.example/public',
                            'file:///private', 'https://credential@packages.redhat.com/public'):
            first.reset_mock()
            first.getresponse.return_value.getheader.return_value = destination
            with patch.object(module, 'HTTPSConnection', return_value=first) as client:
                with self.assertRaisesRegex(ValueError, 'reviewed HTTPS origins'):
                    module.download('https://download.copr.fedorainfracloud.org/package')
                self.assertEqual(client.call_count, 1)

    def test_download_redirect_limit_and_failure_never_include_a_signed_url(self):
        module = self.load_recipe('prepare-build')
        connection = Mock()
        connection.getresponse.return_value.status = 302
        connection.getresponse.return_value.getheader.return_value = 'https://packages.redhat.com/retry?opaque-fixture'
        with patch.object(module, 'HTTPSConnection', return_value=connection) as client:
            with self.assertRaisesRegex(ValueError, 'limit exceeded') as error:
                module.download('https://download.copr.fedorainfracloud.org/package')
            self.assertEqual(client.call_count, 4)
            self.assertNotIn('opaque-fixture', str(error.exception))
        connection.getresponse.return_value.status = 404
        with patch.object(module, 'HTTPSConnection', return_value=connection):
            with self.assertRaisesRegex(ValueError, 'source is unavailable') as error:
                module.download('https://packages.redhat.com/missing?opaque-fixture')
            self.assertNotIn('opaque-fixture', str(error.exception))


if __name__ == '__main__':
    unittest.main()
