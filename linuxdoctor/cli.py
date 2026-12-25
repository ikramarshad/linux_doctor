"""Linux Doctor: the terminal interface.

  ldoc                         open the interactive doctor
  ldoc "how do I free disk space"
  ldoc "E: Unable to locate package htop"
  some-command 2>&1 | ldoc     diagnose what a command printed
  ldoc cmd tar                 explain the tar command
  ldoc explain "tar -xzvf a.tar.gz"
  ldoc check                   quick read-only health check of this machine
  ldoc list [commands|recipes|errors]
"""

import argparse
import os
import select
import shlex
import sys
import textwrap

from . import __version__, danger, health
from .knowledge import FAMILY_NAMES, Knowledge, detect_family, fill, pick_command

try:
    WIDTH = min(os.get_terminal_size().columns, 100) if sys.stdout.isatty() else 88
    if WIDTH < 40:  # unknown or very narrow terminal
        WIDTH = 88
except OSError:
    WIDTH = 88


class Style:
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


class Doctor:
    def __init__(self, style, family, all_distros=False, out=sys.stdout):
        self.kb = Knowledge()
        self.s = style
        self.family = family
        self.all_distros = all_distros
        self.out = out

    # ---- printing helpers -----------------------------------------------
    def p(self, text=""):
        print(text, file=self.out)

    def wrap(self, text, indent="  "):
        for para in text.split("\n"):
            self.p(textwrap.fill(para, WIDTH, initial_indent=indent, subsequent_indent=indent)
                   if para else "")

    def show_cmd(self, cmd, groups=(), indent="     "):
        for label, line in pick_command(cmd, self.family, self.all_distros):
            line = fill(line, groups)
            prefix = (self.s.dim(label + ": ") if label else "")
            for ln in line.split("\n"):
                self.p(indent + prefix + self.s.cmd("$ " + ln))
                prefix = " " * len(label + ": ") if label else ""
            for lvl, msg in danger.check(line):
                mark = self.s.bad("  DANGER: ") if lvl == "stop" else self.s.warn("  Careful: ")
                pad = len(indent) + (10 if lvl == "stop" else 11)
                lines = textwrap.wrap(msg, max(WIDTH - pad, 30)) or [""]
                self.p(indent + mark + lines[0])
                for ln in lines[1:]:
                    self.p(" " * pad + ln)

    def show_steps(self, steps, groups=()):
        for n, step in enumerate(steps, start=1):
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
            parts = shlex.split(line)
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
            sub = {s[0]: s[1] for s in c.get("subcommands", [])}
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
            self.p("  " + mark + msg)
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
        recipes = []
        for status, title, detail, recipe in health.run_checks():
            mark = {"ok": self.s.ok("  OK   "), "warn": self.s.warn("  WARN "),
                    "bad": self.s.bad("  BAD  ")}[status]
            self.p(mark + title.ljust(22) + " " + detail)
            if recipe and recipe not in recipes:
                recipes.append(recipe)
        if recipes:
            titles = {r["id"]: r["title"] for r in self.kb.recipes}
            self.p(self.s.head("Suggested fixes:"))
            for rid in recipes:
                if rid in titles:
                    self.p("  ldoc recipe " + rid + self.s.dim("   (" + titles[rid] + ")"))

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
        else:
            self.p("ldoc list commands | recipes | errors")
        self.p(self.s.dim("  %d commands, %d recipes, %d errors"
                          % (len(self.kb.commands), len(self.kb.recipes), len(self.kb.errors))))

    def interactive(self):
        fam = FAMILY_NAMES.get(self.family, "unknown, showing all distros")
        self.p(self.s.title("Linux Doctor %s" % __version__) + self.s.dim("  (offline, system: %s)" % fam))
        self.p("Paste an error, ask a question, or type a command name.")
        self.p(self.s.dim("Commands: check, list, explain <command line>, quit. "
                          "Multi-line pastes are read as one."))
        while True:
            try:
                first = input(self.s.head("\nldoc> "))
            except (EOFError, KeyboardInterrupt):
                self.p()
                return
            text = first
            low = first.strip().lower()
            if low in ("q", "quit", "exit", "bye"):
                return
            if low in ("check", "health"):
                self.check()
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
                    extra.append(ln.rstrip("\n"))
            except (OSError, ValueError):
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


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog="ldoc", description="Linux Doctor: an offline Linux helper.",
                                 epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*", help="a question, an error, or a subcommand")
    ap.add_argument("--all-distros", action="store_true",
                    help="show the commands for every distro, not only this one")
    ap.add_argument("--distro", choices=sorted(FAMILY_NAMES), help="pretend to be this distro family")
    ap.add_argument("--no-color", action="store_true", help="plain text output")
    ap.add_argument("--version", action="version", version="Linux Doctor " + __version__)
    args = ap.parse_args(argv)

    color = sys.stdout.isatty() and not args.no_color and not os.environ.get("NO_COLOR")
    family = args.distro or detect_family()
    doc = Doctor(Style(color), family, all_distros=args.all_distros)

    words = args.words
    if words:
        head = words[0].lower()
        rest = " ".join(words[1:])
        if head == "check":
            doc.check()
        elif head == "list":
            doc.listing(words[1] if len(words) > 1 else "commands")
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
        data = sys.stdin.read()
        if data.strip():
            doc.answer(data)
        return 0
    doc.interactive()
    return 0


def run():
    """Entry point that exits quietly when output is cut short (e.g. ldoc ... | head)."""
    try:
        return main()
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 0
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(run())
