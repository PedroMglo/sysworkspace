"""Reuse the pinned Bubblewrap prerequisite; only the guarded guest installs it."""
from pathlib import Path
import sys

import vm_firewall_packages
import vm_guest_packages as bundle

NAMES = ('bubblewrap',)
JOURNAL = Path('/var/lib/sysworkspace-rebuild/ssh-generator-packages.json')
CACHE = 'firewall'  # Same public pinned artifact, not a second source of truth.
STAGING = 'ssh-generator-rpms'
records = bundle.records
inventory = bundle.inventory
expected = bundle.expected
artifact_identity = bundle.artifact_identity
protect = bundle.protect
unchanged_base = bundle.unchanged_base


def packages(root):
    return [row for row in vm_firewall_packages.packages(root) if row['name'] in NAMES]


def prepare(root, cache, download=False):
    return bundle.prepare(sys.modules[__name__], root, cache, download)


def checkpoint(run_id, values):
    return bundle.checkpoint(sys.modules[__name__], run_id, values)


def save(data):
    return bundle.save(sys.modules[__name__], data)


def install(run_id):
    return bundle.install(sys.modules[__name__], run_id)


def rollback(run_id):
    return bundle.rollback(sys.modules[__name__], run_id)
