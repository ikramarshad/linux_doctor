"""Loading the knowledge files and finding the best answer for a piece of text.

Everything here is plain Python standard library. Nothing is downloaded and
no AI model or outside service is used: matching is done with regular
expressions (for error messages) and a small word-weighting search (for
questions), both run locally on the bundled JSON files.
"""

import json
import math
import os
import pkgutil
import re
from collections import Counter

# Words that carry no meaning for matching.
STOP_WORDS = set("""
a an the is are was were be been being am i me my we our you your it its this that these those
to of in on at for from by with as and or but if then so do does did done can could should would
will shall may might must how what why when where which who whom whose there here have has had
not no yes please help want need get got some any all just also very really thing things way
linux ubuntu debian fedora centos rhel arch system computer machine pc server ka ki ke ko hai hain
mera meri mere kya kaise kese kyun se me mein main kr kar karo krna karna raha rahi rhe ho hota
hoti tha thi ye yeh wo woh koi kuch aur bhi na nahi nai ab ap aap tum
make makes making tell show give let know like use using try trying
""".split())

# Different words people use for the same idea, including common Roman Urdu.
SYNONYMS = {
    "full": "full", "filled": "full", "bhar": "full", "bhara": "full", "bhari": "full",
    "storage": "disk", "space": "disk", "drive": "disk", "hdd": "disk", "ssd": "disk",
    "harddisk": "disk", "partition": "disk", "disks": "disk",
    "slow": "slow", "sluggish": "slow", "laggy": "slow", "lag": "slow", "hang": "slow",
    "hangs": "slow", "freeze": "slow", "freezes": "slow", "frozen": "slow", "ahista": "slow",
    "remove": "delete", "erase": "delete", "rm": "delete", "uninstall": "uninstall",
    "khatam": "delete", "mitana": "delete", "hatana": "delete",
    "ram": "memory", "mem": "memory", "swap": "swap",
    "internet": "network", "wifi": "network", "wi-fi": "network", "ethernet": "network",
    "net": "network", "connection": "network", "online": "network", "lan": "network",
    "permission": "permission", "permissions": "permission", "denied": "permission",
    "access": "permission", "chmod": "permission",
    "folder": "directory", "folders": "directory", "dir": "directory", "directories": "directory",
    "file": "file", "files": "file",
    "kill": "stop", "terminate": "stop", "end": "stop", "band": "stop",
    "process": "process", "processes": "process", "program": "process", "app": "process",
    "task": "process", "tasks": "process",
    "start": "start", "launch": "start", "chalana": "start", "chalao": "start",
    "boot": "boot", "startup": "boot", "booting": "boot",
    "user": "user", "users": "user", "account": "user",
    "password": "password", "passwd": "password",
    "install": "install", "installing": "install", "installed": "install", "setup": "install",
    "update": "update", "upgrade": "update", "updates": "update",
    "find": "find", "search": "find", "locate": "find", "dhundna": "find", "dhoondo": "find",
    "big": "large", "biggest": "large", "largest": "large", "huge": "large", "bari": "large",
    "bara": "large", "bade": "large",
    "port": "port", "ports": "port",
    "service": "service", "services": "service", "daemon": "service", "systemctl": "service",
    "log": "log", "logs": "log", "journal": "log",
    "zip": "archive", "tar": "archive", "compress": "archive", "extract": "archive",
    "unzip": "archive", "archive": "archive",
    "time": "time", "clock": "time", "timezone": "time", "date": "time",
    "schedule": "schedule", "cron": "schedule", "crontab": "schedule", "timer": "schedule",
    "ip": "ip", "address": "ip",
    "ssh": "ssh", "remote": "ssh",
    "copy": "copy", "cp": "copy", "duplicate": "copy",
    "move": "move", "mv": "move", "rename": "move",
    "cpu": "cpu", "processor": "cpu",
    "temperature": "temperature", "temp": "temperature", "hot": "temperature",
    "garam": "temperature",
}

FAMILIES = ("debian", "rhel", "arch", "suse")
FAMILY_NAMES = {
    "debian": "Debian / Ubuntu / Mint",
    "rhel": "Red Hat / Fedora / Rocky / Alma",
    "arch": "Arch / Manjaro",
    "suse": "openSUSE",
}


def load_json(name):
    # pkgutil also works when Linux Doctor runs as a single zipped file (ldoc.pyz).
    raw = pkgutil.get_data("linuxdoctor", "data/" + name)
    return json.loads(raw.decode("utf-8"))


def stem(word):
    """A very small English stemmer: good enough to join 'running' and 'run'."""
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            word = word[: -len(suffix)]
            break
    return word


def tokens(text):
    out = []
    for raw in re.findall(r"[a-z0-9][a-z0-9_.+-]*", text.lower()):
        raw = raw.strip(".-")
        if not raw or raw in STOP_WORDS:
            continue
        word = SYNONYMS.get(raw)
        if word is None:
            word = SYNONYMS.get(stem(raw), stem(raw))
        out.append(word)
    return out


def detect_family(os_release="/etc/os-release"):
    """Return debian, rhel, arch, suse or None, read from /etc/os-release."""
    try:
        with open(os_release, encoding="utf-8") as fh:
            text = fh.read().lower()
    except OSError:
        return None
    ids = []
    for line in text.splitlines():
        if line.startswith("id=") or line.startswith("id_like="):
            ids.extend(line.split("=", 1)[1].strip().strip('"').split())
    for name in ids:
        if name in ("debian", "ubuntu", "linuxmint", "pop", "raspbian", "kali", "elementary"):
            return "debian"
        if name in ("rhel", "fedora", "centos", "rocky", "almalinux", "ol", "amzn"):
            return "rhel"
        if name in ("arch", "manjaro", "endeavouros"):
            return "arch"
        if name in ("suse", "opensuse", "opensuse-leap", "opensuse-tumbleweed", "sles"):
            return "suse"
    return None


class Index:
    """A small TF-IDF search over documents that are lists of words."""

    def __init__(self, docs):
        self.docs = [Counter(d) for d in docs]
        df = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(self.docs) or 1
        self.idf = {w: math.log(1 + n / c) for w, c in df.items()}
        self.norms = [self._norm(d) for d in self.docs]

    def _norm(self, counts):
        return math.sqrt(sum((c * self.idf.get(w, 0)) ** 2 for w, c in counts.items())) or 1.0

    def search(self, words):
        q = Counter(words)
        qn = math.sqrt(sum((c * self.idf.get(w, 0)) ** 2 for w, c in q.items())) or 1.0
        scores = []
        for i, d in enumerate(self.docs):
            dot = sum(c * d[w] * self.idf.get(w, 0) ** 2 for w, c in q.items() if w in d)
            if dot:
                scores.append((dot / (qn * self.norms[i]), i))
        scores.sort(reverse=True)
        return scores


class Knowledge:
    def __init__(self):
        self.errors = load_json("errors.json")
        self.commands = load_json("commands.json")
        self.recipes = load_json("recipes.json")
        self.by_command = {c["name"]: c for c in self.commands}
        for c in self.commands:
            for alias in c.get("aliases", []):
                self.by_command.setdefault(alias, c)
        for e in self.errors:
            e["_regex"] = [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in e["patterns"]]
        self.error_index = Index([
            tokens(" ".join([e["title"], " ".join(e.get("keywords", [])), e["cause"]]))
            for e in self.errors
        ])
        # Each recipe is searched through its title, example questions and keywords.
        # Titles and keywords count twice so short questions still land.
        self.recipe_index = Index([
            tokens(" ".join([r["title"]] * 2 + r.get("questions", []) + r.get("keywords", []) * 2))
            for r in self.recipes
        ])
        self.command_index = Index([
            tokens(" ".join([c["name"]] * 3 + [c["summary"], c.get("category", "")]
                            + c.get("keywords", []) * 2))
            for c in self.commands
        ])

    # ---- error messages -------------------------------------------------
    def match_errors(self, text, limit=3):
        """Find error entries for pasted output. Regex hits beat word overlap."""
        results = []
        seen = set()
        for e in self.errors:
            for rx in e["_regex"]:
                m = rx.search(text)
                if m:
                    groups = [g for g in m.groups() if g] if m.groups() else []
                    # Broad entries ("Permission denied") give way to specific ones
                    # ("Permission denied (publickey)"); then the longer match wins.
                    score = 2.0 + (0 if e.get("generic") else 0.5) + len(m.group(0)) / 1000.0
                    results.append((score, e, groups))
                    seen.add(e["id"])
                    break
        results.sort(key=lambda r: -r[0])
        if len(results) < limit:
            for score, i in self.error_index.search(tokens(text)):
                e = self.errors[i]
                if e["id"] not in seen and score >= 0.25:
                    results.append((score, e, []))
                    seen.add(e["id"])
                if len(results) >= limit:
                    break
        return results[:limit]

    # ---- questions ------------------------------------------------------
    def match_recipes(self, text, limit=3):
        hits = self.recipe_index.search(tokens(text))
        return [(s, self.recipes[i]) for s, i in hits[:limit] if s >= 0.12]

    def match_commands(self, text, limit=5):
        hits = self.command_index.search(tokens(text))
        return [(s, self.commands[i]) for s, i in hits[:limit] if s >= 0.12]

    def command(self, name):
        return self.by_command.get(name.strip().lower())

    def looks_like_error(self, text):
        markers = ("error", "failed", "fatal", "denied", "not found", "cannot", "can't",
                   "unable", "refused", "no such", "permission", "invalid", "segmentation",
                   "warning:", "e:", "traceback", "killed", "timed out", "not permitted",
                   "unmet", "broken", "panic", "exception", "could not", "couldn't")
        low = text.lower()
        return any(m in low for m in markers)


def pick_command(cmd, family, all_distros=False):
    """A step's command is either one string or one per distro family.

    Returns a list of (label, command) pairs to show.
    """
    if cmd is None:
        return []
    if isinstance(cmd, str):
        return [("", cmd)]
    if all_distros or family is None:
        return [(FAMILY_NAMES.get(k, k), v) for k, v in cmd.items()]
    if family in cmd:
        return [("", cmd[family])]
    if "any" in cmd:
        return [("", cmd["any"])]
    return [(FAMILY_NAMES.get(k, k), v) for k, v in cmd.items()]


def fill(text, groups):
    """Put pieces caught from the error (like a package name) into {1}, {2}..."""
    for n, g in enumerate(groups, start=1):
        text = text.replace("{%d}" % n, g)
    return re.sub(r"\{\d\}", "<name>", text)
