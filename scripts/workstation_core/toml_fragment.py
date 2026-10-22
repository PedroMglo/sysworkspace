"""Partial TOML preferences using TOML Kit; no application or filesystem IO."""
from collections.abc import Mapping
import copy
import math
import tomllib

LIMIT = 2 * 1024 * 1024
MISSING = object()


def parse(text):
    if not isinstance(text, str) or len(text.encode('utf-8')) > LIMIT:
        raise ValueError('TOML configuration exceeds the supported size')
    try:
        import tomlkit
    except ImportError:
        raise ValueError('Partial TOML management requires TOML Kit; install the declared management runtime') from None
    try:
        values = tomllib.loads(text)
        document = tomlkit.parse(text)
    except (ValueError, TypeError, tomlkit.exceptions.TOMLKitError):
        raise ValueError('Unsupported or invalid TOML configuration; contents omitted') from None
    return tomlkit, document, values


def leaves(value, prefix=()):
    for key, item in value.items():
        path = (*prefix, key)
        if isinstance(item, Mapping):
            yield from leaves(item, path)
        else:
            yield path, item


def initial_paths(paths):
    if not isinstance(paths, list) or len(paths) > 64:
        raise ValueError('Invalid initial TOML paths')
    result = []
    for path in paths:
        if (not isinstance(path, list) or not 1 <= len(path) <= 16
                or any(not isinstance(key, str) or not key or len(key) > 128
                       or any(ord(c) < 32 for c in key) for key in path)):
            raise ValueError('Initial TOML paths must contain literal nonempty key segments')
        value = tuple(path)
        if any(value[:len(previous)] == previous or previous[:len(value)] == value for previous in result):
            raise ValueError('Duplicate or overlapping initial TOML paths')
        result.append(value)
    return set(result)


def lookup(value, path):
    for key in path:
        if not isinstance(value, Mapping) or key not in value:
            return MISSING
        value = value[key]
    return value


def selection(source, initial=()):
    library, document, values = parse(source)
    paths = initial_paths(list(initial))
    fields = dict(leaves(values))
    if not paths <= fields.keys():
        raise ValueError('Missing initial TOML metadata in the reviewed fragment')
    selected = {path: value for path, value in fields.items() if path not in paths}
    if not fields:
        raise ValueError('TOML fragment needs reviewed preferences or initial metadata')
    return library, document, values, selected


def parent(document, path, library):
    for key in path[:-1]:
        if key not in document:
            document[key] = library.table()
        if not isinstance(document[key], Mapping):
            raise ValueError('TOML table conflicts with the reviewed preference path')
        document = document[key]
    return document


def equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(equal(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and math.isnan(left):
        return math.isnan(right)
    return left == right


def merge(current, source, initial=()):
    library, _, _, selected = selection(source, initial)
    if current is None:
        return source
    _, document, values = parse(current)
    changed = False
    expected = copy.deepcopy(values)
    for path, value in selected.items():
        before = lookup(values, path)
        if isinstance(before, Mapping):
            raise ValueError('TOML table cannot be replaced by a selected preference value')
        if before is not MISSING and equal(before, value):
            continue
        parent(document, path, library)[path[-1]] = value
        cursor = expected
        for key in path[:-1]:
            if key not in cursor:
                cursor[key] = {}
            if not isinstance(cursor[key], dict):
                raise ValueError('TOML table conflicts with the reviewed preference path')
            cursor = cursor[key]
        cursor[path[-1]] = copy.deepcopy(value)
        changed = True
    if not changed:
        return current
    result = library.dumps(document)
    if not equal(parse(result)[2], expected):
        raise ValueError('TOML merge changed values outside the reviewed preferences')
    return result


def capture(current, source, initial=()):
    library, document, _, selected = selection(source, initial)
    values = parse(current)[2]
    for path, original in selected.items():
        value = lookup(values, path)
        container = parent(document, path, library)
        if value is MISSING:
            del container[path[-1]]
        elif type(value) is not type(original):
            raise ValueError('Captured TOML preference type differs from the reviewed fragment')
        elif not equal(value, original):
            container[path[-1]] = value
    result = library.dumps(document)
    selection(result, initial)
    return result
