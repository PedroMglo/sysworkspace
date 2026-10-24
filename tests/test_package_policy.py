"""Native lifecycle decisions must not adopt observations or erase open scopes."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation
from workstation_core import catalog, coverage, package_metadata, package_policy


class PackageLifecycleTests(unittest.TestCase):
    def test_offline_inspect_assigns_only_native_transactions_without_desired_installation(self):
        with patch.object(workstation.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
            for name, disposition in (('kernel', 'distribution-base'), ('dracut-live', 'preserve-observed')):
                view = catalog.inspect(data, 'observed-package:' + name)
                resource = view['resource']
                policy = resource['package_responsibilities']
                self.assertEqual(policy['lifecycle']['manager'], 'rpm-dnf')
                self.assertEqual(policy['lifecycle']['disposition'], disposition)
                self.assertEqual(policy['desired_installation'], 'not-declared')
                self.assertEqual(policy['historical_origin'], 'not-established-by-policy')
                self.assertEqual(policy['effective_state'], 'not-verified')
                self.assertEqual(resource['manager'], 'none')
                self.assertFalse(resource['declarative'])
                self.assertNotIn('desired', resource)
                self.assertNotIn('origin_owner', resource)

    def test_lifecycle_alone_keeps_configuration_recovery_and_history_in_review(self):
        decisions = copy.deepcopy(capture_inventory.policy()['packages'])
        for decision in decisions:
            decision.pop('responsibility_review', None)
        real = catalog.read

        def read(root, name):
            result = real(root, name)
            if name == 'capture-policy':
                result = dict(result, packages=decisions)
            return result

        with patch.object(catalog, 'read', side_effect=read):
            report = coverage.report(workstation.ROOT)
        pending = {r['resource']: r for r in report['review_resources']}
        for name in ('kernel', 'grubby', 'anaconda-install-env-deps'):
            row = pending['observed-package:' + name]
            self.assertEqual(row['review_dimensions'],
                             ['installation-origin', 'configuration-ownership', 'rebuild-recovery'])
            self.assertEqual(row['package_responsibilities']['lifecycle']['manager'], 'rpm-dnf')
        self.assertFalse(report['complete'])

    def test_explicit_preservation_review_keeps_unknowns_and_does_not_adopt_packages(self):
        report = coverage.report(workstation.ROOT)
        pending = {r['resource']: r for r in report['review_resources']}
        data = catalog.build()
        reviewed = report['package_responsibility_reviews']['resources']
        self.assertEqual(len(reviewed), 65)
        for name in ('kernel', 'grubby', 'anaconda-install-env-deps'):
            identifier = 'observed-package:' + name
            self.assertNotIn(identifier, pending)
            self.assertIn(identifier, reviewed)
            resource = catalog.resolve(data, identifier)
            policy = resource['package_responsibilities']
            self.assertEqual(policy['review']['historical_origin'], 'unknown-accepted')
            self.assertIn('local-overrides-and-other-inputs', policy['review']['unverified'])
            self.assertIn('native-transaction-recovery', policy['review']['unverified'])
            self.assertEqual(resource['manager'], 'none')
            self.assertFalse(resource['declarative'])
            self.assertNotIn('desired', resource)
            self.assertEqual(policy['effective_state'], 'not-verified')
        # This negative case must remain unreviewed even as real applications
        # gain declarations; a name or classification alone never closes it.
        real = catalog.read
        def read(root, name):
            value = real(root, name)
            if name == 'observed/coverage':
                value = copy.deepcopy(value)
                value['requested_packages'].append(dict(name='unreviewed-rpm-fixture',
                    kind='manual-source', reason='Unreviewed fixture without desired installation'))
            if name == 'capture-policy':
                value = copy.deepcopy(value)
                value['packages'].append(dict(pattern='unreviewed-rpm-fixture', kind='manual-source',
                    reason='Classification is not an administrative review'))
            return value
        with patch.object(catalog, 'read', side_effect=read):
            negative = coverage.report(workstation.ROOT)
        self.assertIn('observed-package:unreviewed-rpm-fixture', {r['resource'] for r in negative['review_resources']})
        self.assertFalse(report['complete'])

    def test_optional_package_declaration_preserves_old_observation_query_and_unknown_history(self):
        data = catalog.build()
        item = catalog.resolve(data, 'observed-package:chatgpt')
        self.assertEqual(item['id'], 'package:chatgpt')
        self.assertEqual(item['manager'], 'packages')
        self.assertEqual(item['group'], 'chatgpt')
        historical = item['published_package_decision']
        self.assertEqual(historical['decision']['kind'], 'manual-source')
        self.assertEqual(historical['source'], 'manifests/observed/coverage.json')
        self.assertFalse(historical['current_presence_verified'])
        self.assertNotIn('package_responsibilities', item)
        group = catalog.read(workstation.ROOT, 'packages')['grupos']['chatgpt']
        self.assertIs(group['manual'], True)
        self.assertIs(group['omissao'], False)

    def test_manual_candidates_keep_native_preservation_separate_from_installation_history_and_intent(self):
        with patch.object(workstation.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
            report = coverage.report(workstation.ROOT)
        pending = {r['resource'] for r in report['review_resources']}
        for name in ('dbeaver-ce', 'docker-sbx'):
            item = catalog.resolve(data, 'observed-package:' + name)
            policy = item['package_responsibilities']
            with self.subTest(name=name):
                self.assertEqual(item['observation']['kind'], 'manual-source')
                self.assertEqual(item['classification'], 'MANUAL')
                self.assertEqual(policy['lifecycle']['manager'], 'rpm-dnf')
                self.assertEqual(policy['lifecycle']['disposition'], 'preserve-observed')
                self.assertEqual(policy['review']['historical_origin'], 'unknown-accepted')
                self.assertEqual(policy['review']['reconstruction'], 'not-requested')
                self.assertIn('native-transaction-recovery', policy['review']['unverified'])
                self.assertEqual(policy['desired_installation'], 'not-declared')
                self.assertEqual(policy['effective_state'], 'not-verified')
                self.assertEqual(item['manager'], 'none')
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertNotIn(item['id'], pending)
                self.assertTrue(item['manual_artifact_candidates'])
                self.assertTrue(all(c['scope'].startswith('Read-only RPM candidate') for c in item['manual_artifact_candidates']))

    def test_removing_manual_review_reopens_only_that_scope_without_changing_candidates_or_desired_state(self):
        before = catalog.build()
        policy = copy.deepcopy(capture_inventory.policy())
        next(d for d in policy['packages'] if d['pattern'] == '(?:dbeaver-ce|docker-sbx)').pop('responsibility_review')
        real = catalog.read

        def read(root, name):
            return policy if name == 'capture-policy' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read), \
                patch.object(workstation.subprocess, 'run', side_effect=AssertionError('Offline only')):
            after = catalog.build()
            pending = {r['resource'] for r in coverage.report(workstation.ROOT)['review_resources']}
        self.assertEqual({r['id'] for r in before['resources']}, {r['id'] for r in after['resources']})
        self.assertEqual(before['relations'], after['relations'])
        self.assertEqual({r['id']: r.get('desired') for r in before['resources'] if r['declarative']},
                         {r['id']: r.get('desired') for r in after['resources'] if r['declarative']})
        for name in ('dbeaver-ce', 'docker-sbx'):
            identifier = 'observed-package:' + name
            self.assertIn(identifier, pending)
            self.assertEqual(catalog.resolve(before, identifier)['manual_artifact_candidates'],
                             catalog.resolve(after, identifier)['manual_artifact_candidates'])

    def test_repository_providers_do_not_become_bootstrap_writers_or_installation_requirements(self):
        with patch.object(workstation.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
            report = coverage.report(workstation.ROOT)
        pending = {r['resource'] for r in report['review_resources']}
        for name in ('protonvpn-stable-release', 'rpmfusion-free-release',
                     'rpmfusion-nonfree-release', 'terra-release'):
            identifier = 'observed-package:' + name
            resource = catalog.resolve(data, identifier)
            policy = resource['package_responsibilities']
            self.assertEqual(policy['lifecycle']['manager'], 'rpm-dnf')
            self.assertEqual(policy['review']['reconstruction'], 'not-requested')
            self.assertEqual(policy['review']['configuration'], 'rpm-owned-payload-only')
            self.assertEqual(resource['procedure'], 'domains/packages/REPOSITORIES.md')
            self.assertEqual(resource['manager'], 'none')
            self.assertFalse(resource['declarative'])
            self.assertNotIn('desired', resource)
            self.assertNotIn('origin_owner', resource)
            self.assertNotIn(identifier, pending)
        for name in ('protonvpn-stable.repo', 'rpmfusion-free.repo', 'rpmfusion-nonfree.repo', 'terra.repo'):
            resource = catalog.resolve(data, 'repository:' + name)
            self.assertEqual(resource['manager'], 'packages')
            self.assertEqual(resource['transaction_manager'], 'system')
            self.assertEqual(resource['install_policy'], 'create-or-verify')
        decisions = copy.deepcopy(capture_inventory.policy())
        for row in decisions['packages']:
            if row['kind'] == 'repository-provider':
                row.pop('responsibility_review')
        real = catalog.read

        def read(root, name):
            return decisions if name == 'capture-policy' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read):
            unchanged = catalog.build()
            reopened = coverage.report(workstation.ROOT)
        self.assertEqual({r['id'] for r in data['resources']}, {r['id'] for r in unchanged['resources']})
        self.assertEqual(data['relations'], unchanged['relations'])
        self.assertIn('observed-package:terra-release', {r['resource'] for r in reopened['review_resources']})

    def test_invalid_preservation_cannot_claim_history_installation_or_automatic_recovery(self):
        for change in (dict(historical_origin='fedora'), dict(configuration='all-configuration'),
                       dict(reconstruction='install'), dict(recovery='automatic'),
                       dict(reviewed_at='2026-02-30'), dict(reason=''),
                       dict(references=['file:///etc/shadow']), dict(extra=True)):
            policy = capture_inventory.policy()
            policy['packages'][0]['responsibility_review'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                package_policy.validate(policy)
        policy = capture_inventory.policy()
        policy['packages'][0].pop('lifecycle')
        with self.assertRaises(ValueError):
            package_policy.validate(policy)

    def test_manual_external_and_desired_packages_do_not_inherit_native_observation_policy(self):
        policy = copy.deepcopy(capture_inventory.policy())
        for decision in policy['packages']:
            if decision['kind'] == 'manual-source':
                decision.pop('lifecycle', None)
                decision.pop('responsibility_review', None)
        real = catalog.read

        def read(root, name):
            return policy if name == 'capture-policy' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read):
            data = catalog.build()
        for identifier in ('observed-package:dbeaver-ce', 'observed-package:docker-sbx',
                           'package:wireguard-tools',
                           'package:dnf5'):
            resource = catalog.resolve(data, identifier)
            self.assertNotIn('package_responsibilities', resource)

    def test_hardware_review_preserves_native_payload_without_requesting_old_kmods_or_toolkits(self):
        data = catalog.build()
        report = coverage.report(workstation.ROOT)
        pending = {r['resource'] for r in report['review_resources']}
        hardware = [r for r in data['resources'] if r.get('observation', {}).get('kind') == 'hardware-manual']
        self.assertEqual(len(hardware), 5)
        for resource in hardware:
            self.assertEqual(resource['package_responsibilities']['lifecycle']['manager'], 'rpm-dnf')
            self.assertEqual(resource['package_responsibilities']['review']['reconstruction'], 'not-requested')
            self.assertEqual(resource['package_responsibilities']['desired_installation'], 'not-declared')
            self.assertEqual(resource['procedure'], 'domains/hardware/PACKAGES.md')
            self.assertEqual(resource['manager'], 'none')
            self.assertFalse(resource['declarative'])
            self.assertNotIn('desired', resource)
            self.assertNotIn(resource['id'], pending)
        group = catalog.resolve(data, 'app:hardware-nvidia')
        members = catalog.members(data, group['id'])
        self.assertIn('package:akmod-nvidia', members)
        self.assertNotIn('observed-package:cuda-toolkit-13-3', members)
        self.assertNotIn('observed-package:nvidia-container-toolkit', members)
        self.assertFalse(catalog.read(workstation.ROOT, 'packages')['grupos']['hardware-nvidia']['omissao'])

    def test_policy_change_cannot_relabel_an_old_observation_or_bypass_first_match(self):
        decisions = capture_inventory.policy()['packages']
        self.assertIsNone(package_policy.responsibilities(dict(name='kernel', kind='review'), decisions))
        self.assertIsNone(package_policy.responsibilities(dict(name='unreviewed', kind='base'), decisions))
        conditional = dict(pattern='kernel', kind='base', reason='Requires evidence', installation_reason='User')
        self.assertIsNone(package_policy.responsibilities(dict(name='kernel', kind='base'), [conditional, *decisions]))

    def test_external_native_lifecycle_uses_all_published_reason_evidence_without_adoption(self):
        with patch.object(workstation.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
            report = coverage.report(workstation.ROOT)
        external = [r for r in data['resources'] if r.get('observation', {}).get('kind') == 'external-native']
        self.assertEqual(len(external), 39)
        # wireguard-tools is already represented by its external RPM provider;
        # do not duplicate it as an unowned observation or replace that owner.
        wireguard = catalog.resolve(data, 'package:wireguard-tools')
        self.assertEqual(wireguard['manager'], 'external')
        self.assertNotIn('package_responsibilities', wireguard)
        pending = {r['resource']: r for r in report['review_resources']}
        for resource in external:
            policy = resource['package_responsibilities']
            self.assertEqual(policy['lifecycle']['manager'], 'rpm-dnf')
            self.assertEqual(policy['lifecycle']['disposition'], 'preserve-observed')
            evidence = policy['published_condition']
            self.assertEqual(evidence['source'], package_metadata.RPM_SNAPSHOT)
            self.assertEqual(evidence['snapshot_sha256'], resource['published_rpm']['snapshot_sha256'])
            self.assertIsNone(evidence['snapshot_date'])
            self.assertEqual(evidence['matching_records'], len(resource['published_rpm']['records']))
            self.assertEqual(policy['historical_origin'], 'not-established-by-policy')
            self.assertEqual(policy['configuration_ownership'], 'not-assigned')
            self.assertEqual(policy['effective_state'], 'not-verified')
            self.assertEqual(resource['manager'], 'none')
            self.assertFalse(resource['declarative'])
            self.assertNotIn('desired', resource)
            self.assertNotIn(resource['id'], pending)
            self.assertEqual(policy['review']['reconstruction'], 'not-requested')
            self.assertEqual(policy['review']['historical_origin'], 'unknown-accepted')

    def test_external_native_class_alone_empty_or_conflicting_snapshots_cannot_supply_reason(self):
        data = catalog.build()
        row = catalog.resolve(data, 'observed-package:bcc')
        observation, published = row['observation'], row['published_rpm']
        decisions = capture_inventory.policy()['packages']
        self.assertIsNotNone(package_policy.responsibilities(observation, decisions, published))
        for value in (None, [], 'invalid', {}, dict(published, snapshot_available=False),
                      dict(published, status='not-published'), dict(published, records=[]),
                      dict(published, snapshot_sha256=None), dict(published, source='unreviewed'),
                      dict(published, records=[{}]),
                      dict(published, records=[*published['records'], dict(published['records'][0], installation_reason='User')]),
                      dict(published, records=[dict(published['records'][0], snapshot_disposition='review')]),
                      dict(published, records=[dict(published['records'][0], name='different')])):
            with self.subTest(snapshot=value):
                self.assertIsNone(package_policy.responsibilities(observation, decisions, value))
        self.assertIsNone(package_policy.responsibilities(dict(observation, kind='review'), decisions, published))
        shadow = dict(pattern='bcc', kind='external-native', reason='Unreviewed first match')
        self.assertIsNone(package_policy.responsibilities(observation, [shadow, *decisions], published))

    def test_user_application_preservation_is_explicit_without_installation_or_registry_reads(self):
        with patch.object(workstation.subprocess, 'run', side_effect=AssertionError('Offline catalog only')):
            data = catalog.build()
            report = coverage.report(workstation.ROOT)
        item = catalog.resolve(data, 'observed-package:linuxtoys')
        policy = item['package_responsibilities']
        self.assertEqual(policy['published_condition']['installation_reason'], 'User')
        self.assertEqual(policy['review']['procedure'], 'domains/automation/LINUXTOYS.md')
        self.assertEqual(policy['lifecycle']['disposition'], 'preserve-observed')
        self.assertTrue(policy['review']['complete_in_scope'])
        self.assertEqual(policy['review']['reconstruction'], 'not-requested')
        self.assertEqual(policy['historical_origin'], 'not-established-by-policy')
        self.assertFalse(item['declarative'])
        self.assertNotIn('desired', item)
        self.assertEqual(item['manager'], 'none')
        self.assertNotIn(item['id'], {row['resource'] for row in report['review_resources']})
        decisions = copy.deepcopy(capture_inventory.policy())
        next(row for row in decisions['packages'] if row['pattern'] == 'linuxtoys').pop('responsibility_review')
        real = catalog.read
        def read(root, name):
            return decisions if name == 'capture-policy' else real(root, name)
        with patch.object(catalog, 'read', side_effect=read):
            pending = {row['resource'] for row in coverage.report(workstation.ROOT)['review_resources']}
        self.assertIn(item['id'], pending)

    def test_user_application_condition_needs_all_published_records_and_exact_reason(self):
        item = catalog.resolve(catalog.build(), 'observed-package:linuxtoys')
        decisions = capture_inventory.policy()['packages']
        published = item['published_rpm']
        for changed in (None, dict(published, records=[]), dict(published, snapshot_available=False),
                        dict(published, records=[dict(published['records'][0], installation_reason='External User')]),
                        dict(published, records=[dict(published['records'][0], snapshot_disposition='external-native')]),
                        dict(published, records=[*published['records'], {}])):
            with self.subTest(published=changed):
                self.assertIsNone(package_policy.responsibilities(item['observation'], decisions, changed))
        for reason in (None, 'External User', 'unknown', ''):
            policy = copy.deepcopy(capture_inventory.policy())
            value = next(row for row in policy['packages'] if row['pattern'] == 'linuxtoys')
            if reason is None:
                value.pop('installation_reason')
            else:
                value['installation_reason'] = reason
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                package_policy.validate(policy)

    def test_conditional_policy_requires_external_native_and_exact_reason(self):
        for reason in (None, 'User', 'unknown', ''):
            policy = capture_inventory.policy()
            decision = next(d for d in policy['packages'] if d['kind'] == 'external-native')
            if reason is None:
                decision.pop('installation_reason')
            else:
                decision['installation_reason'] = reason
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                package_policy.validate(policy)

    def test_lost_reason_evidence_reopens_only_lifecycle_without_erasing_review_or_sources(self):
        before = catalog.build()
        baseline = package_metadata.load_rpm_snapshot(workstation.ROOT)
        changed = copy.deepcopy(baseline)
        changed['records']['bcc'][0]['installation_reason'] = 'User'
        with patch.object(package_metadata, 'load_rpm_snapshot', return_value=changed), \
                patch.object(workstation.subprocess, 'run', side_effect=AssertionError('No query')):
            after = catalog.build()
            report = coverage.report(workstation.ROOT)
        identifier = 'observed-package:bcc'
        self.assertIn('package_responsibilities', catalog.resolve(before, identifier))
        self.assertNotIn('package_responsibilities', catalog.resolve(after, identifier))
        self.assertIn(identifier, {r['resource'] for r in report['review_resources']})
        self.assertEqual({r['id'] for r in before['resources']}, {r['id'] for r in after['resources']})
        self.assertEqual(before['relations'], after['relations'])
        for resource in after['resources']:
            if resource.get('observation', {}).get('kind') == 'external-native' and resource['id'] != identifier:
                self.assertIn('package_responsibilities', resource)

    def test_invalid_administrative_metadata_fails_catalog_and_capture_before_queries(self):
        for change in (dict(manager='packages'), dict(disposition='install'), dict(reviewed_at='2026-02-30'),
                       dict(references=['file:///etc/shadow']), dict(references=['https://user:secret@example.org/']),
                       dict(reason=''), dict(extra=True)):
            policy = capture_inventory.policy()
            policy['packages'][0]['lifecycle'].update(change)
            real = catalog.read

            def read(root, name):
                return copy.deepcopy(policy) if name == 'capture-policy' else real(root, name)

            with self.subTest(change=change), patch.object(catalog, 'read', side_effect=read), \
                    patch.object(workstation.subprocess, 'run', side_effect=AssertionError('no query')):
                with self.assertRaises(ValueError):
                    catalog.build()
                with patch.object(capture_inventory.json, 'loads', return_value=policy):
                    with patch.object(workstation, 'inventory', side_effect=AssertionError('no host inventory')):
                        with self.assertRaises(ValueError):
                            capture_inventory.build()

    def test_lifecycle_policy_requires_supported_family_and_unconditional_review(self):
        for change in (dict(kind='manual-source'), dict(installation_reason='User'), dict(pattern='[')):
            policy = capture_inventory.policy()
            policy['packages'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                package_policy.validate(policy)
        for schema in (True, 2, None):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                package_policy.validate(dict(schema=schema, packages=[]))

    def test_classifier_stays_shared_and_published_observations_do_not_gain_desired_fields(self):
        self.assertIs(capture_inventory.classify_package, package_policy.classify_package)
        policy = capture_inventory.policy()
        before = json.dumps(policy, sort_keys=True)
        for name in ('kernel', 'dracut-live'):
            result = capture_inventory.classify_package(name, {}, policy['packages'])
            self.assertEqual(set(result), {'kind', 'reason'})
            self.assertEqual(capture_inventory.classify_package(name, {name: 'explicit'}, policy['packages']),
                             dict(kind='managed', reason='explicit'))
        self.assertEqual(json.dumps(policy, sort_keys=True), before)


if __name__ == '__main__':
    unittest.main()
