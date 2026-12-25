# Linux Doctor

An offline Linux helper for the terminal. Paste an error and it tells you why it happened and how to fix it, step by step. Ask a question in plain words and it gives you the commands. Type a command name and it explains the options, with examples and danger warnings.

It needs **no internet, no AI model and no account**. Everything it knows is in three JSON files that ship with it, and it is searched on your own machine with plain Python (standard library only).

```
$ ldoc "E: Unable to locate package neofetch"
Problem: E: Unable to locate package neofetch
Why it happens
  apt does not know a package called 'neofetch'. Usually the package list is old, ...
How to fix it
  1. Refresh the package list first:
     $ sudo apt update
  2. Search for the right name:
     $ apt search neofetch | head -30
  ...
```

## What it knows

| Part | Count | Examples |
|---|---|---|
| Error fixes | 91 | command not found, permission denied, dpkg lock, unmet dependencies, NO_PUBKEY, dnf metadata, pacman keyring, no space left, read-only file system, segfault, OOM killed, missing shared library, bad interpreter (^M), systemd service failed, port in use, connection refused / timed out, DNS, SSL certificates, ssh publickey / host key changed, git push / auth / conflicts, pip externally-managed, docker.sock, SELinux denials, GRUB rescue, emergency mode, kernel panic, disk I/O errors, MySQL / PostgreSQL logins, CentOS end-of-life repos, Red Hat registration, leapp upgrade blockers, Kali keyring, Alpine apk ... |
| Commands | 155 (plus 110 other names that point to them) | files, text, permissions, users, processes, services, logs, disks, memory, network, ssh, archives, packages for every distro, firewall, SELinux, docker ... |
| Task recipes | 50 | free disk space, find big files, slow computer, RAM full, kill a frozen program, what uses a port, open a firewall port, no internet, Wi-Fi from the terminal, static IP, DNS, install / uninstall / update, services, run at boot, cron jobs, users, forgotten password, ssh keys, secure ssh, backups, archives, USB drives, bootable USB, disk health, logs, time zone, boot problems, temperature, EPEL, Red Hat upgrades (leapp), CentOS to Rocky/Alma, Kali tools ... |

| Distros | 27 | see below |

## Every distro, every Red Hat version

Linux Doctor finds out which Linux it runs on (from `/etc/os-release`, or `/etc/redhat-release` on old Red Hat / CentOS 6) and changes every command to fit that system and its version:

| System | What changes |
|---|---|
| Red Hat Enterprise Linux 6, CentOS 6 | `yum`; no systemd, so `service` + `chkconfig`; logs in `/var/log/messages`; firewall with `iptables` + `service iptables save`; time zone and hostname the old way |
| Red Hat 7, CentOS 7, Oracle Linux 7, Amazon Linux 2 | `yum` instead of `dnf`, `yum-config-manager`; systemd and firewalld |
| Red Hat 8, 9, 10 | `dnf`; EPEL from the Fedora URL and CodeReady Builder through `subscription-manager` |
| Rocky, AlmaLinux, Oracle 8 / 9 / 10, CentOS Stream | `dnf`; `epel-release`; `powertools` on 8, `crb` on 9 and 10 |
| Fedora, Amazon Linux 2023 | `dnf`; no EPEL needed (or available) |
| Ubuntu, Debian, Kali, Parrot, Mint, Pop!_OS, Zorin, elementary, Raspberry Pi OS | `apt`, ufw / nftables |
| Arch, Manjaro, EndeavourOS | `pacman` |
| openSUSE Leap / Tumbleweed, SLES | `zypper`, firewalld |
| Alpine | `apk`, OpenRC (`rc-service`, `rc-update`) |
| Gentoo, Void, NixOS | `emerge` / `xbps` + runit / `configuration.nix` |

`ldoc distro` shows what it found, the support status (for example "End of life June 30, 2024" on CentOS 7) and tips for that exact version. `ldoc distro kali` or `ldoc distro rhel6` shows the same for any other system, and `--distro rhel6` answers any question as if you were on that system. `--all-distros` shows the commands for every family.

Some everyday Roman Urdu words are understood too, for example `ldoc "disk bhar gaya"` or `ldoc "internet nahi chal raha"`.

## Use it

```sh
ldoc                                  # interactive: paste errors, ask questions, type command names
ldoc "how do I free disk space"       # ask a question
ldoc "bash: htop: command not found"  # paste an error
make 2>&1 | ldoc                      # send a command's output straight to the doctor
ldoc tar                              # explain a command (also: ldoc cmd tar)
ldoc explain "tar -xzvf site.tar.gz"  # explain every part of a command line, with danger check
ldoc check                            # quick read-only health check of this machine
ldoc distro                           # this system: version, support status, tips
ldoc distro centos7                   # the same for any distro and version
ldoc list commands|recipes|errors|distros
ldoc recipe disk-full                 # open one recipe by name
```

Options: `--distro NAME` (e.g. `rhel6`, `centos7`, `rocky9`, `kali`, `ubuntu22.04`, `alpine`), `--all-distros`, `--no-color`.

### Danger warnings

Every command Linux Doctor shows, and every line you give to `ldoc explain`, is checked against a list of risky patterns: `rm -rf /`, `dd of=/dev/sdX`, `mkfs`, `chmod -R 777`, piping a download into `sudo bash`, firewall flushes, removing core packages and more. Risky ones are marked **DANGER** or **Careful** with a plain explanation.

### Health check

`ldoc check` reads disk space and inodes, memory and swap, CPU load, zombie processes, failed systemd services, the size of `/var/log` and whether a reboot is pending. It changes nothing, and it points to the recipe that fixes each problem it finds.

## Install

It needs only Python, which is already installed on normal Ubuntu, Debian, Kali, Fedora, Red Hat, Rocky, Alma, Mint and openSUSE systems. It runs on Python 3, and also on the old Python 2.6 / 2.7 built into Red Hat and CentOS 6 and 7, so nothing extra has to be installed there. Very small container images (Docker `ubuntu`, `debian`, `fedora`, `alpine`) ship without Python; install `python3` in those first.

```sh
git clone https://github.com/ikramarshad/linux_doctor.git
cd linux_doctor
./install.sh                 # puts 'ldoc' in ~/.local/bin
# or for all users:
sudo ./install.sh --system   # puts 'ldoc' in /usr/local/bin
```

To try it without installing, run `./ldoc` from the folder. To remove it: `./install.sh --uninstall`.

`tools/build.sh` makes `dist/ldoc`, a single 100 KB file with all the knowledge inside. You can copy that one file to any machine (even one with no internet) and run it; it picks `python3`, Red Hat 8's `platform-python` or `python2` by itself.

## How it works

- **Errors**: each entry has regular expressions that recognise the message. Parts of the message, like a package or command name, are caught and placed into the fix (`sudo apt install htop`). Specific entries beat broad ones, so `Permission denied (publickey)` goes to the ssh fix, not the general file-permission fix. If no pattern matches, a word search finds the closest entry and says it is not certain.
- **Questions**: a small TF-IDF word search over each recipe's title, example questions and keywords, with simple stemming and a list of words that mean the same thing (including some Roman Urdu).
- **Commands**: looked up by name or alias. `explain` splits a command line and matches each flag against the option table, including joined flags like `-xzvf`.

All explanations are written in our own words, not copied from man pages.

## Add knowledge

The knowledge lives in `linuxdoctor/data/`:

- `errors.json`: `id`, `title`, `patterns` (regex, case-insensitive; groups become `{1}`, `{2}` in the text), `keywords`, `cause`, `steps`, optional `note`, `see`, `generic`.
- `recipes.json`: `id`, `title`, `questions` (example phrasings), `keywords`, optional `intro` / `warn`, `steps`, `see`.
- `distros.json`: `id`, `name`, `family`, `aliases`, `about`, and per version (or `default`): `pm`, `init`, `firewall`, `status`, `tips`.
- `commands.json`: `name`, `category`, `summary`, `usage`, `options`, `examples`, optional `about`, `subcommands`, `danger`, `install`, `aliases`, `keywords`, `see`.

A step is `{"do": "text", "cmd": "command"}`. `cmd` can also be one command per distro: `{"debian": "...", "rhel": "...", "arch": "...", "suse": "..."}`.

After a change, run the tests:

```sh
python3 -m unittest discover -s tests
```

They check that 64 real error messages and 41 questions land on the right answer, that 10 kinds of system are detected correctly (including CentOS 6 without os-release), that commands are adapted correctly for Red Hat 6/7/9/10, Rocky, Alma and Alpine, that every "see also" points to a real command, and that the danger checker flags risky lines and leaves safe ones alone.

Tested on real container images: CentOS 6 (Python 2.6), CentOS 7 and Oracle Linux 7 (Python 2.7), Amazon Linux 2, Rocky Linux 8 (platform-python 3.6) and 9, AlmaLinux 10, Ubuntu 24.04. Detection was also checked against the real `/etc/os-release` of Fedora, Debian 12, Kali and Alpine.
