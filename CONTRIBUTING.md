# Contributing to Linux Doctor

Thank you for helping. Most useful contributions are **knowledge**: an error message people hit, the question they ask, and the fix that works.

## Adding knowledge

Everything Linux Doctor knows is in `linuxdoctor/data/`:

| File | What goes in it |
|---|---|
| `errors.json` | An error message: regex `patterns` that recognise it, the `cause`, numbered `steps` |
| `recipes.json` | A task or question: example `questions`, `keywords`, `steps` |
| `commands.json` | A command: `summary`, `usage`, `options`, `examples`, optional `danger` |
| `distros.json` | A distro and its versions: package manager, init system, firewall, support status, tips |

A step is `{"do": "what to do", "cmd": "the command"}`. When the command differs per distro family, use `{"debian": "...", "rhel": "...", "arch": "...", "suse": "..."}`. Write commands for current systems; `linuxdoctor/system.py` changes them for older versions (for example `dnf` to `yum` on Red Hat 7, `systemctl` to `service` on Red Hat 6). If a command needs a new rule there, add it with a test.

Patterns are case-insensitive regular expressions. A group `( )` in a pattern catches part of the message (a package or command name) and is placed into the text wherever `{1}`, `{2}` appear. Mark very broad entries with `"generic": true` so specific entries win.

## Rules

1. **Write in your own words.** Do not copy man pages, Stack Overflow answers or other projects' text. Short command examples are fine.
2. **Keep data files plain ASCII** (a test checks this).
3. **Keep the code runnable on Python 2.6 and newer**, because Red Hat / CentOS 6 and 7 only have Python 2 built in: no f-strings, no `argparse`, no dict or set comprehensions, no `subprocess.run`. Standard library only, no network.
4. **Never make Linux Doctor run the commands it suggests.** It only prints them. `ldoc check` is the one exception, and it only reads.
5. **Flag dangerous commands.** If an example can destroy data or lock someone out, make sure `danger.py` marks it.

## Before you open a pull request

```sh
python3 -m unittest discover -s tests     # all tests
python tests/py2_check.py                 # on a Python 2 machine or container, if you have one
./ldoc --distro rhel6 "your question"     # see your answer as other systems will
```

Add a line to `tests/test_doctor.py` for each new error (`ERRORS`) or question (`QUESTIONS`).
