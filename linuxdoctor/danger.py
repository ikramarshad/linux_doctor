"""Spotting commands that can destroy data or lock you out, before you run them."""

import re

# (pattern, level, warning). Level "stop" means almost never run this as written.
# Packages whose removal breaks the system or its package manager.
CORE_PACKAGES = (r"python|python2|python3|python3-libs|glibc|libc6|libc|systemd|systemd-libs|sudo|"
                 r"openssh|openssh-server|openssh-clients|kernel|kernel-core|linux-image-[\w.-]+|linux|"
                 r"rpm|yum|dnf|apt|dpkg|pacman|zypper|bash|coreutils|util-linux|grub|grub2|grub2-common|"
                 r"grub-pc|grub-efi[\w-]*|shim[\w-]*|selinux-policy|selinux-policy-targeted|base|base-files|"
                 r"filesystem|libselinux|pam|openssl-libs|ca-certificates")
REMOVE = (r"(?:apt(?:-get)?\s+(?:-\S+\s+)*(?:remove|purge|autoremove)|dnf\s+(?:-\S+\s+)*(?:remove|erase)"
          r"|yum\s+(?:-\S+\s+)*(?:remove|erase)|zypper\s+(?:-\S+\s+)*(?:rm|remove)|pacman\s+-R\w*"
          r"|rpm\s+(?:-\S+\s+)*-e\w*|apk\s+del|emerge\s+(?:-\S+\s+)*(?:--unmerge|-C)|xbps-remove)")
SYSTEM_DIRS = r"/(?:etc|usr|boot|bin|sbin|lib|lib32|lib64|var|opt|root|home|sys|proc|dev|srv|run)"

RULES = [
    (r"\b" + REMOVE + r"\b[^;&|]*?(?<![\w.-])(?:" + CORE_PACKAGES + r")(?![\w.-])", "stop",
     "Removes a core package. The system, its package manager, sudo or remote login may stop working "
     "(on Red Hat 7, removing python breaks yum itself)."),
    (r"\brpm\s+[^;&|]*--nodeps", "stop",
     "--nodeps skips the safety check of what depends on the package; other programs can break."),
    (r"\bfind\s+(?:/|" + SYSTEM_DIRS + r")/?\s[^;&|]*-delete", "stop",
     "Deletes matching files across the whole system or a system folder. Run it once without -delete to see the list first."),
    (r"\bfind\s[^;&|]*-delete", "careful",
     "Deletes everything it matches. Run it once without -delete to check the list."),
    (r"\brm\s+(?:-\S+\s+)*-\w*[rR]\w*\s+(?:-\S+\s+)*" + SYSTEM_DIRS + r"/?\*?(?:\s|$)", "stop",
     "Deletes a top-level system folder. The system will not work or boot afterwards."),
    (r"\bchmod\s+(?:-\S+\s+)*-\w*R\w*\s+(?:-\S+\s+)*(?:0?777|a\+rwx|o\+w)\s+(?:/|" + SYSTEM_DIRS + r")/?(?:\s|$)", "stop",
     "Opens a whole system folder for anyone to change. sudo, ssh and services refuse to work and it is a security hole."),
    (r"\bchown\s+(?:-\S+\s+)*-\w*R\w*\s+(?:-\S+\s+)*\S+\s+(?:/|" + SYSTEM_DIRS + r")/?(?:\s|$)", "stop",
     "Changes the owner of a whole system folder; sudo, ssh and many services stop working."),
    (r"\bsystemctl\s+(?:disable|stop|mask)\s+(?:--now\s+)?(?:sshd?|sshd?\.service|NetworkManager|network|networking)\b", "careful",
     "On a remote server this can cut your own connection, and you may not get back in."),
    (r"\bservice\s+(?:sshd?|network)\s+stop\b|\bchkconfig\s+sshd?\s+off\b", "careful",
     "On a remote server this can cut your own connection, and you may not get back in."),
    (r"\bsetenforce\s+0\b|SELINUX=disabled|SELINUX=permissive", "careful",
     "Turns off SELinux protection. Use it only for a quick test and turn it back on (setenforce 1); fix labels instead."),
    (r"\brm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r|-r\s+-f|-f\s+-r|--recursive\s+--force|--force\s+--recursive)[a-z-]*\s+(/|/\*|~|~/|\$home|\*)(\s|$)",
     "stop", "Deletes everything under / or your home folder, with no undo and no questions."),
    (r"--no-preserve-root", "stop", "Removes the safety lock that stops rm from wiping the whole system."),
    (r"\brm\s+-[a-z]*r", "careful",
     "Deletes folders and everything in them. There is no recycle bin. Check the path twice, "
     "or run 'ls' on it first."),
    (r"\bdd\b.*\bof=/dev/(sd[a-z]|nvme\d|hd[a-z]|mmcblk\d|vd[a-z])", "stop",
     "Writes straight onto a whole disk. A wrong of= wipes that disk. Check the target with 'lsblk' first."),
    (r"\bmkfs(\.\w+)?\b", "stop",
     "Formats a partition: every file on it is erased. Check the device name with 'lsblk' first."),
    (r"\b(fdisk|parted|gdisk|sfdisk|wipefs)\b", "careful",
     "Changes the partition table. A mistake can make a disk unreadable. Back up first."),
    (r":\(\)\s*\{\s*:\|:&\s*\};:", "stop", "A fork bomb: it starts copies of itself until the machine freezes."),
    (r"\bchmod\s+(-[a-z]*r[a-z]*\s+)?(0?777|a\+rwx)\s+/(\s|$)", "stop",
     "Makes every file on the system writable by anyone. This breaks sudo and ssh and is a security hole."),
    (r"\bchmod\s+(-[a-z]*r[a-z]*\s+)?(0?777|a\+rwx)", "careful",
     "777 lets every user change or replace these files. Use 755 for folders and 644 for files instead."),
    (r"\bchown\s+-[a-z]*r[a-z]*\s+\S+\s+/(\s|$)", "stop",
     "Changes the owner of every file on the system; sudo and many services stop working."),
    (r"(curl|wget)\b[^|]*\|\s*(sudo\s+)?(ba|z)?sh\b", "careful",
     "Runs a script from the internet without reading it. Download it, read it, then run it."),
    (r">\s*/dev/(sd[a-z]|nvme\d|hd[a-z])", "stop", "Writes over a raw disk and destroys its data."),
    (r">\s*/etc/(passwd|shadow|sudoers|fstab)\b", "stop",
     "Overwrites a core system file. A single > empties it first; you may not be able to log in or boot."),
    (r"\bmv\s+\S+\s+/dev/null", "stop", "Moving a file to /dev/null destroys the file."),
    (r"\bshred\b", "careful", "Overwrites the file so it can never be recovered."),
    (r"\b(shutdown|poweroff|halt|reboot|init\s+[06])\b", "careful",
     "Turns off or restarts the machine. On a remote server make sure you can get back in."),
    (r"\b(iptables\s+-F|ufw\s+reset|nft\s+flush\s+ruleset)\b", "careful",
     "Clears firewall rules. On a remote server this can also cut your own ssh connection."),
    (r"\bkill\s+-9\s+-1\b|\bkillall5\b|\bpkill\s+-9\s+-u\s+root\b", "stop",
     "Kills every process you can reach, which usually logs you out or crashes the system."),
    (r"\buserdel\s+-r\b", "careful", "Deletes the user and their whole home folder."),
    (r"\bcrontab\s+-r\b", "careful", "Deletes your whole crontab at once, with no confirmation. Use crontab -l > backup first."),
    (r"\bgit\s+(reset\s+--hard|clean\s+-[a-z]*f)", "careful", "Throws away uncommitted work for good."),
    (r"\bsed\s+-i\b.*\s/etc/", "careful", "Edits a system file in place. Copy it first: cp file file.bak"),
    (r"\bpasswd\s+-d\b", "careful", "Removes the password, so anyone can log in to that account."),
]

COMPILED = [(re.compile(p, re.IGNORECASE), lvl, msg) for p, lvl, msg in RULES]


def check(command_line):
    """Return a list of (level, warning) for a command line. Most severe first."""
    found = []
    seen = set()
    for rx, lvl, msg in COMPILED:
        if rx.search(command_line) and msg not in seen:
            found.append((lvl, msg))
            seen.add(msg)
    # A 'careful' rm rule duplicates a 'stop' rm rule; keep only the stop one.
    if any(m.startswith("Deletes everything") or "safety lock" in m for _, m in found):
        found = [f for f in found if not f[1].startswith("Deletes folders")]
    found.sort(key=lambda f: 0 if f[0] == "stop" else 1)
    return found
