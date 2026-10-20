"""Small explicit dispatch for read-only domain checks; no apply or plugin loading."""
from . import network_checks, sysctl_checks


def definitions(root, manifest):
    return [dict(domain='networking', **row) for row in network_checks.definitions(root, manifest)] + sysctl_checks.definitions(root, manifest)


def observe(resource, root):
    if resource['verifier'] == 'sysctl-scalar':
        return sysctl_checks.observe(resource, root)
    if resource['verifier'] in ('routing', 'zone', 'socket'):
        return network_checks.observe(resource, root)
    return dict(status='unknown', current=None, reason='No supported read-only verifier for this resource')
