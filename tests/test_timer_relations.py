"""Timer trigger knowledge is source-scoped and never activation authority."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, unit_relations


class TimerRelationsTests(unittest.TestCase):
    def test_default_requires_a_full_timer_with_a_timer_section(self):
        text = '[Unit]\nDescription=Fixture\n [Timer] \nOnStartupSec=2min\n'
        result = unit_relations.timer_activation(text, 'example.timer', fragment=True)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['unit'], 'example.service')
        self.assertEqual(result[0]['derivation'], 'systemd-timer-name-default')
        self.assertIn(result[0]['text'], text)
        self.assertTrue(result[0]['resolvable'])
        for body, unit, fragment in [(text, 'example.timer', False), (text, 'example.service', True),
                                     ('[Unit]\nDescription=Empty\n', 'example.timer', True)]:
            with self.subTest(body=body, unit=unit, fragment=fragment):
                self.assertEqual(unit_relations.timer_activation(body, unit, fragment), [])

    def test_explicit_setting_is_used_without_an_additional_default(self):
        for fragment in (False, True):
            rows = unit_relations.timer_activation('[Timer]\nUnit=other.target\n', 'example.timer', fragment)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['unit'], 'other.target')
            self.assertEqual(rows[0]['derivation'], 'timer-unit-setting')
            self.assertTrue(rows[0]['resolvable'])

    def test_invalid_ambiguous_and_template_settings_remain_unresolved(self):
        for value in ['', 'another.timer', 'example@%i.service', '../private.service',
                      'one.service two.service', 'one.service\nUnit=two.service',
                      'example@.service', 'x' * 256 + '.service']:
            with self.subTest(value=value):
                rows = unit_relations.timer_activation('[Timer]\nUnit=' + value + '\n', 'example.timer', True)
                self.assertEqual(len(rows), 1)
                self.assertFalse(rows[0]['resolvable'])
        self.assertFalse(unit_relations.timer_activation('[Timer]\n', 'example@.timer', True)[0]['resolvable'])
        instance = unit_relations.timer_activation('[Timer]\n', 'example@instance.timer', True)[0]
        self.assertTrue(instance['resolvable'])
        self.assertEqual(instance['unit'], 'example@instance.service')

    def test_collector_preserves_scope_and_does_not_merge_dropins_or_expand_templates(self):
        resources = [dict(target='.config/systemd/user/example.timer', source='domains/services/home/example.timer'),
                     dict(target='.config/systemd/user/example.timer.d/20-target.conf', source='domains/services/home/override.conf'),
                     dict(target='.config/systemd/user/worker@.timer', source='domains/services/home/template.timer')]
        contents = {'domains/services/home/example.timer': '[Timer]\nOnActiveSec=1h\n',
                    'domains/services/home/override.conf': '[Timer]\nUnit=other.service\n',
                    'domains/services/home/template.timer': '[Timer]\nOnActiveSec=1h\n'}
        def source(root, relative):
            from unittest.mock import Mock
            return Mock(read_text=lambda: contents[relative])
        with patch.object(unit_relations, 'regular_source', side_effect=source):
            rows, unresolved = unit_relations.collect(Path('/not-read'), resources)
        self.assertEqual(len(rows), 2)
        self.assertEqual({r['scope'] for r in rows}, {'declared-source', 'declared-timer-default'})
        self.assertTrue(all(not r['effective'] for r in rows))
        self.assertEqual(len(unresolved), 1)
        self.assertIn('worker@.service', unresolved[0]['target'])
        self.assertTrue(all(r['evidence']['contract'] == unit_relations.TIMER_CONTRACT for r in rows))

    def test_catalog_explains_rede_timer_without_claiming_service_enablement(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
        timer, service = 'service:user:rede-vigiar.timer', 'service:user:rede-vigiar.service'
        rows = [r for r in data['relations'] if r['source'] == timer and r['target'] == service and r['relation'] == 'triggers']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['scope'], 'declared-timer-default')
        self.assertFalse(rows[0]['effective'])
        item = catalog.resolve(data, service)
        self.assertNotIn('desired', item)
        self.assertEqual(item['responsibilities']['activation']['declared'], [])
        reverse = catalog.dependencies(data, service, reverse=True)
        self.assertIn(timer, {r['source'] for r in reverse['relations']})
