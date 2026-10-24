"""Explicit file-only groups, without changing legacy activation semantics."""


def validate_groups(groups):
    for spec in groups.values():
        if 'activation' in spec and (spec['activation'] != 'deferred'
                or spec.get('default') is not False
                or set(spec) - {'default', 'description', 'activation'}):
            raise ValueError('Deferred system groups must be opt-in and contain no actions or probes')


def deferred_selection(groups, names):
    selected = {name: groups[name] for name in names}
    validate_groups(selected)
    deferred = [name for name, spec in selected.items() if spec.get('activation') == 'deferred']
    if deferred and (len(names) != 1 or len(deferred) != 1):
        raise ValueError('A deferred system group must be selected alone')
    return bool(deferred)
