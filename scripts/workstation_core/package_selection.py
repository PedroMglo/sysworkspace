"""Exact package scope and explicit version intent, shared by manager and UX.

Captured ``installed`` metadata stays observational. Only ``requirements`` is
an explicit version policy; it never promotes a captured version implicitly.
"""
import re

NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9+_.-]{0,199}')
EVRA = re.compile(r'[0-9]+:[A-Za-z0-9_+.~^]+-[A-Za-z0-9_+.~^]+\.[A-Za-z0-9_]+')


def name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError('Indicar um nome RPM exato, sem opções, caminhos ou padrões')
    return value


def validate_requirements(manifest):
    requirements = manifest.get('requirements', {})
    owned = {p for group in manifest['grupos'].values() for p in group['pacotes']}
    if not isinstance(requirements, dict):
        raise ValueError('requirements tem de ser um objeto')
    for package, requirement in requirements.items():
        name(package)
        if (package not in owned or package in manifest.get('manual_packages', [])
                or not isinstance(requirement, dict)
                or set(requirement) not in ({'version_policy', 'purpose'}, {'version_policy', 'purpose', 'evra'})
                or not isinstance(requirement.get('purpose'), str)
                or not requirement['purpose'].strip() or len(requirement['purpose']) > 500
                or any(ord(c) < 32 for c in requirement['purpose'])):
            raise ValueError('Requisito RPM inválido ou sem gestor declarativo: ' + package)
        policy = requirement.get('version_policy')
        if not ((policy == 'follow-repositories' and 'evra' not in requirement)
                or (policy == 'exact' and isinstance(requirement.get('evra'), str)
                    and EVRA.fullmatch(requirement['evra']))):
            raise ValueError('Política de versão inválida: ' + package)
    return requirements


def exact(manifest, selected):
    if not isinstance(selected, (list, tuple)) or not selected or len(selected) > 64:
        raise ValueError('Selecionar entre 1 e 64 nomes RPM exatos')
    owned = {p: g for g, group in manifest['grupos'].items() for p in group['pacotes']}
    names = list(dict.fromkeys(name(p) for p in selected))
    if any(p not in owned for p in names):
        raise ValueError('Seleção exata exige pacotes declarados; adotar primeiro o requisito')
    if set(names).intersection(manifest.get('manual_packages', [])):
        raise ValueError('A seleção inclui um pacote de gestão manual; usar a receita responsável')
    return names, list(dict.fromkeys(owned[p] for p in names))


def specification(package, requirements, captured, locked):
    requirement = requirements.get(package, {})
    if requirement.get('version_policy') == 'exact':
        return package + '-' + requirement['evra']
    return package + '-' + captured[package] if locked and package in captured else package
