"""Real desktop pins must not expand trust, installation or baseline replacements."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import vm_common as vm
import vm_session_packages as fixture

ROOT = Path(__file__).resolve().parents[1]


class SessionArtifactTests(unittest.TestCase):
    def test_real_stack_and_prior_library_are_pinned_without_commands(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')):
            data = fixture.specification(ROOT)
            values = fixture.packages(ROOT)
        self.assertEqual(len(values), 375)
        self.assertEqual(len(data['packages']), 374)
        self.assertEqual({r['name'] for r in data['rollback_packages']}, {'libstdc++'})
        self.assertEqual({r['authority'] for r in values}, {'fedora44', *fixture.AUTHORITIES})

    def reject(self, data):
        with patch.object(Path, 'read_text', return_value=json.dumps(data)), self.assertRaises(ValueError):
            fixture.specification(ROOT)

    def test_signer_scope_and_public_key_path_cannot_expand(self):
        original = fixture.specification(ROOT)
        for value in (None, {}, dict(key={}), copy.deepcopy(original['copr_authorities'][fixture.AUTHORITIES[0]])):
            data = copy.deepcopy(original)
            if isinstance(value, dict) and value.get('key'):
                value['key']['source'] = '../private-key.asc'
            data['copr_authorities'][fixture.AUTHORITIES[0]] = value
            with self.subTest(value=value):
                self.reject(data)
        data = copy.deepcopy(original)
        data['copr_authorities']['another/provider'] = data['copr_authorities'][fixture.AUTHORITIES[0]]
        self.reject(data)

    def test_replacements_cannot_expand_or_lose_the_before_artifact(self):
        original = fixture.specification(ROOT)
        for change in ('extra', 'name', 'before', 'rollback'):
            data = copy.deepcopy(original)
            if change == 'extra':
                data['replacements'].append(dict(name='systemd', before='old', after='new'))
            elif change == 'name':
                data['replacements'][0]['name'] = 'systemd'
            elif change == 'before':
                data['replacements'][0]['before'] = data['replacements'][0]['after']
            else:
                data['rollback_packages'] = []
            with self.subTest(change=change):
                self.reject(data)

    def test_package_identity_and_origin_cannot_be_relaxed(self):
        original = fixture.specification(ROOT)
        for key, value in [('name', 'unsafe/name'), ('filename', '../escape.rpm'), ('url', 'https://example.org/unsigned.rpm'),
                           ('authority', 'another/provider'), ('size', 0), ('sha256', 'short')]:
            data = copy.deepcopy(original)
            data['packages'][0][key] = value
            with self.subTest(key=key):
                self.reject(data)
        data = copy.deepcopy(original)
        data['packages'].append(data['packages'][0])
        self.reject(data)

    def test_copr_artifact_cannot_claim_another_provider(self):
        data = fixture.specification(ROOT)
        row = next(r for r in data['packages'] if r['authority'] == fixture.AUTHORITIES[0])
        row['authority'] = fixture.AUTHORITIES[1]
        self.reject(data)

    def test_package_present_only_in_solver_image_cannot_be_omitted(self):
        data = fixture.specification(ROOT)
        data['packages'] = [row for row in data['packages'] if row['name'] != 'lua']
        self.reject(data)

    def test_no_implicit_fetch_or_trust_import_when_cache_missing(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(vm, 'fetch', side_effect=AssertionError('No fetch')), \
                patch.object(vm, 'run', side_effect=AssertionError('No trust import')), self.assertRaisesRegex(ValueError, 'explicit fetch'):
            fixture.prepare(ROOT, Path(temporary))

    def test_signature_output_is_scoped_per_file_and_refuses_duplicates(self):
        output = '/private/one.rpm:\n key fingerprint: one: OK\n/private/two.rpm:\n key fingerprint: two: OK\n'
        blocks = fixture.signature_blocks(output)
        self.assertEqual(blocks['one.rpm'], [' key fingerprint: one: OK'])
        self.assertEqual(blocks['two.rpm'], [' key fingerprint: two: OK'])
        with self.assertRaises(ValueError):
            fixture.signature_blocks(output + '/another/one.rpm:\n key fingerprint: one: OK\n')


if __name__ == '__main__':
    unittest.main()
