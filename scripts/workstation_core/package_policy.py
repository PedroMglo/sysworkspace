"""Administrative RPM lifecycle decisions, separate from installation evidence."""
import re

from .review_metadata import review_metadata
from .package_metadata import RPM_SNAPSHOT

ORIGIN = 'manifests/capture-policy.json'
DISPOSITIONS = {'base': 'distribution-base', 'installer': 'preserve-observed',
                'external-native': 'preserve-observed'}


def validate(data):
    """Keep classification compatible; lifecycle metadata never adds requirements."""
    if type(data.get('schema')) is not int or data['schema'] != 1:
        raise ValueError('Unsupported capture policy schema')
    if not isinstance(data.get('packages'), list):
        raise ValueError('Invalid package capture policies')
    for decision in data['packages']:
        try:
            re.compile(decision['pattern'])
            policy = decision.get('lifecycle')
            if policy is None:
                continue
            conditional = decision['kind'] == 'external-native'
            reason_supported = (decision.get('installation_reason') == 'External User' if conditional
                                else 'installation_reason' not in decision)
            if (decision['kind'] not in DISPOSITIONS
                    or not reason_supported
                    or set(policy) != {'manager', 'disposition', 'reason', 'references', 'reviewed_at'}
                    or policy['manager'] != 'rpm-dnf'
                    or policy['disposition'] != DISPOSITIONS[decision['kind']]):
                raise ValueError('Invalid observed-package lifecycle policy')
            review_metadata(policy)
        except (KeyError, TypeError, re.error):
            raise ValueError('Invalid package capture policy') from None
    return data


def classify_package(name, declared, decisions, installation_reason=None):
    if name in declared:
        return {'kind': 'managed', 'reason': declared[name]}
    for decision in decisions:
        if (re.fullmatch(decision['pattern'], name)
                and decision.get('installation_reason', installation_reason) == installation_reason):
            return {'kind': decision['kind'], 'reason': decision['reason']}
    return {'kind': 'review', 'reason': 'Origem ou finalidade ainda sem procedimento revisto.'}


def responsibilities(observation, decisions, published=None):
    """Only an explicit, matching review can assign the limited native lifecycle."""
    decision = next((d for d in decisions if re.fullmatch(d['pattern'], observation['name'])), None)
    if (not decision or decision.get('kind') != observation['kind']
            or not decision.get('lifecycle')):
        return None
    condition = decision.get('installation_reason')
    if condition is not None:
        # coverage.json stores the historical class, not its supporting reason.
        # Require the independently parsed RPM snapshot; never infer evidence
        # from the class, an empty result, or one convenient installed version.
        records = published.get('records') if isinstance(published, dict) else None
        if (not isinstance(published, dict) or published.get('snapshot_available') is not True
                or published.get('status') != 'records-published'
                or published.get('source') != RPM_SNAPSHOT
                or not isinstance(published.get('snapshot_sha256'), str)
                or not re.fullmatch('[a-f0-9]{64}', published['snapshot_sha256'])
                or not isinstance(records, list) or not records
                or any(not isinstance(row, dict) or row.get('name') != observation['name']
                       or row.get('installation_reason') != condition
                       or row.get('snapshot_disposition') != observation['kind'] for row in records)):
            return None
    result = dict(lifecycle=dict(decision['lifecycle'], authority=ORIGIN,
                    scope='Administrative package transactions; not file configuration or boot policy'),
                desired_installation='not-declared', observed_versions='not-installation-requirements',
                historical_origin='not-established-by-policy', configuration_ownership='not-assigned',
                effective_state='not-verified',
                scope='Declared administrative decision over a dated package observation; no host query or adoption')
    if condition is not None:
        result['published_condition'] = dict(source=published['source'], snapshot_sha256=published['snapshot_sha256'],
            snapshot_date=None, installation_reason=condition, matching_records=len(records),
            scope='All published versions agree; no current presence, historical installer or reinstall intent inferred')
    return result
