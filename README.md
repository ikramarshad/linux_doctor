# Linux Doctor

[![tests](https://github.com/ikramarshad/linux_doctor/actions/workflows/tests.yml/badge.svg)](https://github.com/ikramarshad/linux_doctor/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/ikramarshad)

**An offline Linux expert for your terminal.** Paste an error and it tells you why it happened and how to fix it, step by step. Ask a question in plain words and it gives you the commands. Type a command and it explains every option and warns you before you break something.

- **Fully offline.** No internet, no AI model, no account, no telemetry. Everything it knows ships inside one 100 KB file.
- **Knows your system.** It detects your distro and version and gives commands that work there: `yum` on Red Hat 7, `service` and `iptables` on Red Hat 6, `dnf` on Red Hat 10, `apk` on Alpine, and so on, across 27 distros.
- **Runs almost anywhere.** Needs only the Python that is already installed, including the old Python 2.6 / 2.7 on Red Hat and CentOS 6 and 7.
- **Safe.** It only prints commands, never runs them, and marks risky ones with **DANGER** or **Careful**.

![Linux Doctor answering an apt error, a CentOS 6 question and a dangerous command](docs/screenshot.png)

## Contents

- [Install](#install)
- [Use it](#use-it)
- [What it knows](#what-it-knows)
- [Supported systems](#supported-systems)
- [How it works](#how-it-works)
- [Contributing](#contributing)
- [Support](#support)
- [License and credits](#license-and-credits)

## Install

```sh
git clone https://github.com/ikramarshad/linux_doctor.git
cd linux_doctor
./install.sh                 # puts 'ldoc' in ~/.local/bin
sudo ./install.sh --system   # or for all users, in /usr/local/bin
```

To try it without installing, run `./ldoc` from the folder. To remove it: `./install.sh --uninstall`.

**One-file version.** `sh tools/build.sh` makes `dist/ldoc`, a single file with everything inside. Copy it to any machine, even one with no internet, and run it. It picks `python3`, Red Hat 8's `platform-python` or `python2` by itself.

**Requirements.** Python 2.6 or newer, which normal installs of Ubuntu, Debian, Kali, Fedora, Red Hat, CentOS, Rocky, Alma, Mint and openSUSE already have. Very small container images (Docker `ubuntu`, `debian`, `fedora`, `alpine`) come without Python; install `python3` there first. No other packages are needed.

## Use it

```sh
ldoc                                  # interactive: paste errors, ask questions, type command names
ldoc "how do I free disk space"       # ask a question
ldoc "bash: htop: command not found"  # paste an error
make 2>&1 | ldoc                      # send a command's output straight to the doctor
ldoc tar                              # explain a command (also: ldoc cmd tar)
ldoc explain "tar -xzvf site.tar.gz"  # explain each part of a command line, with a danger check
ldoc check                            # quick read-only health check of this machine
ldoc distro                           # this system: version, support status, tips
ldoc distro centos7                   # the same for any distro and version
ldoc recipe disk-full                 # open one recipe by name
ldoc list commands|recipes|errors|distros
```

| Option | Meaning |
|---|---|
| `--distro NAME` | Answer as if on another system, e.g. `rhel6`, `centos7`, `rocky9`, `kali`, `ubuntu22.04`, `alpine` |
| `--all-distros` | Show the commands for every distro family |
| `--no-color` | Plain text (also when `NO_COLOR` is set) |

Some everyday Roman Urdu words are understood too, for example `ldoc "disk bhar gaya"` or `ldoc "internet nahi chal raha"`.

## What it knows

| Part | Count | Examples |
|---|---|---|
| Error fixes | 91 | command not found, permission denied, dpkg lock, unmet dependencies, NO_PUBKEY, dnf/yum metadata, pacman keyring, no space left, read-only file system, segfault, OOM killed, missing shared library, bad interpreter (^M), service failed, port in use, connection refused / timed out, DNS, SSL certificates, ssh publickey / host key changed, git push / auth / conflicts, pip externally-managed, docker.sock, SELinux denials, GRUB rescue, emergency mode, kernel panic, disk I/O errors, MySQL / PostgreSQL logins, CentOS end-of-life repos, Red Hat registration, leapp upgrade blockers, Kali keyring, Alpine apk |
| Task recipes | 50 | free disk space, find big files, slow computer, RAM full, kill a frozen program, what uses a port, open a firewall port, no internet, Wi-Fi, static IP, DNS, install / uninstall / update, services, run at boot, cron jobs, users, forgotten password, ssh keys, secure ssh, backups, archives, USB drives, bootable USB, disk health, logs, time zone, boot problems, temperature, EPEL, Red Hat upgrades with leapp, CentOS to Rocky / Alma, Kali tools |
| Commands | 155, plus 110 other names that point to them | files, text, permissions, users, processes, services, logs, disks, memory, network, ssh, archives, packages for every distro, firewalls, SELinux, containers |
| Distros | 27 | see below |

**Danger checker.** Every command Linux Doctor shows, and every line given to `ldoc explain`, is checked for risky patterns: removing core packages (`yum remove python`, `pacman -Rns systemd`, `rpm -e --nodeps glibc`), `rm -rf` or `chown -R` / `chmod -R 777` on system folders, `find / -delete`, `dd` or `mkfs` on a disk, a download piped into `sudo bash`, firewall flushes, disabling ssh on a remote server, turning off SELinux, and more.

**Health check.** `ldoc check` reads disk space and inodes, memory and swap, CPU load, zombie processes, failed services, the size of `/var/log` and whether a reboot is pending. It changes nothing and points to the recipe that fixes each problem.

## Supported systems

Linux Doctor reads `/etc/os-release` (or `/etc/redhat-release` on old Red Hat / CentOS 6) and adapts every command to the system and its version:

| System | What changes |
|---|---|
| Red Hat Enterprise Linux 6, CentOS 6 | `yum`; no systemd, so `service` + `chkconfig`; logs in `/var/log/messages`; firewall with `iptables`; network in ifcfg files; flags that old tools lack are removed (`dmesg -T`, `dd status=progress`, `yum autoremove`, ed25519 keys) |
| Red Hat 7, CentOS 7, Oracle Linux 7, Amazon Linux 2 | `yum` instead of `dnf`, `yum-config-manager`; systemd and firewalld |
| Red Hat 8, 9, 10 | `dnf`; EPEL from its Fedora URL and CodeReady Builder through `subscription-manager` |
| Rocky, AlmaLinux, Oracle 8 / 9 / 10, CentOS Stream | `dnf`; `epel-release`; `powertools` on 8, `crb` on 9 and 10 |
| Fedora, Amazon Linux 2023 | `dnf`; no EPEL needed (or available) |
| Ubuntu, Debian, Kali, Parrot, Mint, Pop!_OS, Zorin, elementary, Raspberry Pi OS | `apt`; ufw or nftables |
| Arch, Manjaro, EndeavourOS | `pacman` |
| openSUSE Leap and Tumbleweed, SLES | `zypper`; firewalld |
| Alpine | `apk`; OpenRC (`rc-service`, `rc-update`) |
| Gentoo, Void, NixOS | `emerge`; `xbps` and runit; `configuration.nix` |

When a Red Hat-family install command asks for a package that only lives in EPEL (htop, ncdu, fail2ban, and others), Linux Doctor says so and shows how to enable EPEL for that version.

**Tested on** real container images: CentOS 6 (Python 2.6), CentOS 7 and Oracle Linux 7 (Python 2.7), Amazon Linux 2, Rocky Linux 8 (platform-python 3.6) and 9, AlmaLinux 10, Ubuntu 24.04. Detection is also checked against the real `/etc/os-release` of Fedora, Debian 12, Kali and Alpine. Arch, openSUSE, Gentoo, Void and NixOS are covered by the rules but have not been run on real machines yet; reports are welcome.

## How it works

- **Errors.** Each entry has regular expressions that recognise the message. Parts of the message, such as a package or command name, are caught and placed into the fix (`sudo yum install htop`). Specific entries beat broad ones, so `Permission denied (publickey)` goes to the ssh fix and not the general file-permission fix. If no pattern matches, a word search finds the closest entry and says it is not certain.
- **Questions.** A small TF-IDF word search over each recipe's title, example questions and keywords, with simple stemming and a list of words that mean the same thing.
- **Systems.** `linuxdoctor/system.py` detects the distro and version and rewrites commands for it.
- **Commands.** Looked up by name or alias. `explain` splits a command line and matches each flag against the option table, including joined flags like `-xzvf`.

Everything is plain Python standard library. The knowledge lives in four JSON files in `linuxdoctor/data/`, so it can also be reused by other front ends (for example a phone or desktop app).

## Contributing

New error messages, questions, commands and distro tips are very welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the data format and rules, and run the tests before opening a pull request:

```sh
python3 -m unittest discover -s tests
python tests/py2_check.py          # also on Python 2, if you have it
```

Please read the [Code of Conduct](CODE_OF_CONDUCT.md). Security reports: see [SECURITY.md](SECURITY.md).

## Support

Linux Doctor is free and open source. If it saved you time, you can support its development on [GitHub Sponsors](https://github.com/sponsors/ikramarshad) ❤ (one-time from $3 or monthly from $2). Sending a new error message with its fix, or telling a friend about it, helps just as much.

## License and credits

Linux Doctor is released under the [MIT License](LICENSE).

All explanations, fixes and recipes were written for this project in its own words; no man pages, websites or third-party datasets were copied. Linux distribution names are trademarks of their owners and are used only to say which systems are supported.

Commands are offered as help, without warranty. Read every command before you run it, especially with `sudo`, and keep backups.
