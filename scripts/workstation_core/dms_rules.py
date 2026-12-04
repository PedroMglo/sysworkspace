"""Project the persistent rules from DMS's generated Lua file, without evaluating Lua.

Only the reviewed DMS-RULE/oneline-call format is supported. An unknown layout
requires review rather than guessing where application-owned content ends.
"""
import re

HEADER = ('-- DMS Window Rules — managed by DankMaterialShell\n'
          '-- Do not edit manually; changes may be overwritten\n')
DUX_HEADER = ('-- DMS Window Rules — managed by Dux Shell\n'
              '-- Do not edit manually; changes may be overwritten\n')
# DMS 2.1 also writes this product name on a fresh account's first session.
DUX_MODULAR_HEADER = ('-- DMS Window Rules — managed by Dux Modular Shell\n'
                      '-- Do not edit manually; changes may be overwritten\n')
HEADERS = (HEADER, DUX_HEADER, DUX_MODULAR_HEADER)
APPLICATION_RULE_IDS = frozenset({'dms-floating-windows'})
MARKER = re.compile(r'^-- DMS-RULE: id=([^\s,]+), name=[^\r\n]*$', re.MULTILINE)
CALL = re.compile(r'^hl\.window_rule\(\{.*\}\)$')


def header(text):
    for value in HEADERS:
        if text.startswith(value):
            return value
    raise ValueError('Unsupported DMS window rules header; review the application format')


def rules(text):
    """Return ordered, unique (id, raw block) pairs from a recognized DMS file."""
    prefix_header = header(text)
    markers = list(MARKER.finditer(text))
    prefix = text[len(prefix_header):markers[0].start() if markers else len(text)]
    if prefix.strip():
        raise ValueError('Unrecognized content before DMS window rules')
    result, seen = [], set()
    for index, match in enumerate(markers):
        identifier = match.group(1)
        if identifier in seen:
            raise ValueError('Duplicate DMS window rule ID')
        seen.add(identifier)
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        block = text[match.start():end].rstrip('\n')
        body = [line.strip() for line in text[match.end():end].splitlines() if line.strip()]
        if not body or any(not CALL.fullmatch(line) for line in body):
            raise ValueError('Unsupported DMS window rule body; no content was reconciled')
        result.append((identifier, block))
    return result


def render(blocks, prefix_header=HEADER):
    if prefix_header not in HEADERS:
        raise ValueError('Unsupported DMS window rules header')
    return prefix_header if not blocks else prefix_header + '\n' + '\n\n'.join(block for _, block in blocks) + '\n'


def capture(text):
    """Keep user rule order and bytes inside each block; exclude reserved outputs."""
    return render([(identifier, block) for identifier, block in rules(text)
                   if identifier not in APPLICATION_RULE_IDS], header(text))


def merge(current, settings):
    """Reconcile user slots while preserving the application's automatic blocks."""
    desired = rules(settings)
    if any(identifier in APPLICATION_RULE_IDS for identifier, _ in desired):
        raise ValueError('Reserved automatic DMS rule cannot be a desired user rule')
    existing = rules(current) if current is not None else []
    users = [(identifier, block) for identifier, block in existing if identifier not in APPLICATION_RULE_IDS]
    if users == desired and current is not None:
        return current
    pending = iter(desired)
    merged = []
    for row in existing:
        if row[0] in APPLICATION_RULE_IDS:
            merged.append(row)
        else:
            replacement = next(pending, None)
            if replacement is not None:
                merged.append(replacement)
    merged.extend(pending)
    return render(merged, header(current) if current is not None else header(settings))
