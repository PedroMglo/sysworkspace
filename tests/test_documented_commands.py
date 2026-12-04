import contextlib
import io
from pathlib import Path
import re
import shlex
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import workstation  # noqa: E402

# Dated evidence keeps the commands that existed when it was written.
HISTORICAL = ('docs/reviews/', 'docs/reports/', 'docs/AUDIT-', 'docs/prompts/', 'archive/')
COMMAND = re.compile(r'\s*(?:\./)?sysworkspace\s+(.*)')


def documented_commands():
    for path in sorted(ROOT.glob('**/*.md')):
        relative = path.relative_to(ROOT).as_posix()
        if relative.startswith(('local/', 'vendor/', 'graphify-out/', '.')) or relative.startswith(HISTORICAL):
            continue
        block, pending = False, ''
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if line.lstrip().startswith('```'):
                block, pending = not block, ''
                continue
            if not block:
                continue
            line = pending + ' ' + line.strip() if pending else line
            if line.rstrip().endswith('\\'):
                pending = line.rstrip()[:-1]
                continue
            pending = ''
            match = COMMAND.match(line)
            if not match:
                continue
            text = re.split(r'\s#|\||&&|>', match.group(1))[0]
            try:
                yield f'{relative}:{number}', shlex.split(text)
            except ValueError:
                continue


class DocumentedCommandTests(unittest.TestCase):
    def test_documented_cli_commands_parse(self):
        parser = workstation.build_parser()
        commands = list(documented_commands())
        self.assertGreater(len(commands), 100)
        failures = []
        for where, argv in commands:
            stderr = io.StringIO()
            try:
                with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                    parser.parse_args(argv)
            except SystemExit as error:
                if error.code:
                    failures.append(f'{where}: sysworkspace {shlex.join(argv)} -> {stderr.getvalue().strip().splitlines()[-1]}')
        self.assertEqual(failures, [])

    def test_history_accepts_documented_execute_flag(self):
        args = workstation.build_parser().parse_args(['history', '--layer', 'home', '--execute'])
        self.assertTrue(args.execute)


if __name__ == '__main__':
    unittest.main()
