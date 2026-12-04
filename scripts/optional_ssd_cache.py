#!/usr/bin/env python3
"""Inspect or relocate known essential cache links; never follow their targets."""
import argparse
import os
from pathlib import Path

LINKS = {
    '.npm/_npx': '/mnt/sdisk-ssd-ext/Tesy/cache/npm-npx',
    '.npm/_cacache': '/mnt/sdisk-ssd-ext/Tesy/cache/npm-content',
    '.cache/pip': '/mnt/sdisk-ssd-ext/Tesy/cache/pip',
    '.cache/uv': '/mnt/sdisk-ssd-ext/Tesy/cache/uv',
    '.cache/vscode-cpptools': '/mnt/sdisk-ssd-ext/Tesy/cache/vscode-cpptools',
    # Token and hub metadata only; models stay in project/AI-Local bulk storage.
    '.cache/huggingface': '/mnt/sdisk-ssd-ext/Tesy/cache/huggingface',
}


def run(home, apply=False):
    problems = []
    for relative, expected in LINKS.items():
        path = home / relative
        # Refuse redirection of the parent, even if the link itself matches.
        if path.parent.is_symlink() or not path.parent.is_dir():
            problems.append(f'{relative}: parent unavailable or symlink')
        elif path.is_symlink():
            target = os.readlink(path)
            problems.append(f'{relative}: symlink -> {target}')
            if apply and target == expected:
                backup = path.with_name(path.name + '.external-ssd-link')
                if os.path.lexists(backup):
                    raise RuntimeError(f'backup already exists: {backup}')
                path.rename(backup)
                try:
                    path.mkdir(mode=0o700)
                except BaseException:
                    backup.rename(path)
                    raise
        elif not path.is_dir() and os.path.lexists(path):
            problems.append(f'{relative}: not a directory')
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='preserve known links and create local directories')
    args = parser.parse_args()
    for problem in run(Path.home(), args.apply):
        print(problem)
    remaining = run(Path.home()) if args.apply else run(Path.home())
    return bool(remaining)


if __name__ == '__main__':
    raise SystemExit(main())
