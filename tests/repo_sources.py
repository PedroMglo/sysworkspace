"""Tests address deployment targets; only manifests know their source locations."""
from importlib import import_module
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
source_for = import_module('workstation_core.sources').source_for


def source(target, profile='original'):
    return source_for(ROOT, target, profile)
