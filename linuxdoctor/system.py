"""Knowing which Linux this is, and adapting commands to it.

Detection reads /etc/os-release, or on old systems such as Red Hat / CentOS 6
the files /etc/redhat-release, /etc/alpine-release and so on.

Every command in the knowledge files is written for current systems. This
module changes it for the machine in front of you: yum instead of dnf on
Red Hat 7 and older, service/chkconfig and /var/log/messages on Red Hat 6
(no systemd), iptables instead of firewalld, apk and OpenRC on Alpine, and so on.
"""

import io
import re

FAMILY_NAMES = {
    "debian": "Debian / Ubuntu / Kali / Mint",
    "rhel": "Red Hat / CentOS / Rocky / Alma / Fedora",
    "arch": "Arch / Manjaro",
    "suse": "openSUSE / SUSE",
    "alpine": "Alpine",
    "gentoo": "Gentoo",
    "void": "Void",
    "nixos": "NixOS",
}

# Families whose package commands are written out in the knowledge files.
MAIN_FAMILIES = ("debian", "rhel", "arch", "suse")

# os-release IDs that do not match a distro id or alias directly.
ID_MAP = {
    "redhat": "rhel", "scientific": "centos", "pop": "pop", "linuxmint": "linuxmint",
    "opensuse": "opensuse-leap", "sled": "sles", "raspbian": "raspbian",
    "elementary": "elementary", "zorin": "zorin", "manjaro-arm": "manjaro",
}


def _read(path):
    try:
        with io.open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except (IOError, OSError):
        return None


def parse_os_release(text):
    info = {}
    for line in text.splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            info[k.strip().upper()] = v.strip().strip('"').strip("'")
    return info


class System(object):
    """What we know about one Linux system."""

    def __init__(self, distro=None, version=None, pretty=None, family=None, like=None):
        self.distro = distro            # entry from distros.json, or None
        self.version = version or ""
        self.pretty = pretty or (distro["name"] if distro else "Linux")
        self.like = like or []
        info = {}
        if distro:
            info.update(distro.get("default", {}))
            vinfo = self._version_info(distro, self.version)
            if vinfo:
                info.update(vinfo)
        self.info = info
        self.family = family or (distro["family"] if distro else None)
        self.pm = info.get("pm") or {"debian": "apt", "rhel": "dnf", "arch": "pacman",
                                     "suse": "zypper"}.get(self.family)
        self.init = info.get("init", "systemd")
        self.firewall = info.get("firewall")

    @staticmethod
    def _version_info(distro, version):
        versions = distro.get("versions", {})
        if not version:
            return None
        if version in versions:
            return versions[version]
        major = version.split(".")[0]
        if major in versions:
            return versions[major]
        return None

    @property
    def id(self):
        return self.distro["id"] if self.distro else None

    @property
    def major(self):
        m = re.match(r"(\d+)", self.version)
        return int(m.group(1)) if m else None

    def describe(self):
        parts = [self.pm or "?", {"systemd": "systemd", "sysv": "SysV init (no systemd)",
                                  "openrc": "OpenRC", "runit": "runit"}.get(self.init, self.init)]
        if self.firewall and self.firewall not in ("none", "nixos"):
            parts.append(self.firewall)
        return "%s (%s)" % (self.pretty, ", ".join(parts))


class Distros(object):
    def __init__(self, entries):
        self.entries = entries
        self.by_name = {}
        for d in entries:
            self.by_name[d["id"]] = d
            for a in d.get("aliases", []):
                self.by_name.setdefault(a.lower(), d)
            self.by_name.setdefault(d["name"].lower(), d)

    def find(self, name):
        name = (name or "").strip().lower()
        name = ID_MAP.get(name, name)
        return self.by_name.get(name)

    def from_spec(self, spec):
        """'rhel6', 'centos-7', 'kali', 'ubuntu 22.04' or a family name -> System."""
        spec = spec.strip().lower()
        m = re.match(r"^([a-z][a-z !_-]*?)[ -]?(\d[\d.]*)?$", spec)
        name, version = (m.group(1), m.group(2)) if m else (spec, None)
        d = self.find(name)
        if d is None and name in FAMILY_NAMES:
            d = {"debian": self.find("debian"), "rhel": self.find("rhel"),
                 "arch": self.find("arch"), "suse": self.find("opensuse-leap"),
                 "alpine": self.find("alpine"), "gentoo": self.find("gentoo"),
                 "void": self.find("void"), "nixos": self.find("nixos")}[name]
        if d is None:
            return None
        if version is None and d.get("versions") and not d.get("default"):
            version = sorted(d["versions"], key=lambda v: [int(x) for x in v.split(".")])[-1]
        pretty = d["name"] + (" " + version if version else "")
        return System(d, version, pretty)

    def detect(self, root="/"):
        text = _read(root + "etc/os-release")
        if text:
            info = parse_os_release(text)
            ident = info.get("ID", "").lower()
            like = info.get("ID_LIKE", "").lower().split()
            name = info.get("NAME", "")
            version = info.get("VERSION_ID", "")
            if ident == "centos" and "stream" in name.lower():
                ident = "centos-stream"
            d = self.find(ident)
            family = None
            if d is None:
                for l in like:
                    cand = self.find(l)
                    if cand:
                        family = cand["family"]
                        break
                if family is None:
                    family = {"ubuntu": "debian", "debian": "debian", "rhel": "rhel",
                              "fedora": "rhel", "centos": "rhel", "arch": "arch",
                              "suse": "suse"}.get(like[0] if like else "", None)
            pretty = info.get("PRETTY_NAME") or ("%s %s" % (name, version)).strip()
            return System(d, version, pretty, family=family if d is None else None, like=like)

        # Older Red Hat style systems (RHEL/CentOS 6 and earlier) have no os-release.
        text = _read(root + "etc/redhat-release") or _read(root + "etc/centos-release")
        if text:
            m = re.search(r"release\s+(\d+(?:\.\d+)?)", text)
            version = m.group(1) if m else ""
            low = text.lower()
            ident = ("centos" if "centos" in low else "ol" if "oracle" in low
                     else "fedora" if "fedora" in low else "centos" if "scientific" in low
                     else "rhel")
            return System(self.find(ident), version, text.strip())
        text = _read(root + "etc/alpine-release")
        if text:
            return System(self.find("alpine"), text.strip(), "Alpine Linux " + text.strip())
        if _read(root + "etc/arch-release") is not None:
            return System(self.find("arch"), "", "Arch Linux")
        if _read(root + "etc/gentoo-release"):
            return System(self.find("gentoo"), "", "Gentoo")
        text = _read(root + "etc/debian_version")
        if text:
            return System(self.find("debian"), text.strip(), "Debian " + text.strip())
        return System(None, "", "Unknown Linux")


# ---------------------------------------------------------------------------
# Adapting commands
# ---------------------------------------------------------------------------

SEP = re.compile(r"(\s*(?:&&|\|\||;)\s*)")
SERVICE_PORTS = {"http": "80", "https": "443", "ssh": "22", "mysql": "3306",
                 "postgresql": "5432", "dns": "53", "smtp": "25"}


def _segments(line):
    """Split 'a && b; c' into ['a', ' && ', 'b', '; ', 'c'] (pipes stay inside a segment)."""
    return SEP.split(line)


def _sysv(seg):
    """systemd -> SysV init (Red Hat / CentOS 6)."""
    m = re.match(r"^(\s*\(?)(.*?)(\)?\s*)$", seg, re.S)
    lead, inner, tail = m.group(1), m.group(2), m.group(3)
    if lead.strip() or tail.strip():
        out = _sysv(inner)
        return lead + out + tail if out else ""
    s = seg
    sudo = "sudo " if re.match(r"\s*sudo\s", s) else ""
    body = re.sub(r"^\s*sudo\s+", "", s)
    m = re.match(r"systemctl\s+(?:--now\s+)?enable\s+--now\s+([\w@.{}<>-]+)|systemctl\s+enable\s+--now\s+([\w@.{}<>-]+)", body)
    if m:
        name = (m.group(1) or m.group(2)).replace(".service", "")
        return "%schkconfig %s on && %sservice %s start" % (sudo, name, sudo, name)
    m = re.match(r"systemctl\s+(enable|disable)\s+([\w@.{}<>-]+)", body)
    if m:
        name = m.group(2).replace(".service", "")
        return "%schkconfig %s %s" % (sudo, name, "on" if m.group(1) == "enable" else "off")
    m = re.match(r"systemctl\s+(start|stop|restart|reload|status|is-active)\s+(?:-\S+\s+)*([\w@.{}<>-]+)", body)
    if m:
        action = "status" if m.group(1) == "is-active" else m.group(1)
        return "%sservice %s %s" % (sudo, m.group(2).replace(".service", ""), action)
    if re.match(r"systemctl\s+(--failed|list-units|list-unit-files)", body):
        return "service --status-all; chkconfig --list"
    if re.match(r"systemctl\s+daemon-reload", body):
        return ""
    if re.match(r"systemctl\s+reset-failed", body):
        return ""
    m = re.match(r"systemctl\s+(reboot|poweroff)", body)
    if m:
        return sudo + m.group(1)
    if body.startswith("systemctl edit"):
        return "# no systemd here: edit the service's file in /etc/sysconfig/ or /etc/init.d/"
    m = re.match(r"journalctl\s.*?-u\s+([\w@.{}<>-]+)", body)
    if m:
        return "%sgrep -i %s /var/log/messages | tail -50" % (sudo, m.group(1).replace(".service", ""))
    if body.startswith("journalctl") and "vacuum" in body:
        return "# no journal here: old logs in /var/log are rotated by logrotate (ls -lh /var/log)"
    if body.startswith("journalctl"):
        if "-k" in body.split():
            return "dmesg | tail -50"
        return "%stail -n 100 /var/log/messages" % sudo
    m = re.match(r"timedatectl\s+set-timezone\s+(\S+)", body)
    if m:
        return "%sln -sf /usr/share/zoneinfo/%s /etc/localtime" % (sudo, m.group(1))
    if re.match(r"timedatectl\s+set-ntp", body):
        return "%schkconfig ntpd on && %sservice ntpd start" % (sudo, sudo)
    if re.match(r"timedatectl\s+list-timezones", body):
        return "ls /usr/share/zoneinfo/" + body[len("timedatectl list-timezones"):]
    if body.startswith("timedatectl"):
        return "date; cat /etc/sysconfig/clock"
    m = re.match(r"hostnamectl\s+set-hostname\s+(\S+)", body)
    if m:
        return "%shostname %s   # and set HOSTNAME= in /etc/sysconfig/network" % (sudo, m.group(1))
    if body.startswith("localectl"):
        return "cat /etc/sysconfig/i18n   # edit LANG= there"
    if body.startswith("systemd-analyze"):
        return "# no systemd-analyze here, check /var/log/boot.log"
    if body.startswith("coredumpctl"):
        return "ls -l /var/spool/abrt/ 2>/dev/null   # crash reports from abrt"
    return seg


def _openrc(seg):
    """systemd -> OpenRC (Alpine, Gentoo)."""
    sudo = "sudo " if re.match(r"\s*sudo\s", seg) else ""
    body = re.sub(r"^\s*sudo\s+", "", seg)
    m = re.match(r"systemctl\s+enable\s+--now\s+([\w@.{}<>-]+)", body)
    if m:
        n = m.group(1).replace(".service", "")
        return "%src-update add %s && %src-service %s start" % (sudo, n, sudo, n)
    m = re.match(r"systemctl\s+(enable|disable)\s+([\w@.{}<>-]+)", body)
    if m:
        return "%src-update %s %s" % (sudo, "add" if m.group(1) == "enable" else "del",
                                      m.group(2).replace(".service", ""))
    m = re.match(r"systemctl\s+(start|stop|restart|reload|status)\s+(?:-\S+\s+)*([\w@.{}<>-]+)", body)
    if m:
        return "%src-service %s %s" % (sudo, m.group(2).replace(".service", ""), m.group(1))
    if re.match(r"systemctl\s+(--failed|list-units)", body):
        return "rc-status -a"
    if re.match(r"systemctl\s+(daemon-reload|reset-failed)", body):
        return ""
    if body.startswith("journalctl"):
        return "%stail -n 100 /var/log/messages" % sudo
    return seg


def _runit(seg):
    """systemd -> runit (Void)."""
    sudo = "sudo " if re.match(r"\s*sudo\s", seg) else ""
    body = re.sub(r"^\s*sudo\s+", "", seg)
    m = re.match(r"systemctl\s+enable\s+(?:--now\s+)?([\w@.{}<>-]+)", body)
    if m:
        return "%sln -s /etc/sv/%s /var/service/" % (sudo, m.group(1).replace(".service", ""))
    m = re.match(r"systemctl\s+(start|stop|restart|status)\s+(?:-\S+\s+)*([\w@.{}<>-]+)", body)
    if m:
        verb = {"start": "up", "stop": "down", "restart": "restart", "status": "status"}[m.group(1)]
        return "%ssv %s %s" % (sudo, verb, m.group(2).replace(".service", ""))
    if re.match(r"systemctl\s+(daemon-reload|reset-failed)", body):
        return ""
    return seg


def _iptables(seg):
    """firewalld -> iptables (Red Hat / CentOS 6)."""
    if "firewall-cmd" not in seg:
        return seg
    sudo = "sudo " if "sudo" in seg else ""
    ports = re.findall(r"--add-port=(\d+)/(tcp|udp)", seg)
    for svc in re.findall(r"--add-service=([\w-]+)", seg):
        if svc in SERVICE_PORTS:
            ports.append((SERVICE_PORTS[svc], "tcp"))
    if ports:
        rules = " && ".join("%siptables -I INPUT -p %s --dport %s -j ACCEPT" % (sudo, proto, port)
                            for port, proto in ports)
        return rules + " && %sservice iptables save" % sudo
    if "--reload" in seg:
        return ""
    if "--list" in seg or "--state" in seg:
        return "%siptables -L -n -v" % sudo
    return seg


def _yum(line, system):
    """dnf -> yum (Red Hat / CentOS / Oracle 7 and older, Amazon Linux 2)."""
    line = re.sub(r"\bdnf\s+config-manager\s+--set-enabled\s+(\S+)", r"yum-config-manager --enable \1", line)
    line = re.sub(r"\bdnf\s+config-manager\s+--set-disabled\s+(\S+)", r"yum-config-manager --disable \1", line)
    line = re.sub(r"\bdnf\s+upgrade(\s+--refresh)?", "yum update", line)
    line = re.sub(r"\bdnf\s+needs-restarting", "needs-restarting", line)
    line = re.sub(r"\bdnf\s+system-upgrade\b.*", "# major upgrades on this version use the 'leapp' tool", line)
    line = re.sub(r"\bdnf\s+module\b.*", "# 'dnf module' does not exist before version 8", line)
    line = re.sub(r"\bdnf\b", "yum", line)
    line = line.replace("dnf-plugins-core", "yum-utils")
    return line


def _rhel_repos(line, system):
    """EPEL, CRB and PowerTools differ between Red Hat itself, its rebuilds and versions."""
    major = system.major or 0
    is_rhel = system.id == "rhel"
    if "epel-release" in line:
        if system.id == "fedora":
            return re.sub(r"sudo\s+(dnf|yum)\s+install\s+epel-release[^&;]*",
                          "# Fedora does not need EPEL, its own repos already have these packages", line)
        if system.id == "amzn" and major >= 2023:
            return re.sub(r"sudo\s+(dnf|yum)\s+install\s+epel-release[^&;]*",
                          "# Amazon Linux 2023 has no EPEL, check 'dnf search' in Amazon's repos", line)
        if system.id == "amzn":
            return re.sub(r"sudo\s+(dnf|yum)\s+install\s+epel-release",
                          "sudo amazon-linux-extras install epel", line)
        if is_rhel and 0 < major <= 6:
            return re.sub(r"sudo\s+(dnf|yum)\s+install\s+epel-release",
                          "# EPEL 6 is archived (archives.fedoraproject.org/pub/archive/epel/6), "
                          "upgrading the system is the real fix", line)
        if is_rhel and major >= 7:
            url = "https://dl.fedoraproject.org/pub/epel/epel-release-latest-%d.noarch.rpm" % major
            line = re.sub(r"(dnf|yum)\s+install\s+epel-release", r"\1 install " + url, line)
    crb = re.compile(r"(?:sudo\s+)?(?:dnf|yum)\s+config-manager\s+--set-enabled\s+crb"
                     r"|(?:sudo\s+)?yum-config-manager\s+--enable\s+crb")
    if crb.search(line):
        if system.id in ("fedora", "amzn"):
            line = crb.sub("# not needed on %s" % system.distro["name"], line)
        elif is_rhel:
            if major >= 8:
                repl = "sudo subscription-manager repos --enable codeready-builder-for-rhel-%d-$(arch)-rpms" % major
            else:
                repl = "sudo subscription-manager repos --enable rhel-%d-server-optional-rpms" % major
            line = crb.sub(repl, line)
        elif major == 8:
            line = line.replace("crb", "powertools")
        elif 0 < major <= 7:
            line = crb.sub("# not needed on version %d" % major, line)
    return line


def _old_rhel(line, system):
    """Flags that older Red Hat tools do not have (checked on CentOS 6 and 7)."""
    major = system.major or 0
    if system.id in ("fedora",) or major == 0:
        return line
    if major <= 7:
        line = re.sub(r"(?:sudo\s+)?findmnt\s+--verify\s*&&\s*", "", line)
        line = re.sub(r"findmnt\s+--verify", "mount -fav", line)
        line = re.sub(r"\bip\s+-br\s+(?:addr|a)\b", "ip addr", line)
    if major <= 6:
        line = line.replace(" status=progress", "")
        line = re.sub(r"\bdmesg\s+-T\b", "dmesg", line)
        line = re.sub(r"\bswapon\s+--show\b", "swapon -s", line)
        line = re.sub(r"\byum\s+autoremove\b",
                      "package-cleanup --leaves   # from yum-utils: review the list, then yum remove what you do not need",
                      line)
        line = line.replace("ssh-keygen -t ed25519", "ssh-keygen -t rsa -b 4096").replace("id_ed25519", "id_rsa")
        # NetworkManager on 6 is too old for 'nmcli con mod'; settings live in ifcfg files.
        if re.search(r"\bnmcli\s+(?:con|connection)\s+(?:mod|modify|up|down)", line) or "nmtui" in line:
            line = ("# edit /etc/sysconfig/network-scripts/ifcfg-eth0 (IPADDR=, PREFIX=, GATEWAY=, "
                    "DNS1=, DNS2=, BOOTPROTO=none), then: sudo service network restart")
    if system.id not in ("fedora",):
        # Red Hat and its rebuilds do not run systemd-resolved by default.
        line = re.sub(r"resolvectl\s+status[^;&|]*(?:\|\s*grep[^;&|]*)?", "nmcli dev show | grep -i dns", line)
        line = re.sub(r"resolvectl\s+query\s+(\S+)", r"getent hosts \1", line)
        line = re.sub(r"(?:sudo\s+)?resolvectl\s+flush-caches", "# no DNS cache service by default (nscd/dnsmasq only if installed)", line)
        line = line.replace("systemctl restart systemd-resolved NetworkManager", "systemctl restart NetworkManager")
        line = line.replace("systemctl restart systemd-resolved", "systemctl restart NetworkManager")
    return line


PKG_RULES = {
    "alpine": [
        (r"\bapt(?:-get)?\s+update\s*&&\s*(?:sudo\s+)?apt(?:-get)?\s+(?:full-)?upgrade", "apk update && apk upgrade"),
        (r"\bapt(?:-get)?\s+update", "apk update"),
        (r"\bapt(?:-get)?\s+(?:full-)?upgrade", "apk upgrade"),
        (r"\bapt(?:-get)?\s+install\s+(?:--reinstall\s+|--no-install-recommends\s+|-y\s+)*", "apk add "),
        (r"\bapt(?:-get)?\s+(?:remove|purge)", "apk del"),
        (r"\bapt\s+search", "apk search"),
        (r"\bapt(?:-get)?\s+clean", "apk cache clean"),
        (r"\s*&&\s*(?:sudo\s+)?apt(?:-get)?\s+autoremove(?:\s+--purge)?", ""),
        (r"\bapt\s+list\s+--installed", "apk info"),
        (r"\bapt-cache\s+policy", "apk policy"),
        (r"\bapt-file\s+search\s+(?:bin/)?", "apk search "),
        (r"\bbuild-essential\b", "build-base"),
        (r"\bpython3-dev\b", "python3-dev"),
    ],
    "gentoo": [
        (r"\bapt(?:-get)?\s+update\s*&&\s*(?:sudo\s+)?apt(?:-get)?\s+(?:full-)?upgrade", "emerge --sync && emerge -avuDN @world"),
        (r"\bapt(?:-get)?\s+update", "emerge --sync"),
        (r"\bapt(?:-get)?\s+(?:full-)?upgrade", "emerge -avuDN @world"),
        (r"\bapt(?:-get)?\s+install\s+(?:--reinstall\s+|-y\s+)*", "emerge -av "),
        (r"\bapt(?:-get)?\s+(?:remove|purge)\s+(\S+)", r"emerge --deselect \1 && emerge --depclean"),
        (r"\bapt\s+search", "emerge --search"),
        (r"\bapt(?:-get)?\s+clean", "eclean-dist"),
        (r"\s*&&\s*(?:sudo\s+)?apt(?:-get)?\s+autoremove(?:\s+--purge)?", ""),
        (r"\bapt-file\s+search\s+(?:bin/)?", "e-file "),
    ],
    "void": [
        (r"\bapt(?:-get)?\s+update\s*&&\s*(?:sudo\s+)?apt(?:-get)?\s+(?:full-)?upgrade", "xbps-install -Su"),
        (r"\bapt(?:-get)?\s+update", "xbps-install -S"),
        (r"\bapt(?:-get)?\s+(?:full-)?upgrade", "xbps-install -Su"),
        (r"\bapt(?:-get)?\s+install\s+(?:--reinstall\s+|-y\s+)*", "xbps-install "),
        (r"\bapt(?:-get)?\s+(?:remove|purge)", "xbps-remove -R"),
        (r"\bapt\s+search", "xbps-query -Rs"),
        (r"\bapt(?:-get)?\s+clean", "xbps-remove -O"),
        (r"\s*&&\s*(?:sudo\s+)?apt(?:-get)?\s+autoremove(?:\s+--purge)?", " && sudo xbps-remove -o"),
        (r"\bapt-file\s+search\s+(?:bin/)?", "xlocate "),
    ],
    "nixos": [
        (r"sudo\s+apt(?:-get)?\s+update\s*&&\s*sudo\s+apt(?:-get)?\s+(?:full-)?upgrade", "sudo nixos-rebuild switch --upgrade"),
        (r"(?:sudo\s+)?apt(?:-get)?\s+update\s*&&\s*", ""),
        (r"sudo\s+apt(?:-get)?\s+install\s+(\S+)", r"nix-shell -p \1   # to keep it: add \1 to environment.systemPackages in /etc/nixos/configuration.nix, then sudo nixos-rebuild switch"),
        (r"\bapt\s+search", "nix search nixpkgs"),
        (r"sudo\s+apt(?:-get)?\s+(?:remove|purge)\s+(\S+)", r"# remove \1 from /etc/nixos/configuration.nix, then sudo nixos-rebuild switch"),
        (r"sudo\s+apt(?:-get)?\s+clean.*", "sudo nix-collect-garbage -d"),
    ],
}


def translate_packages(line, family):
    for pat, repl in PKG_RULES.get(family, []):
        line = re.sub(pat, repl, line)
    return line


# Packages that Red Hat and its rebuilds do not ship; they come from EPEL.
EPEL_PACKAGES = set("""
htop btop ncdu fail2ban neofetch fastfetch nload iftop iperf iperf3 p7zip p7zip-plugins
ShellCheck shellcheck lnav glances ranger sl cowsay figlet tldr bat ripgrep fd-find duf
mosh nethogs bmon vnstat ntfs-3g exfatprogs dkms certbot python3-certbot-nginx
python3-certbot-apache moreutils pwgen unrar cabextract axel aria2 hping3 lynis
""".split())


def epel_hint(line, system):
    """If a yum/dnf install line asks for a package that lives in EPEL, say so."""
    if system is None or system.family != "rhel" or system.id in ("fedora",):
        return None
    m = re.search(r"\b(?:yum|dnf)\s+install\s+([^;&|#]+)", line)
    if not m:
        return None
    names = [n for n in re.split(r"\s+", m.group(1)) if n and not n.startswith("-")]
    needs = []
    for n in names:
        if n in EPEL_PACKAGES and n not in needs:
            needs.append(n)
    if not needs:
        return None
    if system.id == "amzn" and (system.major or 0) >= 2023:
        return "%s is not in Amazon Linux 2023's repositories (no EPEL there)." % ", ".join(needs)
    if system.id == "amzn":
        return "%s comes from EPEL: run 'sudo amazon-linux-extras install epel' first." % ", ".join(needs)
    if 0 < (system.major or 0) <= 6:
        return "%s comes from EPEL, and EPEL 6 is archived; it may no longer be available." % ", ".join(needs)
    return ("%s comes from EPEL, which is not enabled by default. Enable it first: ldoc recipe enable-epel"
            % ", ".join(needs))


def adapt(line, system):
    """Change one command line so it works on this system."""
    if system is None or not line:
        return line
    if system.family == "rhel":
        line = _rhel_repos(line, system)
        if system.pm == "yum":
            line = _yum(line, system)
        line = _old_rhel(line, system)
        line = _comments_last(line)
    if system.init in ("sysv", "openrc", "runit") or system.firewall == "iptables":
        out = []
        for seg in _segments(line):
            if SEP.match(seg):
                out.append(seg)
                continue
            if system.init == "sysv":
                seg = _sysv(seg)
            elif system.init == "openrc":
                seg = _openrc(seg)
            elif system.init == "runit":
                seg = _runit(seg)
            if system.firewall == "iptables":
                seg = _iptables(seg)
            out.append(seg)
        # Drop separators around segments that became empty.
        cleaned = []
        for part in out:
            if SEP.match(part):
                if cleaned and not SEP.match(cleaned[-1]):
                    cleaned.append(part)
            elif part.strip():
                cleaned.append(part)
            elif cleaned and SEP.match(cleaned[-1]):
                cleaned.pop()
        while cleaned and SEP.match(cleaned[-1]):
            cleaned.pop()
        line = "".join(cleaned) or "# not needed on this system"
    return _comments_last(line)


def _comments_last(line):
    """A '# note' that ended up in the middle of a chain would hide the rest; move it to the end.

    Notes written by this module never contain ';' or '&&', so splitting is safe.
    """
    parts = _segments(line)
    notes = [p.strip().lstrip("#").strip() for p in parts if p.strip().startswith("#")]
    if not notes:
        return line
    kept = []
    for p in parts:
        if p.strip().startswith("#") or not p.strip():
            continue
        if SEP.match(p):
            if kept and not SEP.match(kept[-1]):
                kept.append(p)
        else:
            kept.append(p)
    while kept and SEP.match(kept[-1]):
        kept.pop()
    if not kept:
        return line
    return "".join(kept) + "   # " + ", ".join(notes)


def pick_command(cmd, system, all_distros=False):
    """A step's command is one string or one per family. Returns [(label, command)]."""
    if cmd is None:
        return []
    if not isinstance(cmd, dict):
        return [("", adapt(cmd, system))]
    family = system.family if system else None
    if all_distros or family is None:
        return [(FAMILY_NAMES.get(k, k), v) for k, v in cmd.items() if k != "any"]
    if family in cmd:
        return [("", adapt(cmd[family], system))]
    if family not in MAIN_FAMILIES and "debian" in cmd:
        return [("", adapt(translate_packages(cmd["debian"], family), system))]
    if "any" in cmd:
        return [("", adapt(cmd["any"], system))]
    return [(FAMILY_NAMES.get(k, k), v) for k, v in cmd.items()]
