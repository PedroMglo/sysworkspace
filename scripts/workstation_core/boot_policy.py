"""Read selected boot metadata without executing boot tools or retaining identities."""
import datetime as dt
import os
from pathlib import Path
import re
import shlex
import stat

from .paths import safe_path

MAX_BYTES = 64 * 1024
MAX_ENTRIES = 128
FLAGS = {'quiet', 'rhgb', 'nowatchdog'}
BOOLEAN_OPTIONS = {'systemd.ssh_auto', 'systemd.zram'}
VALUES = {
    'systemd.ssh_auto': {'0', '1', 'yes', 'no', 'true', 'false', 'on', 'off'},
    'systemd.zram': {'0', '1'},
    **{key: {'0', '1'} for key in ('selinux', 'enforcing', 'audit', 'psi')},
    **{key: {'0', '1', 'Y', 'N', 'y', 'n'} for key in ('nvidia_drm.modeset', 'nvidia_drm.fbdev')},
    'mitigations': {'off', 'auto', 'auto,nosmt'},
    'lockdown': {'none', 'integrity', 'confidentiality'},
    'iommu': {'off', 'force', 'soft', 'pt'},
    'amd_iommu': {'on', 'off', 'force_enable', 'force_isolation'},
    'intel_iommu': {'on', 'off'},
    'mem_sleep_default': {'s2idle', 'deep', 'shallow'},
}
MODULE_KEYS = {'rd.driver.blacklist', 'modprobe.blacklist', 'module_blacklist'}
MODULES = {'nouveau', 'nova_core', 'nvidia', 'nvidia_drm', 'nvidia_modeset', 'nvidia_uvm'}
FILES = {'runtime': '/proc/cmdline', 'kernel-install-admin': '/etc/kernel/cmdline',
         'kernel-install-vendor': '/usr/lib/kernel/cmdline', 'grub-defaults': '/etc/default/grub'}
BLS = '/boot/loader/entries'


def read(path):
    safe_path(Path('/'), str(path.absolute()).lstrip('/'))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('Not regular metadata')
        value = stream.read(MAX_BYTES + 1)
    if len(value) > MAX_BYTES:
        raise ValueError('Boot metadata size limit exceeded')
    return value.decode('utf-8')


def arguments(text):
    if len(text.encode()) > MAX_BYTES or '$' in text or '`' in text:
        raise ValueError('Unsupported command-line expression or size')
    result, omitted, unsupported = {}, 0, set()
    for token in shlex.split(text, comments=False):
        key, separator, value = token.partition('=')
        if key in FLAGS | BOOLEAN_OPTIONS and not separator:
            value = True
        elif separator and value in VALUES.get(key, set()):
            pass
        elif key in MODULE_KEYS and separator and value and set(value.split(',')) <= MODULES:
            pass
        else:
            omitted += 1
            if key in FLAGS or key in VALUES or key in MODULE_KEYS:
                unsupported.add(key)
            continue
        result.setdefault(key, []).append(value)
    return dict(selected_arguments=result, omitted_arguments=omitted, unsupported_value_options=sorted(unsupported),
                semantics='Token occurrences only; duplicates are not resolved into effective kernel policy')


def grub_defaults(text):
    variables, bls_flags = {}, []
    for physical in text.splitlines():
        match = re.fullmatch(r'\s*(?:export\s+)?(GRUB_CMDLINE_LINUX(?:_DEFAULT)?|GRUB_ENABLE_BLSCFG)\s*=\s*(.*)', physical)
        if not match:
            continue
        name, literal = match.groups()
        if '$' in literal or '`' in literal:
            raise ValueError('Shell expansion is not evaluated')
        tokens = shlex.split(literal, comments=True)
        if len(tokens) != 1:
            raise ValueError('Unsupported GRUB assignment')
        if name == 'GRUB_ENABLE_BLSCFG':
            if tokens[0] not in ('true', 'false'):
                raise ValueError('Unsupported BLS flag')
            bls_flags.append(tokens[0] == 'true')
        else:
            variables.setdefault(name, []).append(arguments(tokens[0]))
    return dict(variables=variables, bls_flag_occurrences=bls_flags,
                note='Literal assignments only; no shell execution, precedence or active bootloader inferred')


def source(root, path, parser):
    try:
        target = safe_path(root, path.lstrip('/'))
        value = parser(read(target))
        return dict(path=path, available=True, exists=True, data=value)
    except FileNotFoundError:
        return dict(path=path, available=True, exists=False, data=None)
    except (OSError, ValueError):
        return dict(path=path, available=False, exists=None, data=None,
                    reason='Metadata unreadable, external, oversized or unsupported; no raw error retained')


def bls_entries(root):
    try:
        directory = safe_path(root, BLS.lstrip('/') + '/boundary').parent
        entries = []
        for path in directory.iterdir():
            if len(entries) >= MAX_ENTRIES:
                raise ValueError('BLS directory limit exceeded')
            entries.append(path)
    except FileNotFoundError:
        return dict(path=BLS, available=True, exists=False, complete=True, entries=[])
    except (OSError, ValueError):
        return dict(path=BLS, available=False, exists=None, complete=False, entries=None)
    result = []
    for path in sorted(p for p in entries if p.suffix == '.conf'):
        try:
            text = read(path)
            options = [arguments(match[1]) for line in text.splitlines()
                       if (match := re.fullmatch(r'\s*options\s+(.*)', line))]
            result.append(dict(available=True, options=options,
                kernel_path_recorded=any(re.match(r'^\s*linux\s+\S', line) for line in text.splitlines()),
                initrd_records=sum(bool(re.match(r'^\s*initrd\s+\S', line)) for line in text.splitlines())))
        except (OSError, ValueError):
            result.append(dict(available=False, options=None))
    return dict(path=BLS, available=True, exists=True, complete=all(r['available'] for r in result), entries=result,
                note='Anonymous Type 1 metadata only; entry names, titles, image paths and device identities omitted')


def collect(root=Path('/')):
    sources = {name: source(root, path, grub_defaults if name == 'grub-defaults' else arguments)
               for name, path in FILES.items()}
    sources['bls-entries'] = bls_entries(root)
    try:
        efi_path = safe_path(root, 'sys/firmware/efi/boundary').parent
        efi = dict(available=True, present=stat.S_ISDIR(efi_path.lstat().st_mode))
    except FileNotFoundError:
        efi = dict(available=True, present=False)
    except (OSError, ValueError):
        efi = dict(available=False, present=None)
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
        classification='OBSERVED', desired_state_declared=False, efi=efi, sources=sources,
        complete_in_supported_scope=bool(efi['available'] and sources['runtime']['exists'] and
            all(s['available'] and s.get('complete', True) for s in sources.values())),
        limitations=['Allowlisted literal boot metadata only; missing/unavailable is never proof of absent boot configuration.',
            'Runtime, kernel-install inputs, GRUB defaults and BLS entries have separate consumers; no precedence or selected entry inferred.',
            'EFI presence does not establish Secure Boot, bootloader identity or firmware boot order.',
            'No boot tools, sudo, image reads, private identifiers, desired adoption or host changes. Type 2 UKIs and embedded arguments not inspected.'])

# Fedora x86_64 Type 1 BLS / ESP file presence for emergency triage. This is
# deliberately narrower than a bootloader validator: no root, mounts, firmware
# queries, image contents, chroot or repairs. Explicitly selected mounted roots
# are required; even an apparently valid file set is not proof of bootability.
EFI_FILES = ('EFI/fedora/shimx64.efi', 'EFI/fedora/grubx64.efi', 'EFI/BOOT/BOOTX64.EFI')
ABSENT_IMAGES = {'missing', 'empty'}


def recovery_directory(root):
    root = Path(root).absolute()
    if root == Path('/'):
        raise ValueError('Select the actual /boot or ESP directory, not /')
    directory = safe_path(root, 'boundary').parent
    if not stat.S_ISDIR(directory.lstat().st_mode):
        raise ValueError('Not a directory')
    return directory


def image_presence(root, relative):
    # A BLS linux/initrd path is relative to the boot filesystem, even if it
    # begins with '/'. Reject expressions, traversal and links, never open it.
    if not re.fullmatch(r'/?[A-Za-z0-9._+/-]+', relative) or relative.startswith('//'):
        return 'unknown'
    try:
        target = safe_path(root, relative.removeprefix('/'))
        info = target.lstat()
        if not stat.S_ISREG(info.st_mode):
            return 'unknown'
        return 'present' if info.st_size else 'empty'
    except FileNotFoundError:
        return 'missing'
    except (OSError, ValueError):
        return 'unknown'


def recovery_entries(root):
    try:
        directory = safe_path(root, 'loader/entries/boundary').parent
        paths = []
        for path in directory.iterdir():
            if len(paths) >= MAX_ENTRIES:
                raise ValueError('BLS directory limit exceeded')
            paths.append(path)
    except FileNotFoundError:
        return dict(state='missing', entries=[], distinct_complete_kernels=0)
    except (OSError, ValueError):
        return dict(state='unknown', entries=[], distinct_complete_kernels=None)
    rows, kernels = [], set()
    for path in sorted(p for p in paths if p.suffix == '.conf'):
        try:
            text = read(path)
            linux, initrd = [], []
            for line in text.splitlines():
                fields = line.strip().split(maxsplit=1)
                if len(fields) == 2 and fields[0] in ('linux', 'initrd'):
                    (linux if fields[0] == 'linux' else initrd).append(fields[1])
            if len(linux) != 1 or not initrd:
                rows.append(dict(state='unknown', kernel='unknown', initrd=[]))
                continue
            kernel = image_presence(root, linux[0])
            images = []
            for value in initrd:
                parts = value.rsplit(maxsplit=1)
                if len(parts) == 2 and parts[1] == '$tuned_initrd':
                    # Fedora's TuneD kernel-install hook appends a GRUB variable.
                    # Keep the literal image evidence and leave the variable unresolved.
                    images.extend((image_presence(root, parts[0]), 'unknown'))
                else:
                    images.append(image_presence(root, value))
            states = [kernel, *images]
            state = ('unknown' if 'unknown' in states else 'attention'
                     if any(value != 'present' for value in states) else 'files-present')
            if state == 'files-present':
                kernels.add(Path(linux[0].removeprefix('/')).as_posix())
            rows.append(dict(state=state, kernel=kernel, initrd=images))
        except (OSError, ValueError):
            rows.append(dict(state='unknown', kernel='unknown', initrd=[]))
    state = ('missing' if not rows else 'unknown' if any(r['state'] == 'unknown' for r in rows)
             else 'attention' if any(r['state'] == 'attention' for r in rows) else 'files-present')
    return dict(state=state, entries=rows, distinct_complete_kernels=len(kernels))


def collect_recovery(boot_root, esp_root=None):
    try:
        boot = recovery_entries(recovery_directory(boot_root))
    except (OSError, ValueError):
        boot = dict(state='unknown', entries=[], distinct_complete_kernels=None)
    efi = dict(state='unknown', shim='unknown', grub='unknown', fallback='unknown')
    if esp_root is not None:
        try:
            root = recovery_directory(esp_root)
            shim, grub, fallback = [image_presence(root, name) for name in EFI_FILES]
            state = ('unknown' if 'unknown' in (shim, grub) else 'attention'
                     if (shim, grub) != ('present', 'present') else 'files-present')
            efi = dict(state=state, shim=shim, grub=grub, fallback=fallback)
        except (OSError, ValueError):
            pass
    findings = []
    if boot['state'] == 'missing' or any(
        ABSENT_IMAGES.intersection([row['kernel'], *row['initrd']]) for row in boot['entries']
    ):
        findings.append('BLS/kernel/initrd missing or empty at supplied boot path')
    if boot['state'] != 'unknown' and boot['distinct_complete_kernels'] < 2:
        findings.append('Fewer than two distinct kernel file sets observed; previous boot not established')
    if ABSENT_IMAGES.intersection((efi['shim'], efi['grub'])):
        findings.append('Expected Fedora x86_64 EFI files missing or empty at supplied ESP path')
    unknown = boot['state'] == 'unknown' or 'unknown' in (efi['state'], efi['fallback'])
    verdict = 'attention' if findings else 'incomplete' if unknown else 'files-present'
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                classification='OBSERVED', scope='Fedora x86_64, Type 1 BLS and selected ESP paths',
                boot=boot, esp=efi, findings=findings, complete_in_supported_scope=not unknown,
                verdict=verdict, bootability='not-assessed',
                limitations=['Verify the correct filesystems are mounted read-only before interpreting missing files.',
                             'No firmware boot order, Secure Boot trust, image integrity, root filesystem, UKI or executable validation.',
                             'Presence is not a last-known-good kernel, independent backup or proof of recovery.',
                             'No mounts, sudo, writes, chroot or repair; never run destructive boot tools from this report alone.'])
