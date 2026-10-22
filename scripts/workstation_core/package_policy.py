"""Administrative RPM lifecycle decisions, separate from installation evidence."""
import re

from .review_metadata import review_metadata

ORIGIN = 'manifests/capture-policy.json'
DISPOSITIONS = {'base': 'distribution-base', 'installer': 'preserve-observed'}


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
            if (decision['kind'] not in DISPOSITIONS or 'installation_reason' in decision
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


def responsibilities(observation, decisions):
    """Only an explicit, matching review can assign the limited native lifecycle."""
    decision = next((d for d in decisions if re.fullmatch(d['pattern'], observation['name'])), None)
    if (not decision or decision.get('kind') != observation['kind']
            or 'installation_reason' in decision or not decision.get('lifecycle')):
        return None
    return dict(lifecycle=dict(decision['lifecycle'], authority=ORIGIN,
                    scope='Administrative package transactions; not file configuration or boot policy'),
                desired_installation='not-declared', observed_versions='not-installation-requirements',
                historical_origin='not-established-by-policy', configuration_ownership='not-assigned',
                effective_state='not-verified',
                scope='Declared administrative decision over a dated package observation; no host query or adoption')
