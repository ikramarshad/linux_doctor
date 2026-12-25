"""Linux Doctor: the terminal interface.

  ldoc                         open the interactive doctor
  ldoc "how do I free disk space"
  ldoc "E: Unable to locate package htop"
  some-command 2>&1 | ldoc     diagnose what a command printed
  ldoc cmd tar                 explain the tar command
  ldoc explain "tar -xzvf a.tar.gz"
  ldoc check                   quick read-only health check of this machine
  ldoc distro [name]           this system's details and tips (or any distro: ldoc distro kali)
  ldoc list [commands|recipes|errors|distros]

Options:
  --distro NAME   answer for another system, e.g. rhel6, centos7, rocky9, kali, ubuntu22.04, alpine
  --all-distros   show the commands for every distro family
  --no-color      plain text
  --version       show the version
"""

from __future__ import print_function

import os
import select
import shlex
import sys
import textwrap

from . import __version__, danger, health
from .knowledge import Knowledge, fill
from .system import FAMILY_NAMES, epel_hint, pick_command

PY2 = sys.version_info[0] == 2
if PY2:
    input = raw_input  # noqa: F821  (Python 2 on Red Hat / CentOS 6 and 7)


def _terminal_width():
    if not sys.stdout.isatty():
        return 88
    cols = 0
    try:
        import fcntl
        import struct
        import termios
        cols = struct.unpack("hh", fcntl.ioctl(sys.stdout.fileno(), termios.TIOCGWINSZ, b"1234"))[1]
    except Exception:
        try:
            cols = int(os.environ.get("COLUMNS", 0))
        except ValueError:
            cols = 0
    if cols < 40:  # unknown or very narrow terminal
        return 88
    return min(cols, 100)


WIDTH = _terminal_width()


class Style(object):
    def __init__(self, on):
        self.on = on

    def _c(self, code, s):
        return "\033[%sm%s\033[0m" % (code, s) if self.on else s

    def title(self, s): return self._c("1;36", s)
    def head(self, s): return self._c("1", s)
    def cmd(self, s): return self._c("32", s)
    def warn(self, s): return self._c("1;33", s)
    def bad(self, s): return self._c("1;31", s)
    def dim(self, s): return self._c("2", s)
    def ok(self, s): return self._c("32", s)


class Doctor(object):
    def __init__(self, style, system=None, all_distros=False, out=None, kb=None):
        self.kb = kb or Knowledge()
        self.s = style
        self.system = system if system is not None else self.kb.distros.detect()
        self.all_distros = all_distros
        self.out = out or sys.stdout

    # ---- printing helpers -----------------------------------------------
    def p(self, text=""):
        if PY2 and isinstance(text, unicode):  # noqa: F821
            text = text.encode(getattr(self.out, "encoding", None) or "utf-8", "replace")
        print(text, file=self.out)

    def for_line(self):
        """Say which system the commands are written for."""
        if self.all_distros:
            self.p(self.s.dim("  (commands for every distro family)"))
        elif self.system.family:
            self.p(self.s.dim("  Commands for: " + self.system.describe()))
        else:
            self.p(self.s.dim("  System not recognised: commands for every distro family"))

    def wrap(self, text, indent="  "):
        for para in text.split("\n"):
            self.p(textwrap.fill(para, WIDTH, initial_indent=indent, subsequent_indent=indent)
                   if para else "")

    def show_cmd(self, cmd, groups=(), indent="     "):
        system = self.system if self.system.family else None
        for label, line in pick_command(cmd, system, self.all_distros):
            line = fill(line, groups)
            prefix = (self.s.dim(label + ": ") if label else "")
            for ln in line.split("\n"):
                self.p(indent + prefix + self.s.cmd("$ " + ln))
                prefix = " " * len(label + ": ") if label else ""
            hint = epel_hint(line, system) if not self.all_distros else None
            if hint:
                self.p(indent + self.s.warn("  Note: ") + hint)
            for lvl, msg in danger.check(line):
                mark = self.s.bad("  DANGER: ") if lvl == "stop" else self.s.warn("  Careful: ")
                pad = len(indent) + (10 if lvl == "stop" else 11)
                lines = textwrap.wrap(msg, max(WIDTH - pad, 30)) or [""]
                self.p(indent + mark + lines[0])
                for ln in lines[1:]:
                    self.p(" " * pad + ln)

    def show_steps(self, steps, groups=()):
        # On some systems two steps become the same command after adapting; show it once.
        system = self.system if self.system.family else None
        shown, kept = set(), []
        for step in steps:
            key = tuple(fill(l, groups) for _, l in pick_command(step.get("cmd"), system, self.all_distros))
            if key and key in shown:
                continue
            if key and all(k == "# not needed on this system" for k in key):
                continue
            shown.add(key)
            kept.append(step)
        for n, step in enumerate(kept, start=1):
            text = fill(step["do"], groups)
            lines = textwrap.wrap(text, WIDTH - 5) or [""]
            self.p("  %s %s" % (self.s.head("%d." % n), lines[0]))
            for ln in lines[1:]:
                self.p("     " + ln)
            if step.get("cmd"):
                self.show_cmd(step["cmd"], groups)

    # ---- answers --------------------------------------------------------
    def show_error(self, entry, groups):
        self.p(self.s.title("Problem: " + fill(entry["title"], groups)))
        self.for_line()
        self.p(self.s.head("Why it happens"))
        self.wrap(fill(entry["cause"], groups))
        self.p(self.s.head("How to fix it"))
        self.show_steps(entry["steps"], groups)
        if entry.get("note"):
            self.p(self.s.dim("  Note: ") + fill(entry["note"], groups))
        if entry.get("see"):
            self.p(self.s.dim("  See also: ldoc cmd " + ", ".join(entry["see"])))

    def show_recipe(self, r):
        self.p(self.s.title(r["title"]))
        self.for_line()
        if r.get("intro"):
            self.wrap(r["intro"])
        if r.get("warn"):
            lines = textwrap.wrap(r["warn"], WIDTH - 20) or [""]
            self.p(self.s.warn("  Before you start: ") + lines[0])
            for ln in lines[1:]:
                self.p(" " * 20 + ln)
        self.show_steps(r["steps"])
        if r.get("see"):
            self.p(self.s.dim("  See also: ldoc cmd " + ", ".join(r["see"])))

    def show_command(self, c):
        self.p(self.s.title("%s  -  %s" % (c["name"], c["summary"])))
        if c.get("danger"):
            self.p(self.s.bad("  Warning: ") + c["danger"])
        self.p(self.s.head("Usage"))
        self.p("  " + self.s.cmd(c["usage"]))
        if c.get("about"):
            self.wrap(c["about"])
        if c.get("options"):
            self.p(self.s.head("Options"))
            w = min(max(len(o[0]) for o in c["options"]) + 2, 22)
            for flag, desc in c["options"]:
                lines = textwrap.wrap(desc, max(WIDTH - w - 4, 30)) or [""]
                self.p("  " + flag.ljust(w) + lines[0])
                for ln in lines[1:]:
                    self.p("  " + " " * w + ln)
        if c.get("examples"):
            self.p(self.s.head("Examples"))
            for line, desc in c["examples"]:
                self.p("  " + self.s.dim("# " + desc))
                self.show_cmd(line, indent="  ")
        if c.get("install"):
            self.p(self.s.head("If it is missing"))
            self.show_cmd(c["install"], indent="  ")
        if c.get("see"):
            self.p(self.s.dim("  See also: " + ", ".join(c["see"])))

    def explain(self, line):
        """Explain each part of a command line using the reference."""
        try:
            parts = shlex.split(line.encode("utf-8") if PY2 else line)
        except ValueError:
            parts = line.split()
        if not parts:
            return False
        idx = 0
        while idx < len(parts) and (parts[idx] in ("sudo", "time", "nohup", "env")
                                    or ("=" in parts[idx] and not parts[idx].startswith("-"))):
            idx += 1
        if idx >= len(parts):
            return False
        name = os.path.basename(parts[idx])
        c = self.kb.command(name)
        self.p(self.s.title("Explaining: ") + self.s.cmd(line))
        if parts[0] == "sudo":
            self.p("  " + self.s.head("sudo") + "  run the rest as the administrator (root)")
        if not c:
            self.p("  I don't have '%s' in my reference yet. Try: man %s" % (name, name))
        else:
            self.p("  " + self.s.head(name) + "  " + c["summary"])
            opts = {}
            for flag, desc in c.get("options", []):
                for f in flag.replace(",", " ").split():
                    if f.startswith("-"):
                        opts[f.split("=")[0]] = desc
            sub = dict((sc[0], sc[1]) for sc in c.get("subcommands", []))
            for arg in parts[idx + 1:]:
                key = arg.split("=")[0]
                if key in opts:
                    self.p("  " + self.s.head(arg) + "  " + opts[key])
                elif arg.startswith("-") and not arg.startswith("--") and len(arg) > 2:
                    # Short flags joined together, like -xzvf
                    for ch in arg[1:]:
                        d = opts.get("-" + ch)
                        self.p("  " + self.s.head("-" + ch) + "  "
                               + (d if d else self.s.dim("(not in my notes, see man %s)" % name)))
                elif arg in sub:
                    self.p("  " + self.s.head(arg) + "  " + sub[arg])
                elif arg.startswith("-"):
                    self.p("  " + self.s.head(arg) + "  "
                           + self.s.dim("(not in my notes, see man %s)" % name))
                else:
                    self.p("  " + self.s.head(arg) + "  " + self.s.dim("a name, path or value"))
        warnings = danger.check(line)
        for lvl, msg in warnings:
            mark = self.s.bad("DANGER: ") if lvl == "stop" else self.s.warn("Careful: ")
            pad = 2 + (8 if lvl == "stop" else 9)
            lines = textwrap.wrap(msg, max(WIDTH - pad, 30)) or [""]
            self.p("  " + mark + lines[0])
            for ln in lines[1:]:
                self.p(" " * pad + ln)
        if not warnings:
            self.p(self.s.ok("  No known danger in this command."))
        return True

    def answer(self, text):
        """Decide whether the text is an error, a command name or a question."""
        text = text.strip()
        if not text:
            return
        low = text.lower()
        single = low.split()[0] if low.split() else ""
        # 'tar' or 'man tar' or 'what is tar'
        for prefix in ("man ", "what is ", "what does ", "explain ", "kya hai "):
            if low.startswith(prefix):
                rest = low[len(prefix):].strip().rstrip("?").split()
                if rest and self.kb.command(rest[0]) and len(rest) == 1:
                    self.show_command(self.kb.command(rest[0]))
                    return
                if prefix == "explain " and rest:
                    self.explain(text[len(prefix):])
                    return
        if len(low.split()) == 1 and self.kb.command(single):
            self.show_command(self.kb.command(single))
            return

        hits = self.kb.match_errors(text)
        # A specific error pattern counts even if the text has no "error" word in it.
        if self.kb.looks_like_error(text) or (hits and hits[0][0] >= 2.5):
            strong = [h for h in hits if h[0] >= 2.0]
            if strong:
                score, entry, groups = strong[0]
                self.show_error(entry, groups)
                others = [h[1]["title"] for h in hits[1:] if h[0] >= 2.0]
                if others:
                    self.p(self.s.dim("  Also matched: " + "; ".join(fill(o, []) for o in others)))
                return
            if hits:
                self.p(self.s.dim("I'm not certain, but this looks closest:"))
                score, entry, groups = hits[0]
                self.show_error(entry, groups)
                return

        recipes = self.kb.match_recipes(text)
        if recipes:
            if recipes[0][0] < 0.3:
                self.p(self.s.dim("I'm not sure this is what you mean, but it is the closest I know:"))
            self.show_recipe(recipes[0][1])
            more = [r["title"] for s, r in recipes[1:] if s >= 0.2]
            if more:
                self.p(self.s.dim("  Maybe you meant: " + " | ".join(more)))
            return
        cmds = self.kb.match_commands(text)
        if cmds:
            self.p(self.s.head("These commands look related:"))
            for s, c in cmds:
                self.p("  " + self.s.cmd(c["name"].ljust(14)) + c["summary"])
            self.p(self.s.dim("  Type a name to see its options and examples."))
            return
        self.p("Sorry, I don't know this one yet.")
        self.p(self.s.dim("Tips: paste the exact error line, or ask with simple words like "
                          "'disk full', 'find big files', 'port in use'."))

    def check(self):
        self.p(self.s.title("Health check (read-only, nothing is changed)"))
        self.p(self.s.dim("  System: " + self.system.describe()))
        recipes = []
        for status, title, detail, recipe in health.run_checks():
            mark = {"ok": self.s.ok("  OK   "), "warn": self.s.warn("  WARN "),
                    "bad": self.s.bad("  BAD  ")}[status]
            self.p(mark + title.ljust(22) + " " + detail)
            if recipe and recipe not in recipes:
                recipes.append(recipe)
        if recipes:
            titles = dict((r["id"], r["title"]) for r in self.kb.recipes)
            self.p(self.s.head("Suggested fixes:"))
            for rid in recipes:
                if rid in titles:
                    self.p("  ldoc recipe " + rid + self.s.dim("   (" + titles[rid] + ")"))

    def show_distro(self, name=""):
        """Details and tips for this system, or for a named distro."""
        if name:
            system = self.kb.distros.from_spec(name)
            if system is None:
                self.p("I don't know a distro called '%s'. Try: ldoc list distros" % name)
                return False
        else:
            system = self.system
        d = system.distro
        self.p(self.s.title(system.pretty))
        if d is None:
            self.p("  Not in my list. Family: %s" % FAMILY_NAMES.get(system.family, "unknown"))
            return True
        info = system.info
        rows = [("Family", FAMILY_NAMES.get(system.family, system.family)),
                ("Packages", system.pm), ("Services", {"sysv": "SysV init: service + chkconfig",
                                                       "systemd": "systemd: systemctl",
                                                       "openrc": "OpenRC: rc-service + rc-update",
                                                       "runit": "runit: sv"}.get(system.init, system.init)),
                ("Firewall", system.firewall or "-")]
        if info.get("status"):
            rows.append(("Support", info["status"]))
        for k, v in rows:
            self.p("  " + self.s.head(k.ljust(10)) + str(v))
        if d.get("about"):
            self.wrap(d["about"])
        tips = list(d.get("default", {}).get("tips", []))
        vinfo = system._version_info(d, system.version)
        if vinfo:
            tips = vinfo.get("tips", []) + tips
        if tips:
            self.p(self.s.head("Good to know"))
            for t in tips:
                lines = textwrap.wrap(t, WIDTH - 6) or [""]
                self.p("  - " + lines[0])
                for ln in lines[1:]:
                    self.p("    " + ln)
        if d.get("versions") and not vinfo:
            self.p(self.s.dim("  Versions I know: " + ", ".join(sorted(d["versions"], key=_vkey))
                              + "   (e.g. ldoc distro %s%s)" % (d["id"], sorted(d["versions"], key=_vkey)[-1])))
        return True

    def listing(self, what):
        if what in ("commands", "cmd", "c"):
            cats = {}
            for c in self.kb.commands:
                cats.setdefault(c.get("category", "other"), []).append(c["name"])
            for cat in sorted(cats):
                self.p(self.s.head(cat))
                self.wrap(", ".join(sorted(cats[cat])))
        elif what in ("recipes", "r", "questions"):
            for r in self.kb.recipes:
                self.p("  " + self.s.cmd(r["id"].ljust(24)) + r["title"])
        elif what in ("errors", "e"):
            for e in self.kb.errors:
                self.p("  " + self.s.cmd(e["id"].ljust(26)) + fill(e["title"], []))
        elif what in ("distros", "distro", "d", "os"):
            for d in self.kb.distros.entries:
                vers = ", ".join(sorted(d.get("versions", {}), key=_vkey))
                self.p("  " + self.s.cmd(d["id"].ljust(20)) + d["name"]
                       + (self.s.dim("  (" + vers + ")") if vers else ""))
            self.p(self.s.dim("  %d distros" % len(self.kb.distros.entries)))
            return
        else:
            self.p("ldoc list commands | recipes | errors | distros")
        self.p(self.s.dim("  %d commands, %d recipes, %d errors"
                          % (len(self.kb.commands), len(self.kb.recipes), len(self.kb.errors))))

    def interactive(self):
        self.p(self.s.title("Linux Doctor %s" % __version__) + self.s.dim("  (offline)"))
        self.p(self.s.dim("System: " + self.system.describe()))
        self.p("Paste an error, ask a question, or type a command name.")
        self.p(self.s.dim("Commands: check, distro, list, explain <command line>, quit. "
                          "Multi-line pastes are read as one."))
        while True:
            try:
                first = input(self.s.head("\nldoc> "))
            except (EOFError, KeyboardInterrupt):
                self.p()
                return
            first = _text(first)
            text = first
            low = first.strip().lower()
            if low in ("q", "quit", "exit", "bye"):
                return
            if low in ("check", "health"):
                self.check()
                continue
            if low == "distro" or low.startswith("distro "):
                self.show_distro(low[6:].strip())
                continue
            if low.startswith("list"):
                self.listing((low.split() + ["commands"])[1])
                continue
            if low.startswith("recipe "):
                self.show_recipe_by_id(low.split()[1])
                continue
            if low in ("help", "?"):
                self.p(__doc__)
                continue
            # A pasted error is often several lines that arrive at once.
            # Collect every line that is already waiting before answering.
            extra = []
            try:
                while select.select([sys.stdin], [], [], 0.15)[0]:
                    ln = sys.stdin.readline()
                    if not ln:
                        break
                    extra.append(_text(ln).rstrip("\n"))
            except (OSError, ValueError, select.error):
                pass
            if extra:
                text = "\n".join([first] + extra)
            self.p()
            self.answer(text)

    def show_recipe_by_id(self, rid):
        for r in self.kb.recipes:
            if r["id"] == rid:
                self.show_recipe(r)
                return True
        self.p("No recipe called '%s'. Try: ldoc list recipes" % rid)
        return False


def _vkey(v):
    try:
        return [int(x) for x in v.split(".")]
    except ValueError:
        return [0]


def _text(s):
    """Python 2 gives bytes for input; turn them into text."""
    if PY2 and isinstance(s, str):
        return s.decode("utf-8", "replace")
    return s


def parse_args(argv):
    """A small argument parser (argparse is missing on Python 2.6 / Red Hat 6)."""
    opts = {"all_distros": False, "distro": None, "no_color": False}
    words = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--":
            words.extend(argv[i + 1:])
            break
        if a in ("-h", "--help"):
            opts["help"] = True
        elif a == "--version":
            opts["version"] = True
        elif a == "--all-distros":
            opts["all_distros"] = True
        elif a == "--no-color":
            opts["no_color"] = True
        elif a == "--distro" and i + 1 < len(argv):
            opts["distro"] = argv[i + 1]
            i += 1
        elif a.startswith("--distro="):
            opts["distro"] = a.split("=", 1)[1]
        else:
            words.append(a)
        i += 1
    return opts, words


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    opts, words = parse_args([_text(a) for a in argv])
    if opts.get("help"):
        print("Linux Doctor: an offline Linux helper.\n" + __doc__)
        return 0
    if opts.get("version"):
        print("Linux Doctor " + __version__)
        return 0

    color = sys.stdout.isatty() and not opts["no_color"] and not os.environ.get("NO_COLOR")
    kb = Knowledge()
    system = None
    if opts["distro"]:
        system = kb.distros.from_spec(opts["distro"])
        if system is None:
            print("Unknown distro '%s'. Try: ldoc list distros" % opts["distro"])
            return 2
    doc = Doctor(Style(color), system, all_distros=opts["all_distros"], kb=kb)

    if words:
        head = words[0].lower()
        rest = " ".join(words[1:])
        if head == "check":
            doc.check()
        elif head == "list":
            doc.listing(words[1] if len(words) > 1 else "commands")
        elif head in ("distro", "os"):
            return 0 if doc.show_distro(rest) else 1
        elif head in ("cmd", "command", "man"):
            c = doc.kb.command(rest)
            if c:
                doc.show_command(c)
            else:
                doc.p("'%s' is not in my reference yet." % rest)
                doc.answer(rest)
        elif head == "explain":
            doc.explain(rest)
        elif head == "recipe":
            return 0 if doc.show_recipe_by_id(rest) else 1
        else:
            doc.answer(" ".join(words))
        return 0

    if not sys.stdin.isatty():
        data = _text(sys.stdin.read())
        if data.strip():
            doc.answer(data)
        return 0
    doc.interactive()
    return 0


def run():
    """Entry point that exits quietly when output is cut short (e.g. ldoc ... | head)."""
    try:
        return main()
    except IOError as err:  # BrokenPipeError on Python 3 is a subclass
        if getattr(err, "errno", None) == 32:
            try:
                devnull = os.open(os.devnull, os.O_WRONLY)
                os.dup2(devnull, sys.stdout.fileno())
            except OSError:
                pass
            return 0
        raise
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(run())
