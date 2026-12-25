# Changelog

## 0.1.0 (unreleased)

First version.

- Offline error doctor: 91 error messages with causes and step-by-step fixes.
- 50 task recipes for everyday questions, including some Roman Urdu words.
- Command reference: 155 commands plus 110 other names, with options, examples and danger notes; `ldoc explain` for whole command lines.
- Danger checker for risky commands (core package removal, `rm -rf` on system folders, `dd` to disks, `chmod 777`, `curl | sh`, disabling ssh, and more).
- 27 distros: commands are adapted to the detected system and version, from Red Hat / CentOS 6 (SysV init, iptables) and 7 (yum) to Red Hat 10, Rocky, Alma, Fedora, Amazon Linux, Ubuntu, Debian, Kali, Arch, openSUSE, Alpine and more. `ldoc distro` shows support status and tips.
- `ldoc check`: read-only health check.
- Runs on Python 2.6+ and 3.x; single-file build with `tools/build.sh`.
