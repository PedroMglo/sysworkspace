"""Small explicit dispatch for read-only domain checks; no apply or plugin loading."""
from . import network_checks, nvidia_power, repository_policy, sysctl_checks


def definitions(root, manifest):
    return ([dict(domain='networking', **row) for row in network_checks.definitions(root, manifest)]
            + sysctl_checks.definitions(root, manifest) + nvidia_power.definitions(root, manifest)
            + repository_policy.definitions(root, manifest))


def observe(resource, root):
    if resource['verifier'] == 'dnf-repository-option':
        return repository_policy.observe(resource, root)
    if resource['verifier'] == 'sysctl-scalar':
        return sysctl_checks.observe(resource, root)
    if resource['verifier'] == 'nvidia-s0ix':
        return nvidia_power.observe(resource, root)
    if resource['verifier'] in ('routing', 'zone', 'socket', 'resolved-llmnr'):
        return network_checks.observe(resource, root)
    return dict(status='unknown', current=None, reason='No supported read-only verifier for this resource')
