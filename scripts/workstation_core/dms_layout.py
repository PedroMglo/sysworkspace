"""Manage DMS's two persistent xray inputs without freezing generated geometry.

The reviewed source is also the initial fallback for an absent Lua module. Only
the xray booleans are reconciled/captured afterwards; DMS regenerates layer targets.
No Lua is evaluated. Unrecognized generator syntax requires explicit review.
"""
import re
from . import dms_layout_geometry as geometry

INPUT_FIELDS = ('xray', 'bar_xray')
HEADER = geometry.HEADER
LAYER = re.compile(r'hl\.layer_rule\(\{\n\tmatch = \{ namespace = "\^dms:(\.\*|bar|dankisland|frame)\$" \},\n'
                   r'\txray = true,\n\}\)')
BAR_OFF = '-- bar-xray off'
# DMS 2.1 always emits this island rule after the geometry; it is generator output.
ISLAND_NO_ANIM = ('-- Hand-written or migrated hyprland.lua often lacks this; tweened island lifts misplace the drag pointer.\n'
                  'hl.layer_rule({ match = { namespace = "^dms:dankisland$" }, no_anim = true })\n')


def parse(text):
    prefix = geometry.prefix(text)
    if text[len(prefix):].startswith('\n' + ISLAND_NO_ANIM):
        prefix += '\n' + ISLAND_NO_ANIM
    rest, layers, bar_off = text[len(prefix):].strip(), [], False
    while rest:
        rule = LAYER.match(rest)
        if rule:
            layers.append(rule.group(1))
            rest = rest[rule.end():].strip()
        elif rest == BAR_OFF and not bar_off:
            bar_off, rest = True, ''
        else:
            raise ValueError('Unsupported DMS layout rules; no content was reconciled')
    if len(layers) != len(set(layers)) or (bar_off and any(name != '.*' for name in layers)):
        raise ValueError('Ambiguous DMS layout xray state')
    if not bar_off and 'bar' not in layers:
        raise ValueError('Incomplete DMS layout bar state')
    return dict(prefix=prefix, layers=layers,
                state=dict(xray='.*' in layers, bar_xray=not bar_off))


def tail(preferences, bar_layers):
    layers = (['.*'] if preferences['xray'] else []) + (bar_layers if preferences['bar_xray'] else [])
    blocks = [f'hl.layer_rule({{\n\tmatch = {{ namespace = "^dms:{name}$" }},\n\txray = true,\n}})'
              for name in layers]
    if not preferences['bar_xray']:
        blocks.append(BAR_OFF)
    return '\n' + '\n\n'.join(blocks) + '\n'


def with_state(parsed, preferences):
    bar_layers = [name for name in parsed['layers'] if name != '.*'] or ['bar']
    return parsed['prefix'] + tail(preferences, bar_layers)


def merge(current, settings):
    desired = parse(settings)
    if current is None:
        return settings
    existing = parse(current)
    if existing['state'] == desired['state']:
        return current
    # Existing geometry and existing bar targets survive. Enabling from off uses
    # the always-present bar as input fallback, then DMS must regenerate targets.
    return with_state(existing, desired['state'])


def capture(current, settings):
    observed, desired = parse(current), parse(settings)
    if observed['state'] == desired['state']:
        return settings
    # Keep the reviewed initial fallback; never adopt observed radius/gaps or
    # runtime frame/island namespaces as desired persistent configuration.
    return with_state(desired, observed['state'])
