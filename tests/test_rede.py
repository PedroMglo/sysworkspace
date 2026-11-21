"""Testes do comando `rede` com um sistema simulado (nenhum comando real é executado,
exceto no teste do netmap-dump, que só lê estado)."""
from repo_sources import source as repo_source
import copy
import datetime
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True  # o rede não tem .py: não deixar __pycache__ em home/.local/bin

ROOT = Path(__file__).resolve().parents[1]
REDE = repo_source('.local/bin/rede')
NETMAP_DUMP = ROOT / "domains/networking/files/usr/local/sbin/netmap-dump"
ROUTING = ROOT / "domains/networking/files/usr/local/sbin/proton-tailscale-routing"


def load_rede():
    loader = importlib.machinery.SourceFileLoader("rede_under_test", str(REDE))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def cp(out="", rc=0, err=""):
    return subprocess.CompletedProcess([], rc, out, err)


# ---------------------------------------------------------------- sistema simulado (saudável)
ADDRS = [
    {"ifname": "lo", "operstate": "UNKNOWN", "addr_info": [{"family": "inet", "local": "127.0.0.1", "prefixlen": 8}]},
    {"ifname": "wlp1s0", "operstate": "UP", "addr_info": [{"family": "inet", "local": "192.168.1.10", "prefixlen": 24}]},
    {"ifname": "proton0", "operstate": "UNKNOWN", "addr_info": [{"family": "inet", "local": "10.2.0.2", "prefixlen": 32}]},
    {"ifname": "pvpnksintrf1", "operstate": "UNKNOWN", "addr_info": [{"family": "inet", "local": "100.85.0.1", "prefixlen": 24}]},
    {"ifname": "tailscale0", "operstate": "UNKNOWN", "addr_info": [{"family": "inet", "local": "100.64.0.5", "prefixlen": 32}]},
]

RULES4_TEXT = """0:\tfrom all lookup local
5190:\tfrom all fwmark 0x80000/0xff0000 lookup main suppress_prefixlength 0
5200:\tfrom all fwmark 0x80000/0xff0000 lookup 245447468
5210:\tfrom all fwmark 0x80000/0xff0000 lookup main
5250:\tfrom all fwmark 0x80000/0xff0000 unreachable
5270:\tfrom all lookup 52
32764:\tfrom all lookup main suppress_prefixlength 0 proto static
32765:\tnot from all fwmark 0xea13b2c lookup 245447468 proto static
32766:\tfrom all lookup main
32767:\tfrom all lookup default"""

RULES4 = [
    {"priority": 0, "src": "all", "table": "local"},
    {"priority": 5190, "src": "all", "fwmark": "0x80000", "fwmask": "0xff0000", "table": "main", "suppress_prefixlen": 0},
    {"priority": 5200, "src": "all", "fwmark": "0x80000", "fwmask": "0xff0000", "table": "245447468"},
    {"priority": 5210, "src": "all", "fwmark": "0x80000", "fwmask": "0xff0000", "table": "main"},
    {"priority": 5250, "src": "all", "fwmark": "0x80000", "fwmask": "0xff0000", "action": "unreachable"},
    {"priority": 5270, "src": "all", "table": "52"},
    {"priority": 32764, "src": "all", "table": "main", "suppress_prefixlen": 0, "protocol": "static"},
    {"priority": 32765, "not": None, "src": "all", "fwmark": "0xea13b2c", "table": "245447468", "protocol": "static"},
    {"priority": 32766, "src": "all", "table": "main"},
    {"priority": 32767, "src": "all", "table": "default"},
]

RULES6_TEXT = """0:\tfrom all lookup local
5270:\tfrom all lookup 52
32766:\tfrom all lookup main"""
RULES6 = [{"priority": 0, "src": "all", "table": "local"}, {"priority": 5270, "src": "all", "table": "52"},
          {"priority": 32766, "src": "all", "table": "main"}]


def route(dest, dev):
    return json.dumps([{"dst": dest, "dev": dev, "flags": [], "cache": []}])


FW_ZONE = """FedoraWorkstation (default, active)
  target: default
  icmp-block-inversion: no
  interfaces: proton0 pvpnksintrf1 wlp1s0
  sources: 
  services: dhcpv6-client
  ports: 1025-65535/tcp 1025-65535/udp
  protocols: 
  forward: yes
  masquerade: no
  forward-ports: 
  source-ports: 
  icmp-blocks: 
  rich rules: 
\trule family="ipv4" port port="8767" protocol="tcp" reject
\trule family="ipv4" source address="192.168.1.0/24" service name="ssh" accept
"""
TS_ZONE = """tailscale (active)
  target: default
  interfaces: tailscale0
  sources: 
  services: ssh
  ports: 
  rich rules: 
"""

NFT = """table inet firewalld {
\tset allowlist {
\t\ttype ipv4_addr
\t\telements = { 192.0.2.1, 192.0.2.2 }
\t}
\tset seen {
\t\ttype ipv4_addr
\t\tflags dynamic,timeout
\t\telements = { 198.51.100.7 expires 59s }
\t}
\tchain filter_INPUT_ZONES {
\t\tiifname "proton0" goto filter_IN_FedoraWorkstation # handle 20
\t\tiifname "wlp1s0" goto filter_IN_FedoraWorkstation # handle 21
\t}
\tchain filter_IN_FedoraWorkstation {
\t\ttcp dport 22 counter packets 10 bytes 600 accept # handle 30
\t\tip saddr @allowlist accept # handle 31
\t}
}
table ip nat {
\tchain POSTROUTING {
\t\toifname "br-0123456789ab" masquerade # handle 4
\t}
}
"""

SS = """tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=1,fd=3))
tcp LISTEN 0 128 [::]:22 [::]:* users:(("sshd",pid=1,fd=4))
tcp LISTEN 0 128 *:8767 *:* users:(("python3",pid=2,fd=3))
tcp LISTEN 0 128 127.0.0.1:631 0.0.0.0:* users:(("cupsd",pid=3,fd=3))
"""


def healthy():
    """Respostas de um sistema saudável: VPN ligada, kill switch avançado, Tailscale integrada."""
    return {
        "ip -j addr": cp(json.dumps(ADDRS)),
        "ip -4 rule": cp(RULES4_TEXT),
        "ip -j -4 rule": cp(json.dumps(RULES4)),
        "ip -6 rule": cp(RULES6_TEXT),
        "ip -j -6 rule": cp(json.dumps(RULES6)),
        "ip -4 route show table main": cp("default via 100.85.0.1 dev pvpnksintrf1 proto static metric 98\n"
                                          "default via 192.168.1.1 dev wlp1s0 proto dhcp metric 100"),
        "ip -4 route show table 245447468": cp("default dev proton0 proto static metric 50"),
        "ip -4 route show table 52": cp("100.100.100.100 dev tailscale0"),
        "ip -6 route show table main": cp("default via fdeb::1 dev pvpnksintrf1 metric 95"),
        "ip -j -4 route get 1.1.1.1": cp(route("1.1.1.1", "proton0")),
        "ip -j -6 route get 2606:4700:4700::1111": cp(route("2606:4700:4700::1111", "proton0")),
        "ip -j -4 route get 1.1.1.1 mark 0x80000": cp(route("1.1.1.1", "proton0")),
        "ip -j -6 route get 2606:4700:4700::1111 mark 0x80000": cp(route("2606:4700:4700::1111", "pvpnksintrf1")),
        "nmcli -t -f NAME,TYPE,DEVICE con show --active": cp(
            "ProtonVPN PT#1:vpn:wlp1s0\npvpn-killswitch-perm:dummy:pvpnksintrf1\nCasa:802-11-wireless:wlp1s0\nproton0:tun:proton0"),
        "nmcli -t -f NAME,TYPE con show": cp("Casa:802-11-wireless\nTrabalho:802-11-wireless\nproton0:tun"),
        "nmcli -g ipv4.dns con show ProtonVPN PT#1": cp("10.2.0.1"),
        "resolvectl status --json=short": cp(json.dumps([
            {"dnssec": "no", "scopes": []},
            {"ifname": "proton0", "defaultRoute": True, "servers": [{"addressString": "10.2.0.1"}],
             "searchDomains": [{"name": ".", "routeOnly": True}]},
            {"ifname": "tailscale0", "defaultRoute": False, "servers": [{"addressString": "100.100.100.100"}],
             "searchDomains": [{"name": "exemplo.ts.net", "routeOnly": False}]
             + [{"name": f"{i}.100.in-addr.arpa", "routeOnly": True} for i in range(64, 128)]},
            {"ifname": "wlp1s0", "defaultRoute": False, "servers": [{"addressString": "192.168.1.1"}], "searchDomains": []},
        ])),
        "tailscale status --json": cp(json.dumps({
            "BackendState": "Running", "Self": {"HostName": "pc", "TailscaleIPs": ["100.64.0.5"], "Online": True, "Relay": "mad"},
            "Peer": {"k": {"HostName": "telemovel", "OS": "android", "Online": False, "TailscaleIPs": ["100.64.0.6"]}},
            "CurrentTailnet": {"Name": "exemplo"}, "MagicDNSSuffix": "exemplo.ts.net"})),
        "tailscale debug prefs": cp(json.dumps({"WantRunning": True, "CorpDNS": True, "RouteAll": False, "RunSSH": True})),
        "firewall-cmd --get-default-zone": cp("FedoraWorkstation"),
        "firewall-cmd --get-active-zones": cp("FedoraWorkstation (default)\n  interfaces: proton0 pvpnksintrf1 wlp1s0\n"
                                              "tailscale\n  interfaces: tailscale0"),
        "firewall-cmd --zone=FedoraWorkstation --list-all": cp(FW_ZONE),
        "firewall-cmd --zone=tailscale --list-all": cp(TS_ZONE),
        "firewall-cmd --info-service=ssh": cp("ssh\n  ports: 22/tcp\n  protocols: "),
        "firewall-cmd --info-service=dhcpv6-client": cp("dhcpv6-client\n  ports: 546/udp"),
        "firewall-cmd --list-all-policies": cp("allow-host-ipv6 (active)\n  priority: -15000\n  target: CONTINUE"),
        "firewall-cmd --direct --get-all-rules": cp(""),
        "ss -H -ltn sport = :9090": cp("LISTEN 0 4096 127.0.0.1:9090 0.0.0.0:*\nLISTEN 0 4096 [::1]:9090 [::]:*"),
        "notify-send": cp(),
        "systemctl is-active *": cp("active"),
    }


class FakeSystem:
    """_exec simulado: respostas por comando exato; o resto usa `default` (por omissão: não instalado)."""

    def __init__(self, responses=None, default=None):
        self.responses = responses if responses is not None else healthy()
        self.default = default
        self.calls = []

    def __call__(self, cmd, timeout):
        key = " ".join(cmd)
        self.calls.append(cmd)
        if key.startswith("systemctl is-active "):
            r = self.responses.get(key, self.responses.get("systemctl is-active *", self.default))
        elif key.startswith("notify-send"):
            r = self.responses.get("notify-send", cp())
        else:
            r = self.responses.get(key, self.default)
        if r is None:
            raise FileNotFoundError(cmd[0])
        if callable(r):
            return r(cmd, timeout)
        if isinstance(r, BaseException):
            raise r
        return r


class RedeCase(unittest.TestCase):
    def setUp(self):
        self.rede = load_rede()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.rede.NETMAP = t / "netmap"
        self.rede.PROTON_SETTINGS = t / "settings.json"
        self.rede.PROTON_SETTINGS.write_text(json.dumps({"killswitch": 2, "ipv6": True}))
        self.rede.DOCS = t / "docs"
        self.rede.HIST = t / "docs/historico"
        self.rede.STATE = t / "state"
        self.rede.is_physical = lambda dev: bool(dev) and dev.startswith(("wl", "en", "eth"))
        self.fake = FakeSystem()
        self.rede._exec = self.fake
        self.write_netmap()

    def write_netmap(self, nft=NFT, ss=SS, rc=None, age_s=5, status=True, err=None):
        nm = self.rede.NETMAP
        nm.mkdir(exist_ok=True)
        (nm / "nft.txt").write_text(nft)
        (nm / "ss.txt").write_text(ss)
        for name, text in (err or {}).items():
            (nm / f"{name}.err").write_text(text)
        when = datetime.datetime.now().astimezone() - datetime.timedelta(seconds=age_s)
        if status:
            rcs = {"nft.txt": 0, "ss.txt": 0, **(rc or {})}
            (nm / "status.json").write_text(json.dumps(
                {"timestamp": when.isoformat(), "sources": {k: {"rc": v, "ms": 3} for k, v in rcs.items()}}))
        elif (nm / "status.json").exists():
            (nm / "status.json").unlink()

    def collect(self):
        return self.rede.collect(refresh=False)

    def check(self, d, key):
        found = [c for c in d["checks"] if c["key"] == key]
        self.assertEqual(len(found), 1, key)
        return found[0]


# ---------------------------------------------------------------- execução
class ExecTests(RedeCase):
    def test_sh_classifies_failures(self):
        def timeout(cmd, t):
            raise subprocess.TimeoutExpired(cmd, t)
        self.fake.responses.update({
            "a": cp("x"), "b": cp("", 1, "boom"), "c": cp("", 1, "Error: Operation not permitted"),
            "d": timeout, "e": PermissionError(),
        })
        r = self.rede
        self.assertTrue(r.sh("a", "a").ok)
        self.assertIn("código 1", r.sh("b", "b").why)
        self.assertIn("sem permissão", r.sh("c", "c").why)
        self.assertIn("sem resposta", r.sh("d", "d").why)
        self.assertIn("sem permissão", r.sh("e", "e").why)
        self.assertIn("não instalado", r.sh("z", "zzz").why)
        self.assertEqual(set(r.SOURCES), {"a", "b", "c", "d", "e", "z"})

    def test_sh_json_rejects_invalid_and_empty(self):
        self.fake.responses.update({"bad": cp("{x"), "empty": cp("")})
        for k in ("bad", "empty"):
            data, r = self.rede.sh_json(k, k)
            self.assertIsNone(data)
            self.assertIn("JSON inválido", r.why)

    def test_missing_routing_table_is_valid_empty(self):
        self.fake.responses["ip -4 route show table 52"] = cp("", 2, "Error: ipv4: FIB table does not exist.")
        d = self.collect()
        self.assertEqual(d["routes"]["52 (Tailscale)"], "")
        self.assertTrue(d["sources"]["ip -4 route table 52"].ok)


# ---------------------------------------------------------------- falhas de recolha nunca dão ✅
class UnknownTests(RedeCase):
    CORE = ("firewalld", "proton", "egress4", "killswitch", "ipv6", "dns", "tailscale", "integration", "cockpit", "ports", "nft")

    def assert_all_unknown(self, d):
        levels = {c["key"]: c["level"] for c in d["checks"]}
        for key in self.CORE:
            self.assertEqual(levels.get(key), "unknown", f"{key}: {levels.get(key)}")
        self.assertNotIn("ok", levels.values())
        for md in (False, True):
            for full in (False, True):
                self.rede.render(d, md=md, full=full)

    def test_nothing_installed(self):
        self.fake.responses = {}
        self.rede.PROTON_SETTINGS.unlink()
        self.write_netmap(status=False)
        self.assert_all_unknown(self.collect())

    def test_everything_denied(self):
        self.fake.responses = {}
        self.fake.default = cp("", 1, "Permission denied")
        self.rede.PROTON_SETTINGS.write_text("{inválido")
        self.write_netmap(rc={"nft.txt": 1, "ss.txt": 1})
        d = self.collect()
        self.assert_all_unknown(d)
        self.assertIn("sem permissão", d["sources"]["resolvectl"].why)

    def test_invalid_json_everywhere(self):
        self.fake.responses = {k: cp("not json" if "json" in k or "-j" in k else v.stdout) for k, v in healthy().items()
                               if isinstance(v, subprocess.CompletedProcess)}
        d = self.collect()
        for key in ("egress4", "ipv6", "dns", "integration", "tailscale"):
            self.assertEqual(self.check(d, key)["level"], "unknown", key)

    def test_healthy_system_is_all_ok(self):
        d = self.collect()
        levels = {c["key"]: c["level"] for c in d["checks"]}
        for key in ("firewalld", "proton", "egress4", "killswitch", "ipv6", "dns", "tailscale", "integration", "cockpit"):
            self.assertEqual(levels[key], "ok", f"{key}: {self.check(d, key)['detail']}")
        self.assertEqual(levels["ports"], "info")
        self.assertNotIn("nft", levels)
        self.assertEqual([], [s for s in d["sources"].values() if not s.ok])


# ---------------------------------------------------------------- netmap
class NetmapTests(RedeCase):
    def nft_why(self):
        return self.collect()["sources"]["root: nft.txt"].why

    def test_fresh(self):
        self.assertEqual(self.nft_why(), "")

    def test_root_command_failed(self):
        self.write_netmap(nft="Error: blah", rc={"nft.txt": 1}, err={"nft.txt": "netlink: Error: cache initialization failed\n"})
        why = self.nft_why()
        self.assertIn("código 1", why)
        self.assertIn("cache initialization failed", why)
        self.assertFalse(self.collect()["nft"]["available"])

    def test_stale(self):
        self.write_netmap(age_s=3600)
        self.assertIn("antigos", self.nft_why())

    def test_old_netmap_dump_without_status(self):
        self.write_netmap(status=False)
        self.assertIn("status.json", self.nft_why())

    def test_never_ran(self):
        import shutil
        shutil.rmtree(self.rede.NETMAP)
        self.assertIn("nunca correu", self.nft_why())

    def test_invalid_status(self):
        (self.rede.NETMAP / "status.json").write_text("{")
        self.assertIn("inválido", self.nft_why())


# ---------------------------------------------------------------- integração Proton + Tailscale
class IntegrationTests(RedeCase):
    def probs(self, rules):
        return self.rede.validate_integration(rules)

    def test_constants_match_routing_script(self):
        script = ROUTING.read_text()
        self.assertEqual(re.search(r"^TAILSCALE_MARK=(\S+)", script, re.M).group(1), self.rede.TS_MARK)
        self.assertEqual(re.search(r"^PROTON_TABLE=(\S+)", script, re.M).group(1), self.rede.PROTON_TABLE)
        for exp in self.rede.INTEGRATION_RULES:
            table = "main" if exp["table"] == "main" else '"$PROTON_TABLE"'
            pat = rf'rule add priority {exp["priority"]} fwmark "\$TAILSCALE_MARK" \\\s*lookup {re.escape(table)}'
            if "suppress_prefixlen" in exp:
                pat += rf' suppress_prefixlength {exp["suppress_prefixlen"]}'
            self.assertRegex(script, pat)

    def test_correct_rules(self):
        self.assertEqual(self.probs(RULES4), [])

    def test_wrong_table_mark_or_selector(self):
        for i, change in ((2, {"table": "main"}), (1, {"fwmark": "0x40000"}), (2, {"fwmask": "0xffffffff"}),
                          (1, {"suppress_prefixlen": None}), (2, {"src": "10.0.0.0", "srclen": 8}), (2, {"iif": "wlp1s0"})):
            rules = copy.deepcopy(RULES4)
            rules[i].update(change)
            rules[i] = {k: v for k, v in rules[i].items() if v is not None}
            self.assertTrue(self.probs(rules), change)

    def test_missing_and_duplicate(self):
        self.assertIn("falta a regra 5190", self.probs([r for r in RULES4 if r["priority"] != 5190]))
        dup = RULES4 + [dict(RULES4[2])]
        self.assertTrue(any("duplicada" in p for p in self.probs(dup)))

    def test_earlier_rule_conflicts(self):
        catch_all = RULES4 + [{"priority": 5100, "src": "all", "table": "main"}]
        self.assertTrue(any("5100" in p for p in self.probs(catch_all)))
        same_mark = RULES4 + [{"priority": 100, "src": "all", "fwmark": "0x80000", "fwmask": "0xff0000", "table": "7"}]
        self.assertTrue(any("100 " in p for p in self.probs(same_mark)))
        other_mark = RULES4 + [{"priority": 100, "src": "all", "fwmark": "0x1", "fwmask": "0xff", "table": "7"}]
        self.assertEqual(self.probs(other_mark), [])
        negated = RULES4 + [{"priority": 100, "not": None, "src": "all", "fwmark": "0x80000", "fwmask": "0xff0000", "table": "7"}]
        self.assertEqual(self.probs(negated), [])

    def test_wrong_rule_is_not_ok(self):
        rules = copy.deepcopy(RULES4)
        rules[2]["table"] = "main"
        self.fake.responses["ip -j -4 rule"] = cp(json.dumps(rules))
        self.assertEqual(self.check(self.collect(), "integration")["level"], "warn")

    def test_rules_between_owned_priorities_can_shadow_the_proton_lookup(self):
        for priority in (5191, 5195, 5199):
            with self.subTest(priority=priority):
                rules = RULES4 + [{"priority": priority, "src": "all", "table": "main",
                                   "fwmark": "0x80000", "fwmask": "0xff0000"}]
                self.assertTrue(any(str(priority) in problem for problem in self.probs(rules)))
        unrelated = RULES4 + [{"priority": 5195, "src": "all", "table": "7", "fwmark": "0x1", "fwmask": "0xff"}]
        self.assertEqual(self.probs(unrelated), [])
        later = RULES4 + [{"priority": 5201, "src": "all", "table": "main"}]
        self.assertEqual(self.probs(later), [])

    def test_priority_zero_is_only_exempt_for_the_standard_local_lookup(self):
        for rule in ({"priority": 0, "src": "all", "table": "main"},
                     {"priority": 0, "src": "all", "table": "local", "goto": 32766},
                     {"priority": 0, "src": "all", "action": "blackhole"}):
            with self.subTest(rule=rule):
                self.assertTrue(self.probs([*RULES4, rule]))
        rules = copy.deepcopy(RULES4)
        rules[0]['protocol'] = 'kernel'
        self.assertEqual(self.probs(rules), [])

    def test_marked_traffic_leaking_is_bad(self):
        self.fake.responses["ip -j -4 route get 1.1.1.1 mark 0x80000"] = cp(route("1.1.1.1", "wlp1s0"))
        self.assertEqual(self.check(self.collect(), "integration")["level"], "bad")

    def test_marked_probe_unavailable_is_unknown(self):
        del self.fake.responses["ip -j -6 route get 2606:4700:4700::1111 mark 0x80000"]
        self.assertEqual(self.check(self.collect(), "integration")["level"], "unknown")


# ---------------------------------------------------------------- saída testada (ip route get)
class EgressTests(RedeCase):
    def test_ipv4_leak(self):
        self.fake.responses["ip -j -4 route get 1.1.1.1"] = cp(route("1.1.1.1", "wlp1s0"))
        d = self.collect()
        self.assertEqual(self.check(d, "egress4")["level"], "bad")
        self.assertEqual(self.check(d, "proton")["level"], "warn")

    def test_ipv6_unreachable_is_ok(self):
        self.fake.responses["ip -j -6 route get 2606:4700:4700::1111"] = cp("", 2, "RTNETLINK answers: Network is unreachable")
        c = self.check(self.collect(), "ipv6")
        self.assertEqual(c["level"], "ok")
        self.assertIn("bloqueado", c["detail"])

    def test_ipv6_leak(self):
        self.fake.responses["ip -j -6 route get 2606:4700:4700::1111"] = cp(route("2606:4700:4700::1111", "wlp1s0"))
        self.assertEqual(self.check(self.collect(), "ipv6")["level"], "bad")

    def test_vpn_down_killswitch_blocks(self):
        self.fake.responses["ip -j -4 route get 1.1.1.1"] = cp(route("1.1.1.1", "pvpnksintrf1"))
        d = self.collect()
        self.assertEqual(self.check(d, "egress4")["level"], "ok")
        self.assertEqual(self.check(d, "proton")["level"], "warn")

    def test_root_domain_overrides_physical_default_route_for_generic_names(self):
        j = json.loads(healthy()["resolvectl status --json=short"].stdout)
        j[3]["defaultRoute"] = True
        self.fake.responses["resolvectl status --json=short"] = cp(json.dumps(j))
        data = self.collect()
        self.assertEqual(self.check(data, "dns")["level"], "ok")
        self.assertEqual([x['dev'] for x in self.rede.generic_dns_links(data['dns'])], ['proton0'])
        self.assertIn('sem queries', self.check(data, 'dns')['detail'])

    def test_equal_root_domains_select_all_matching_links(self):
        j = json.loads(healthy()["resolvectl status --json=short"].stdout)
        j[3]['searchDomains'] = [{'name': '.', 'routeOnly': True}]
        self.fake.responses['resolvectl status --json=short'] = cp(json.dumps(j))
        data = self.collect()
        self.assertEqual(self.check(data, 'dns')['level'], 'bad')
        self.assertEqual({x['dev'] for x in self.rede.generic_dns_links(data['dns'])}, {'proton0', 'wlp1s0'})

    def test_default_routes_apply_when_no_root_domain_is_configured(self):
        j = json.loads(healthy()['resolvectl status --json=short'].stdout)
        j[1]['searchDomains'] = []
        j[3]['defaultRoute'] = True
        self.fake.responses['resolvectl status --json=short'] = cp(json.dumps(j))
        self.assertEqual(self.check(self.collect(), 'dns')['level'], 'bad')

    def test_global_dns_is_fallback_without_root_match_and_not_bound_to_a_link(self):
        j = json.loads(healthy()['resolvectl status --json=short'].stdout)
        j[0]['servers'] = [{'addressString': '192.0.2.53'}]
        self.fake.responses['resolvectl status --json=short'] = cp(json.dumps(j))
        self.assertEqual(self.check(self.collect(), 'dns')['level'], 'ok')
        j[1]['searchDomains'] = []
        self.fake.responses['resolvectl status --json=short'] = cp(json.dumps(j))
        data = self.collect()
        self.assertEqual(self.check(data, 'dns')['level'], 'warn')
        self.assertIn('(global)', {x['dev'] for x in self.rede.generic_dns_links(data['dns'])})

    def test_no_explicit_generic_upstream_does_not_claim_resolution_is_impossible(self):
        j = json.loads(healthy()['resolvectl status --json=short'].stdout)
        j[1]['searchDomains'] = []
        j[1]['defaultRoute'] = False
        self.fake.responses['resolvectl status --json=short'] = cp(json.dumps(j))
        c = self.check(self.collect(), 'dns')
        self.assertEqual(c['level'], 'warn')
        self.assertIn('fallback não determinado', c['detail'])

    def test_malformed_dns_selections_remain_unknown(self):
        for wrong in ([None], [{'ifname': 'PRIVATE', 'servers': ['PRIVATE']}],
                      [{'ifname': 'PRIVATE', 'servers': [{'addressString': 'PRIVATE'}], 'defaultRoute': 'yes'}],
                      [{'servers': False}], [{'servers': [{'addressString': 'PRIVATE'}], 'searchDomains': False}],
                      [{'servers': [{'addressString': 'PRIVATE'}], 'searchDomains': [{'name': 'PRIVATE', 'routeOnly': 'yes'}]}]):
            self.fake.responses['resolvectl status --json=short'] = cp(json.dumps(wrong))
            with self.subTest(data=wrong):
                data = self.collect()
                self.assertEqual(self.check(data, 'dns')['level'], 'unknown')
                self.assertNotIn('PRIVATE', self.check(data, 'dns')['detail'])

    def test_route_results_describe_their_single_destination_scope(self):
        data = self.collect()
        for key in ('egress4', 'ipv6'):
            c = self.check(data, key)
            self.assertNotIn('sem fugas', c['title'])
            self.assertIn('um destino', c['detail'])
            self.assertIn('sem envio de tráfego', c['detail'])

    def test_reverse_dns_zones_summarized(self):
        ts = [link for link in self.collect()["dns"] if link["dev"] == "tailscale0"][0]
        self.assertEqual(ts["domains"], "exemplo.ts.net (+64 zonas reversas)")

    def test_cockpit_exposed(self):
        self.fake.responses["ss -H -ltn sport = :9090"] = cp("LISTEN 0 4096 *:9090 *:*")
        self.assertEqual(self.check(self.collect(), "cockpit")["level"], "bad")


# ---------------------------------------------------------------- portas (inferência firewalld)
class PortsTests(RedeCase):
    def verdict(self, zone, proto, port, fam, svc=None):
        return self.rede.zone_verdict(zone, proto, port, fam, svc or {})

    def test_target_accept(self):
        self.assertEqual(self.verdict({"target": "ACCEPT"}, "tcp", 8080, "ipv4")[0], "permitido")

    def test_no_rule_is_not_called_blocked(self):
        st, why = self.verdict({"target": "default", "ports": ["22/tcp"]}, "tcp", 8080, "ipv4")
        self.assertEqual(st, "sem regra")

    def test_reject_wins_over_port_range(self):
        zone = {"ports": ["1025-65535/tcp"], "rich rules": ['rule family="ipv4" port port="8767" protocol="tcp" reject']}
        self.assertEqual(self.verdict(zone, "tcp", 8767, "ipv4")[0], "bloqueado")
        self.assertEqual(self.verdict(zone, "tcp", 8767, "ipv6")[0], "permitido")
        self.assertEqual(self.verdict(zone, "udp", 8767, "ipv4")[0], "sem regra")

    def test_rich_accept_with_source_is_limited(self):
        zone = {"rich rules": ['rule family="ipv4" source address="192.168.1.0/24" service name="ssh" accept']}
        self.assertEqual(self.verdict(zone, "tcp", 22, "ipv4", {"ssh": ["22/tcp"]})[0], "limitado")
        self.assertEqual(self.verdict(zone, "tcp", 22, "ipv6", {"ssh": ["22/tcp"]})[0], "sem regra")

    def test_ports_table(self):
        d = self.collect()
        rows = {(x["port"], x["proto"]): x for x in d["ports"]}
        self.assertNotIn((631, "tcp"), rows)  # só localhost
        ssh = rows[(22, "tcp")]
        self.assertEqual(ssh["families"], ["ipv4", "ipv6"])
        self.assertEqual(ssh["addr"], "0.0.0.0, ::")
        self.assertTrue(any("tailscale: serviço ssh" == a for a in ssh["allowed"]))
        self.assertTrue(any(a.startswith("FedoraWorkstation IPv4:") and "algumas origens" in a for a in ssh["allowed"]))
        dual = rows[(8767, "tcp")]
        self.assertTrue(any("FedoraWorkstation IPv4:" in b for b in dual["blocked"]))
        self.assertTrue(any("FedoraWorkstation IPv6: porta" in a for a in dual["allowed"]))

    def test_zone_query_failure_is_unknown_not_open(self):
        self.fake.responses["firewall-cmd --zone=tailscale --list-all"] = cp("", 1, "Authorization failed")
        d = self.collect()
        ssh = [x for x in d["ports"] if x["port"] == 22][0]
        self.assertTrue(any(u.startswith("tailscale") for u in ssh["unknown"]))
        self.assertFalse(any(a.startswith("tailscale") for a in ssh["allowed"]))


# ---------------------------------------------------------------- fingerprint
class FingerprintTests(RedeCase):
    def fp(self, nft=NFT, addrs=None, fedora_ifaces=None, ts_ifaces=None):
        self.write_netmap(nft=nft)
        if addrs is not None:
            self.fake.responses["ip -j addr"] = cp(json.dumps(addrs))
        if fedora_ifaces is not None:
            self.fake.responses["firewall-cmd --zone=FedoraWorkstation --list-all"] = cp(
                FW_ZONE.replace("interfaces: proton0 pvpnksintrf1 wlp1s0", f"interfaces: {fedora_ifaces}"))
        if ts_ifaces is not None:
            self.fake.responses["firewall-cmd --zone=tailscale --list-all"] = cp(
                TS_ZONE.replace("interfaces: tailscale0", f"interfaces: {ts_ifaces}"))
        return self.rede.fingerprint(self.collect())

    def test_allowlist_change_detected(self):
        a, _ = self.fp()
        b, _ = self.fp(NFT.replace("192.0.2.2", "192.0.2.99"))
        self.assertNotEqual(a["nftables"], b["nftables"])

    def test_set_order_counters_handles_ignored(self):
        a, _ = self.fp()
        noisy = (NFT.replace("192.0.2.1, 192.0.2.2", "192.0.2.2, 192.0.2.1")
                 .replace("packets 10 bytes 600", "packets 99 bytes 7000").replace("# handle 30", "# handle 77"))
        b, _ = self.fp(noisy)
        self.assertEqual(a, b)

    def test_rule_starting_with_counter_stays_on_its_own_line(self):
        nft = NFT.replace("\t\tip saddr @allowlist accept # handle 31",
                          "\t\tcounter packets 5 bytes 300 jump ts-input # handle 31")
        a, _ = self.fp(nft)
        self.assertIn("\n\t\tjump ts-input\n", a["nftables"])
        self.assertNotRegex(a["nftables"], r"accept[ \t]*jump ts-input")
        b, _ = self.fp(nft.replace("packets 5 bytes 300", "packets 8 bytes 900"))
        self.assertEqual(a["nftables"], b["nftables"])

    def test_dynamic_set_ignored(self):
        a, _ = self.fp()
        b, _ = self.fp(NFT.replace("198.51.100.7 expires 59s", "203.0.113.5 expires 10s, 203.0.113.6 expires 3s"))
        self.assertEqual(a["nftables"], b["nftables"])

    def test_transient_interfaces_have_own_section(self):
        a, unknown = self.fp()
        self.assertNotIn("proton0", a["nftables"])
        self.assertIn('"<proton>" goto filter_IN_FedoraWorkstation', a["nftables · Proton (túnel ligado)"])
        self.assertIn('"<docker-bridge>"', a["nftables · Docker (redes)"])
        self.assertNotIn("nftables · Proton (túnel ligado)", unknown)

    def test_vpn_disconnected_inherits_previous(self):
        connected, _ = self.fp()
        old = self.rede.fp_text(connected)
        parts, unknown = self.fp(NFT.replace('\t\tiifname "proton0" goto filter_IN_FedoraWorkstation # handle 20\n', ""),
                                 addrs=[a for a in ADDRS if a["ifname"] != "proton0"])
        self.assertIn("nftables · Proton (túnel ligado)", unknown)
        merged = self.rede.merge_fingerprint(parts, unknown, old)
        self.assertEqual(self.rede.fp_text(merged), old)

    def test_vpn_interface_moved_zone_detected(self):
        a, _ = self.fp()
        b, _ = self.fp(NFT.replace('"proton0" goto filter_IN_FedoraWorkstation', '"proton0" goto filter_IN_trusted'))
        self.assertNotEqual(a["nftables · Proton (túnel ligado)"], b["nftables · Proton (túnel ligado)"])
        self.assertEqual(a["nftables"], b["nftables"])

    def test_firewalld_ignores_transient_but_not_physical(self):
        a, _ = self.fp()
        b, _ = self.fp(fedora_ifaces="pvpnksintrf1 wlp1s0")
        self.assertEqual(a["firewalld"], b["firewalld"])
        c, _ = self.fp(fedora_ifaces="proton0 pvpnksintrf1", ts_ifaces="tailscale0 wlp1s0")
        self.assertNotEqual(a["firewalld"], c["firewalld"])

    def test_unavailable_source_is_not_a_change(self):
        a, _ = self.fp()
        old = self.rede.fp_text(a)
        self.write_netmap(rc={"nft.txt": 1, "ss.txt": 1})
        parts, unknown = self.rede.fingerprint(self.collect())
        self.assertIn("nftables", unknown)
        self.assertEqual(self.rede.fp_text(self.rede.merge_fingerprint(parts, unknown, old)), old)


class SnapshotTests(RedeCase):
    def snap(self):
        return self.rede.save_snapshot(self.collect(), quiet=True)

    def test_first_then_unchanged_then_changed(self):
        changed, _diff, had_old, _s = self.snap()
        self.assertTrue(changed)
        self.assertFalse(had_old)
        self.assertEqual(self.snap()[0], False)
        self.write_netmap(nft=NFT.replace("192.0.2.2", "192.0.2.99"))
        changed, diff, had_old, sections = self.snap()
        self.assertTrue(changed and had_old)
        self.assertEqual(sections, ["nftables"])
        self.assertTrue(any("192.0.2.99" in line for line in diff))
        self.assertIn("192.0.2.99", (self.rede.DOCS / "alteracoes.md").read_text())

    def test_source_becoming_available_is_baseline(self):
        self.write_netmap(rc={"nft.txt": 1, "ss.txt": 1})
        self.snap()
        self.write_netmap()
        changed, _diff, had_old, sections = self.snap()
        self.assertTrue(had_old)
        self.assertFalse(changed)
        self.assertEqual(sections, [])
        self.assertIn("referência", (self.rede.DOCS / "alteracoes.md").read_text())
        self.assertEqual(self.snap()[0], False)

    def test_old_format_rebased_silently(self):
        self.rede.STATE.mkdir(parents=True)
        (self.rede.STATE / "fingerprint.txt").write_text("### nftables\nantigo\n")
        changed, diff, had_old, sections = self.snap()
        self.assertFalse(had_old)
        self.assertEqual((diff, sections), ([], []))
        self.assertIn("novo ponto de comparação", (self.rede.DOCS / "alteracoes.md").read_text())


class WatchTests(RedeCase):
    def notifications(self):
        return [c for c in self.fake.calls if c[0] == "notify-send"]

    def test_alert_after_two_bad_runs_once(self):
        self.fake.responses["ip -j -4 route get 1.1.1.1"] = cp(route("1.1.1.1", "wlp1s0"))
        self.rede.cmd_vigiar()
        self.assertEqual(self.notifications(), [])
        self.rede.cmd_vigiar()
        crit = [n for n in self.notifications() if "critical" in n]
        self.assertTrue(any("Rota IPv4 consultada" in n[-1] for n in crit))
        n = len(self.notifications())
        self.rede.cmd_vigiar()
        self.assertEqual(len(self.notifications()), n)
        self.fake.responses["ip -j -4 route get 1.1.1.1"] = cp(route("1.1.1.1", "proton0"))
        self.rede.cmd_vigiar()
        self.assertTrue(any("Rede: resolvido" in n for n in self.notifications()))

    def test_unknown_is_not_critical(self):
        self.fake.responses["resolvectl status --json=short"] = cp("", 1, "Failed to connect to bus")
        self.rede.cmd_vigiar()
        self.rede.cmd_vigiar()
        dns = [n for n in self.notifications() if any("DNS" in x for x in n)]
        self.assertTrue(dns)
        self.assertTrue(all("critical" not in n and "Rede: não foi possível verificar" in n for n in dns))

    def test_config_change_notifies_sections(self):
        self.rede.cmd_vigiar()
        self.write_netmap(nft=NFT.replace("192.0.2.2", "192.0.2.99"))
        self.rede.cmd_vigiar()
        msg = [n for n in self.notifications() if "Configuração de rede alterada" in n]
        self.assertEqual(len(msg), 1)
        self.assertIn("Mudou: nftables", msg[0][-1])


# ---------------------------------------------------------------- netmap-dump
class NetmapDumpTests(unittest.TestCase):
    def test_firewalld_subqueries_propagate_partial_failure(self):
        # Exported shell function replaces the executable: no D-Bus/firewall access.
        fake = r'''firewall-cmd() {
          case "$*" in
            *"$FAIL_QUERY"*) [ -z "$FAIL_QUERY" ] || return 7 ;;
          esac
          case "$*" in
            --get-default-zone) echo public ;;
            --get-active-zones) printf 'public\n  interfaces: eth0\n' ;;
            *) echo fixture ;;
          esac
        }
        export -f firewall-cmd
        exec bash "$1" --firewalld
        '''
        for query in ('', '--get-default-zone', '--get-active-zones',
                      '--zone=public', '--list-all-policies', '--direct'):
            with self.subTest(query=query):
                result = subprocess.run(['bash', '-c', fake, 'fixture', str(NETMAP_DUMP)],
                    env=dict(os.environ, FAIL_QUERY=query), capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, bool(query))
                self.assertIn('direct:', result.stdout)


    def test_static_contract(self):
        txt = NETMAP_DUMP.read_text()
        self.assertNotIn("2>&1", txt)
        self.assertIn("status.json", txt)
        for name in ("nft.txt", "ss.txt"):
            self.assertRegex(txt, rf"(?m)^cap {re.escape(name)}\s", "o rede lê " + name)

    def test_runs_unprivileged_and_reports_status(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "nm"
            subprocess.run(["bash", str(NETMAP_DUMP)], env={**os.environ, "NETMAP_OUT": str(out)},
                           check=True, timeout=120, capture_output=True)
            self.assertEqual(out.stat().st_mode & 0o777, 0o750)
            for entry in out.iterdir():
                self.assertEqual(entry.stat().st_mode & 0o777, 0o640)
            st = json.loads((out / "status.json").read_text())
            datetime.datetime.fromisoformat(st["timestamp"])
            self.assertEqual(set(st["sources"]), {"nft.txt", "nft-tables.txt", "wg.txt", "ss.txt", "firewalld.txt"})
            for name, meta in st["sources"].items():
                self.assertIsInstance(meta["rc"], int)
                self.assertTrue((out / name).exists() and (out / f"{name}.err").exists(), name)
            if os.geteuid() != 0:
                self.assertNotEqual(st["sources"]["nft.txt"]["rc"], 0)  # sem root: falha registada, não dados
            rede = load_rede()
            rede.NETMAP = out
            r = rede.netmap_file(rede.load_netmap(refresh=False), "nft.txt")
            self.assertEqual(r.ok, os.geteuid() == 0)


if __name__ == "__main__":
    unittest.main()
