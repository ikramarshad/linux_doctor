"""Spotting commands that can destroy data or lock you out, before you run them."""

import re

# (pattern, level, warning). Level "stop" means almost never run this as written.
RULES = [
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
    (r"\bsudo\s+(apt|apt-get|dnf|yum)\s+(remove|purge|autoremove)\b.*\b(python3?|libc6|glibc|systemd|sudo|openssh|kernel|linux-image)\b",
     "stop", "Removes a core package. The system or its package tools may stop working."),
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
