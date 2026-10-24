"""Manual application contracts and delegation; no installation or native reads."""
import json
from pathlib import Path, PurePosixPath
import re
from datetime import date
from urllib.parse import urlsplit

from .sources import regular_source
from .paths import safe_path


def installer_path(root, relative):
    if not isinstance(relative, str) or not relative.endswith('.py'):
        raise ValueError('Invalid manual installer')
    path = safe_path(root, relative)
    if path.relative_to(root).parts[0] != 'scripts' or path.is_symlink() or not path.is_file():
        raise ValueError('Manual installer must be reviewed regular code under scripts')
    return path


def contract(root, recipe):
    if not isinstance(recipe, dict):
        raise ValueError('Invalid manual application recipe')
    spec = recipe.get('install', {})
    if isinstance(spec, dict) and spec.get('mode') == 'rpm-artifact-review':
        return rpm_contract(root, recipe)
    if isinstance(spec, dict) and spec.get('mode') == 'archive-artifact-review':
        return archive_contract(root, recipe)
    if isinstance(spec, dict) and spec.get('mode') == 'file-artifact-review':
        return file_contract(root, recipe)
    if not isinstance(spec, dict) or spec.get('mode') != 'versioned-user-prefix':
        return None
    version, prefix = recipe.get('version'), spec.get('prefix')
    if not isinstance(version, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.+_-]{0,127}', version):
        raise ValueError('Invalid manual application version')
    if not isinstance(prefix, str):
        raise ValueError('Invalid manual application prefix')
    parts = PurePosixPath(prefix).parts
    if (len(parts) != 4 or parts[:2] != ('.local', 'opt') or parts[-1] != version
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', parts[2]) or '/'.join(parts) != prefix):
        raise ValueError('Manual prefix must be an exact versioned account path')
    installer, launcher = spec.get('installer'), spec.get('launcher')
    installer_path(root, installer)
    if launcher != '.local/bin/' + parts[2]:
        raise ValueError('Manual launcher must have the declared application name')
    digest = recipe.get('artifact', {}).get('sha256')
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('Manual artifact needs a pinned SHA-256')
    commit = recipe.get('source', {}).get('commit')
    if commit is not None and (not isinstance(commit, str) or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', commit)):
        raise ValueError('Invalid manual source commit reference')
    return dict(mode=spec['mode'], application=parts[2], version=version, prefix=prefix,
                installer=installer, launcher=launcher, artifact_sha256=digest,
                source_commit=commit, source_registration='pending' if commit is None else 'commit-referenced',
                scope='Manual artifact preparation; not active version, signature verification or source rebuild proof')


def artifact_contract(root, recipe, *, mode, extra, max_size):
    """Validate public pinned candidates without giving them deployment authority."""
    fields = {'schema', 'application', 'version', 'artifact', 'reviewed_at', 'procedure', 'install', 'limitations'}
    if extra is not None:
        fields.add(extra)
    if (set(recipe) != fields or type(recipe['schema']) is not int or recipe['schema'] != 1
            or recipe['install'] != {'mode': mode}):
        raise ValueError('Invalid artifact recipe')
    for key in ('application', 'version'):
        if not isinstance(recipe[key], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,127}', recipe[key]):
            raise ValueError('Invalid artifact identity')
    reviewed = recipe['reviewed_at']
    if not isinstance(reviewed, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', reviewed):
        raise ValueError('Invalid artifact review date')
    date.fromisoformat(reviewed)
    artifact = recipe['artifact']
    if not isinstance(artifact, dict) or set(artifact) != {'url', 'sha256', 'size', 'checksum_source'}:
        raise ValueError('Invalid artifact fields')
    for key in ('url', 'checksum_source'):
        value = artifact[key]
        if not isinstance(value, str) or len(value) > 2048 or any(c.isspace() for c in value):
            raise ValueError('Invalid public artifact reference')
        url = urlsplit(value)
        if url.scheme != 'https' or not url.hostname or url.username is not None or url.password is not None:
            raise ValueError('Artifact references must be public HTTPS')
    if (not isinstance(artifact['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', artifact['sha256'])
            or type(artifact['size']) is not int or not 1 <= artifact['size'] <= max_size):
        raise ValueError('Invalid artifact digest or size')
    procedure = regular_source(root, recipe['procedure'])
    if procedure.suffix != '.md' or not isinstance(recipe['limitations'], list) or not recipe['limitations']:
        raise ValueError('Artifact needs a reviewed procedure and limitations')
    if any(not isinstance(value, str) or not value.strip() or len(value) > 2048 for value in recipe['limitations']):
        raise ValueError('Invalid artifact limitations')
    return dict(mode=mode, application=recipe['application'], version=recipe['version'],
                artifact_sha256=artifact['sha256'], artifact_size=artifact['size'],
                artifact_url=artifact['url'], procedure=recipe['procedure'])


def rpm_contract(root, recipe):
    """An exact reviewed RPM candidate is never an installation declaration."""
    result = artifact_contract(root, recipe, mode='rpm-artifact-review', extra='rpm', max_size=512 * 1024 * 1024)
    rpm = recipe['rpm']
    if (not isinstance(rpm, dict) or set(rpm) != {'name', 'evra'}
            or not isinstance(rpm['name'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,127}', rpm['name'])
            or not isinstance(rpm['evra'], str) or not re.fullmatch(r'\d+:[A-Za-z0-9][A-Za-z0-9.+~_-]{0,255}\.(?:x86_64|aarch64|noarch)', rpm['evra'])):
        raise ValueError('Invalid RPM package identity')
    return dict(result, package=rpm['name'], evra=rpm['evra'],
                scope='Read-only RPM candidate review; not installation history, installed bytes, signature or rebuild proof')


def archive_contract(root, recipe):
    """Only an exact regular member may be read; archives are never installed."""
    result = artifact_contract(root, recipe, mode='archive-artifact-review', extra='archive', max_size=2 * 1024**3)
    archive = recipe['archive']
    if (not isinstance(archive, dict) or set(archive) != {'format', 'member'}
            or archive['format'] not in ('tar.zst', 'tar.gz')):
        raise ValueError('Only reviewed tar.zst or tar.gz artifacts are supported')
    member = archive['member']
    if not isinstance(member, dict) or set(member) != {'path', 'size', 'sha256'}:
        raise ValueError('Invalid archive member')
    path = member['path']
    if (not isinstance(path, str) or len(path) > 256 or path.startswith('/')
            or any(not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9._+-]*', part) for part in path.split('/'))
            or type(member['size']) is not int or not 1 <= member['size'] <= 128 * 1024**2
            or not isinstance(member['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', member['sha256'])):
        raise ValueError('Archive needs one canonical pinned regular member')
    return dict(result, archive_format=archive['format'], member_path=path,
                member_size=member['size'], member_sha256=member['sha256'],
                scope='Read-only archive candidate and one member; not whole-bundle deployment, signature or historical installation proof')


def file_contract(root, recipe):
    """Opaque pinned bytes, without parsing, launching or installing a program."""
    result = artifact_contract(root, recipe, mode='file-artifact-review', extra=None, max_size=512 * 1024**2)
    return dict(result, scope='Read-only full-file fingerprint; not executable validity, signature, installation or historical origin proof')


def registered_recipe(root, reference):
    """Standalone reviewers may only open one recipe owned by its registered app."""
    manifest = safe_path(root, 'manifests/applications.json')
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError('Application registration must be a regular manifest')
    applications = json.loads(manifest.read_text())['applications']
    owners = [app['id'] for app in applications if reference in app.get('provenance', [])]
    if len(owners) != 1:
        raise ValueError('Artifact review requires one registered application recipe')
    recipe = json.loads(regular_source(root, reference).read_text())
    if not isinstance(recipe, dict) or recipe.get('application') != owners[0]:
        raise ValueError('Artifact recipe does not match its registered owner')
    return recipe


def project_rpm_candidates(resources, relations):
    for resource in list(resources.values()):
        spec = resource.get('manual_installation', {})
        if spec.get('mode') != 'rpm-artifact-review':
            continue
        target = next((resources[key] for key in ('package:' + spec['package'], 'observed-package:' + spec['package'])
                       if key in resources), None)
        if target is None:
            continue
        target.setdefault('manual_artifact_candidates', []).append(dict(
            resource=resource['id'], source=resource['source'], procedure=spec['procedure'],
            evra=spec['evra'], sha256=spec['artifact_sha256'], scope=spec['scope']))
        relations.append(dict(source=resource['id'], target=target['id'], relation='manual-artifact-candidate',
                              confidence='confirmed', effective=False, scope='reviewed-candidate-only',
                              evidence=resource['source']))


def command(root, applications, args):
    apps = [app for app in applications if app['id'] == args.application]
    if len(apps) != 1:
        raise ValueError('Unknown application')
    candidates = [(reference, value) for reference in apps[0].get('provenance', [])
                  if (value := contract(root, json.loads(regular_source(root, reference).read_text()))) is not None]
    if len(candidates) != 1 or candidates[0][1]['application'] != args.application:
        raise ValueError('Application needs exactly one matching reviewed preparation contract')
    reference, spec = candidates[0]
    reviewers = {'rpm-artifact-review': ('review_rpm_artifact.py', '--rpm'),
                 'archive-artifact-review': ('review_archive_artifact.py', '--artifact'),
                 'file-artifact-review': ('review_file_artifact.py', '--artifact')}
    if spec['mode'] in reviewers:
        if args.write:
            raise ValueError('Artifact review never installs or publishes files; --write is unavailable')
        if args.target_home != Path.home():
            raise ValueError('Artifact review has no target HOME')
        script, flag = reviewers[spec['mode']]
        return ['/usr/bin/python3', '-I', str(installer_path(root, 'scripts/' + script)),
                '--recipe', reference, flag, str(args.rpm.absolute())]
    result = ['/usr/bin/python3', '-I', str(root / spec['installer']), '--rpm',
              str(args.rpm.absolute()), '--target-home', str(args.target_home.absolute())]
    return result + (['--apply'] if args.write else [])
