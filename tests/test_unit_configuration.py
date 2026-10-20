"""Loaded path attribution uses explicit fixtures, never host file contents."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import unit_configuration as config

UNIT = 'service:system:example.service'
FILE = 'system:/etc/systemd/system/example.service'
DROPIN = 'home:.config/systemd/user/example.service.d/10-owned.conf'


def declarations():
    resources = [dict(id=FILE, kind='system', declarative=True, manager='system',
        target='/etc/systemd/system/example.service', source='domains/services/files/example.service'),
        dict(id=DROPIN, kind='home', declarative=True, manager='manage',
        target='.config/systemd/user/example.service.d/10-owned.conf', source='domains/desktop/home/10-owned.conf')]
    return dict(resources=resources, relations=[dict(source=UNIT, target=FILE, relation='configured-by')])


class UnitConfigurationTests(unittest.TestCase):
    def test_matches_lexical_targets_without_reading_files_or_changing_declarations(self):
        data = declarations()
        before = copy.deepcopy(data)
        index = config.declarations(data, Path('/private/ACCOUNT'))
        value = config.observe(dict(LoadState='loaded', FragmentPath='/etc/systemd/system/example.service',
            DropInPaths='/private/ACCOUNT/.config/systemd/user/example.service.d/10-owned.conf'), UNIT, index)
        self.assertTrue(value['complete'])
        self.assertFalse(value['content_verified'])
        self.assertEqual(value['fragment']['declarations'][0]['resource'], FILE)
        self.assertEqual(value['dropins'][0]['declarations'][0]['resource'], DROPIN)
        self.assertEqual(value['declared_not_reported'], [])
        self.assertEqual(value['uninspected_categories'], {})
        self.assertNotIn('/private/', json.dumps(value))
        self.assertEqual(data, before)

    def test_uninspected_paths_have_categories_without_names_or_project_ownership(self):
        fields = dict(LoadState='loaded', FragmentPath='/PRIVATE_PROJECT/secret.service',
            DropInPaths='/usr/lib/systemd/system/service.d/PRIVATE_NAME.conf /run/PRIVATE_RUNTIME.conf /etc/PRIVATE_LOCAL.conf')
        result = config.observe(fields, UNIT, config.declarations(declarations(), Path('/account')))
        self.assertTrue(result['complete'])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(result['uninspected_categories'], dict(vendor=1, runtime=1, **{'system-local': 1, 'account-or-external': 1}))
        self.assertEqual(result['declared_not_reported'], [FILE])
        self.assertTrue(all(not r['declarations'] for r in result['dropins']))

    def test_empty_loaded_metadata_is_known_but_not_reported_is_not_absence(self):
        result = config.observe(dict(LoadState='loaded', FragmentPath='', DropInPaths=''), UNIT,
                                config.declarations(declarations(), Path('/account')))
        self.assertTrue(result['complete'])
        self.assertEqual(result['fragment']['status'], 'not-reported')
        self.assertEqual(result['dropin_count'], 0)
        self.assertEqual(result['declared_not_reported'], [FILE])
        self.assertNotIn('drift', result)

    def test_partial_metadata_preserves_known_fragment_without_false_not_reported(self):
        result = config.observe(dict(LoadState='loaded', FragmentPath='/etc/systemd/system/example.service'), UNIT,
                                config.declarations(declarations(), Path('/account')))
        self.assertFalse(result['complete'])
        self.assertEqual(result['fragment']['declarations'][0]['resource'], FILE)
        self.assertIsNone(result['dropins'])
        self.assertIsNone(result['declared_not_reported'])

    def test_shell_quoted_space_and_literal_unit_escape_match_without_path_unescaping(self):
        data = declarations()
        data['resources'][1]['target'] = r'.config/systemd/user/example\x2done.service.d/10 custom.conf'
        result = config.observe(dict(LoadState='loaded', FragmentPath='',
            DropInPaths=r'"/account/.config/systemd/user/example\\x2done.service.d/10 custom.conf"'), UNIT,
            config.declarations(data, Path('/account')))
        self.assertTrue(result['complete'])
        self.assertEqual(result['dropins'][0]['declarations'][0]['resource'], DROPIN)

    def test_masked_unloaded_and_unknown_do_not_prove_configured_files_absent(self):
        index = config.declarations(declarations(), Path('/account'))
        for state in ('masked', 'not-found', 'error', None):
            with self.subTest(state=state):
                result = config.observe(dict(LoadState=state, FragmentPath='', DropInPaths=''), UNIT, index)
                self.assertTrue(result['complete'])  # Only the two path properties.
                self.assertIsNone(result['declared_not_reported'])

    def test_unsupported_noncanonical_or_oversized_paths_are_incomplete_without_raw_errors(self):
        index = config.declarations(declarations(), Path('/account'))
        for raw in ('relative/PRIVATE.conf', '/etc/../PRIVATE.conf', '/etc//PRIVATE.conf',
                    '/etc/./PRIVATE.conf', '"/PRIVATE/unterminated', '/run/PRIVATE.conf /run/PRIVATE.conf',
                    ' '.join('/run/PRIVATE' + str(i) for i in range(config.MAX_DROPINS + 1)),
                    '/PRIVATE/' + 'x' * config.MAX_FIELD_BYTES):
            with self.subTest(raw=raw[:30]):
                result = config.observe(dict(LoadState='loaded', FragmentPath='', DropInPaths=raw), UNIT, index)
                self.assertFalse(result['complete'])
                self.assertIsNone(result['dropins'])
                self.assertIsNone(result['declared_not_reported'])
                self.assertNotIn('PRIVATE', json.dumps(result))

    def test_ambiguous_target_does_not_choose_an_owner(self):
        data = declarations()
        data['resources'].append(dict(data['resources'][0], id='system:duplicate'))
        result = config.observe(dict(LoadState='loaded', FragmentPath='/etc/systemd/system/example.service', DropInPaths=''),
                                UNIT, config.declarations(data, Path('/account')))
        self.assertEqual(result['fragment']['status'], 'ambiguous-declaration')
        self.assertFalse(result['complete'])
        self.assertIsNone(result['declared_not_reported'])

    def test_only_declared_file_resources_participate_and_activation_is_separate(self):
        data = declarations()
        data['resources'].extend([dict(id='observed', kind='home', target='.config/private', declarative=False),
                                  dict(id='external', kind='component', target='/etc/private', declarative=False)])
        data['relations'].append(dict(source=UNIT, target='unrelated-link', relation='activation-configured-by'))
        targets, expected = config.declarations(data, Path('/account'))
        self.assertEqual(len(targets), 2)
        self.assertEqual(expected[UNIT], {FILE})
