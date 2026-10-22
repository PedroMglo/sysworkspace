"""Load only disposable GTK CSS through native providers, without a display."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from workstation_core.paths import safe_path
from workstation_core.sandbox import command as sandbox

TARGETS = {'3.0': '.config/gtk-3.0/dank-colors.css', '4.0': '.config/gtk-4.0/gtk.css'}
PROGRAM = '''import gi,json,sys
gi.require_version("Gtk",sys.argv[1])
from gi.repository import Gtk,GLib
issues=dict(errors=0,warnings=0)
warning_domain=GLib.quark_to_string(Gtk.css_parser_warning_quark() if sys.argv[1]=="4.0" else Gtk.css_provider_error_quark())
deprecated=int(Gtk.CssProviderError.DEPRECATED) if sys.argv[1]=="3.0" else None
def issue(provider,section,error):
    warning=error.domain==warning_domain and (sys.argv[1]=="4.0" or error.code==deprecated)
    issues["warnings" if warning else "errors"]+=1
provider=Gtk.CssProvider()
provider.connect("parsing-error",issue)
try:
    provider.load_from_path(sys.argv[2])
    provider.to_string()
except GLib.Error:
    issues["errors"]+=1
print(json.dumps(dict(gtk_version=sys.argv[1],**issues)))
raise SystemExit(1 if issues["errors"] else 0)
'''


def check(directory, version, *, expect_invalid=False):
    if version not in TARGETS:
        raise ValueError('Only the two reviewed GTK CSS consumers are supported')
    target = TARGETS[version]
    safe_path(directory / 'account', target)
    result = subprocess.run(sandbox(directory) + ['/usr/bin/python3', '-I', '-c', PROGRAM,
        version, '/work/account/' + target], stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=20)
    try:
        if len(result.stdout) > 4096:
            raise ValueError('Oversized response')
        report = json.loads(result.stdout)
        if (not isinstance(report, dict) or set(report) != {'gtk_version', 'errors', 'warnings'}
                or report['gtk_version'] != version
                or any(type(report[k]) is not int or not 0 <= report[k] <= 65535 for k in ('errors', 'warnings'))
                or result.returncode != (1 if report['errors'] else 0)):
            raise ValueError('Unsupported response')
    except (ValueError, TypeError):
        raise ValueError('Isolated GTK CSS provider unavailable or unsupported response') from None
    if bool(report['errors']) != expect_invalid:
        raise ValueError('Isolated GTK CSS load did not match the reviewed expectation: ' + version)
    return dict(report, target=target, expected_invalid=expect_invalid)
