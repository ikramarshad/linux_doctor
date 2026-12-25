"""Checks that common inputs land on the right answer. Run: python3 -m unittest"""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from linuxdoctor import danger  # noqa: E402
from linuxdoctor.cli import Doctor, Style  # noqa: E402
from linuxdoctor.knowledge import Knowledge, detect_family  # noqa: E402

KB = Knowledge()

ERRORS = [
    ("bash: htop: command not found", "command-not-found", ["htop"]),
    ("Command 'neofetch' not found, but can be installed with:", "command-not-found", ["neofetch"]),
    ("E: Unable to locate package neofetch", "apt-unable-locate", ["neofetch"]),
    ("E: Could not get lock /var/lib/dpkg/lock-frontend. It is held by process 1234 (apt)", "dpkg-lock", []),
    ("E: dpkg was interrupted, you must manually run 'sudo dpkg --configure -a' to correct the problem.", "dpkg-interrupted", []),
    ("The following packages have unmet dependencies:\n libfoo : Depends: libbar (>= 2) but it is not going to be installed", "apt-broken-deps", []),
    ("W: GPG error: https://repo ... NO_PUBKEY 4EB27DB2A3B88B8B", "apt-gpg-key", []),
    ("Error: Unable to find a match: htop", "dnf-no-match", []),
    ("No match for argument: nginxx", "dnf-no-match", ["nginxx"]),
    ("error: failed to synchronize all databases (unable to lock database)", "pacman-lock", []),
    ("cp: error writing 'big.iso': No space left on device", "disk-full", []),
    ("touch: cannot touch 'x': Read-only file system", "read-only-fs", []),
    ("umount: /mnt: target is busy.", "device-busy", []),
    ("Segmentation fault (core dumped)", "segfault", []),
    ("./app: error while loading shared libraries: libssl.so.1.1: cannot open shared object file: No such file or directory", "shared-library-missing", ["libssl.so.1.1"]),
    ("bash: ./run.sh: /bin/bash^M: bad interpreter: No such file or directory", "bad-interpreter", []),
    ("bash: ./tool: cannot execute binary file: Exec format error", "exec-format-error", []),
    ("bash: ./deploy.sh: Permission denied", "permission-denied-file", ["./deploy.sh"]),
    ("ali is not in the sudoers file.  This incident will be reported.", "sudoers", []),
    ("Job for nginx.service failed because the control process exited with error code.", "service-failed", ["nginx"]),
    ("Failed to start foo.service: Unit foo.service not found.", "unit-not-found", ["foo.service"]),
    ("System has not been booted with systemd as init system (PID 1). Can't operate.", "systemd-not-running", []),
    ("Error: listen EADDRINUSE: address already in use :::3000", "address-in-use", []),
    ("nginx: [emerg] bind() to 0.0.0.0:80 failed (98: Address already in use)", "nginx-config", []),
    ("ssh: connect to host 10.0.0.5 port 22: Connection refused", "connection-refused", []),
    ("ssh: connect to host example.com port 22: Connection timed out", "connection-timed-out", []),
    ("curl: (6) Could not resolve host: exampel.com", "dns-resolve", ["exampel.com"]),
    ("curl: (60) SSL certificate problem: unable to get local issuer certificate", "ssl-cert", []),
    ("ali@10.0.0.5: Permission denied (publickey).", "ssh-permission-denied", []),
    ("@@@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @@@", "ssh-host-key-changed", []),
    ("Permissions 0644 for '/home/ali/.ssh/id_rsa' are too open.", "ssh-key-permissions", ["/home/ali/.ssh/id_rsa"]),
    ("fatal: not a git repository (or any of the parent directories): .git", "git-not-repo", []),
    ("remote: Support for password authentication was removed on August 13, 2021.", "git-auth", []),
    (" ! [rejected]        main -> main (fetch first)\nerror: failed to push some refs", "git-push-rejected", []),
    ("CONFLICT (content): Merge conflict in app.py", "git-merge-conflict", ["app.py"]),
    ("error: externally-managed-environment", "pip-externally-managed", []),
    ("ModuleNotFoundError: No module named 'requests'", "python-module-missing", ["requests"]),
    ("npm ERR! code EACCES", "npm-eacces", []),
    ("permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock", "docker-socket", []),
    ("grub rescue>", "grub-rescue", []),
    ("You are in emergency mode. After logging in, type \"journalctl -xb\"", "emergency-mode", []),
    ("Kernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0)", "kernel-panic", []),
    ("blk_update_request: I/O error, dev sda, sector 1234", "io-error", []),
    ("bash: /usr/bin/rm: Argument list too long", "argument-list-too-long", []),
    ("Out of memory: Killed process 4242 (java)", "oom-killed", []),
    ("System limit for number of file watchers reached", "inotify-watches", []),
    ("rm: cannot remove 'photos': Is a directory", "is-a-directory", []),
    ("NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.", "nvidia-driver", []),
    ("ERROR 1045 (28000): Access denied for user 'root'@'localhost' (using password: YES)", "mysql-access-denied", []),
    ("psql: error: FATAL:  Peer authentication failed for user \"app\"", "postgres-peer", []),
    ("type=AVC msg=audit(1234): avc:  denied  { read } for pid=1 comm=\"httpd\"", "selinux-denied", []),
    ("Failed to download metadata for repo 'appstream': Cannot download repomd.xml", "dnf-repo-metadata", []),
    ("gzip: stdin: not in gzip format\ntar: Child returned status 1", "tar-errors", []),
    ("bash: syntax error near unexpected token `fi'", "syntax-error-bash", []),
    ("fatal error: Python.h: No such file or directory", "make-not-found", []),
    ("Temporary failure resolving 'archive.ubuntu.com'", "apt-temp-resolve", ["archive.ubuntu.com"]),
]

QUESTIONS = [
    ("how do I free disk space", "disk-full"),
    ("disk bhar gaya hai", "disk-full"),
    ("my computer is very slow", "slow-system"),
    ("system bohat slow hai", "slow-system"),
    ("find large files", "find-large-files"),
    ("what is using port 80", "port-in-use"),
    ("internet not working", "no-internet"),
    ("internet nahi chal raha", "no-internet"),
    ("how to kill a frozen program", "kill-process"),
    ("install software", "install-software"),
    ("uninstall a program", "uninstall-software"),
    ("update all packages", "update-system"),
    ("run script every day at 2am", "schedule-job"),
    ("create a new user with sudo", "add-user"),
    ("forgot root password", "reset-password"),
    ("what does chmod 755 mean", "permissions-basics"),
    ("passwordless ssh login", "ssh-key-setup"),
    ("how to extract tar.gz", "extract-archive"),
    ("search text inside files", "search-text-in-files"),
    ("mount usb drive", "mount-usb"),
    ("make bootable usb from iso", "bootable-usb"),
    ("is my ssd failing", "check-disk-health"),
    ("which linux version am i using", "system-info"),
    ("change timezone", "change-timezone"),
    ("set static ip", "static-ip"),
    ("what is my ip", "my-ip"),
    ("open port 8080 in firewall", "open-port-firewall"),
    ("ram is full", "memory-full"),
    ("run my app at boot as a service", "create-service"),
    ("logs taking too much space", "big-logs"),
    ("cpu temperature too hot", "cpu-temperature"),
    ("keep command running after ssh disconnect", "run-in-background"),
    ("linux not booting", "boot-problem"),
]


class ErrorMatching(unittest.TestCase):
    def test_errors(self):
        for text, want, groups in ERRORS:
            with self.subTest(text=text):
                hits = KB.match_errors(text)
                self.assertTrue(hits, "no match")
                self.assertEqual(hits[0][1]["id"], want)
                if groups:
                    self.assertEqual(hits[0][2][: len(groups)], groups)


class QuestionMatching(unittest.TestCase):
    def test_questions(self):
        for text, want in QUESTIONS:
            with self.subTest(text=text):
                hits = KB.match_recipes(text)
                self.assertTrue(hits, "no match")
                self.assertEqual(hits[0][1]["id"], want)


class Data(unittest.TestCase):
    def test_sizes(self):
        self.assertGreaterEqual(len(KB.errors), 80)
        self.assertGreaterEqual(len(KB.commands), 150)
        self.assertGreaterEqual(len(KB.recipes), 40)

    def test_see_also_points_to_real_commands(self):
        for item in KB.errors + KB.recipes + KB.commands:
            for name in item.get("see", []):
                self.assertIsNotNone(KB.command(name), "%s -> %s" % (item.get("id", item.get("name")), name))

    def test_every_step_has_text(self):
        for item in KB.errors + KB.recipes:
            for step in item["steps"]:
                self.assertTrue(step["do"].strip())


class Danger(unittest.TestCase):
    def test_flags(self):
        for line in ["rm -rf /", "sudo rm -rf ~", "dd if=x.iso of=/dev/sda", "mkfs.ext4 /dev/sdb1",
                     "chmod -R 777 /", ":(){ :|:& };:", "curl http://x | sudo bash"]:
            with self.subTest(line=line):
                self.assertTrue(danger.check(line))

    def test_safe(self):
        for line in ["ls -la", "tar -xf a.tar.gz", "df -h", "grep -rn foo ."]:
            with self.subTest(line=line):
                self.assertFalse(danger.check(line))


class Output(unittest.TestCase):
    def run_doc(self, text, family="debian"):
        out = io.StringIO()
        Doctor(Style(False), family, out=out).answer(text)
        return out.getvalue()

    def test_distro_commands(self):
        self.assertIn("sudo dnf install htop", self.run_doc("bash: htop: command not found", "rhel"))
        self.assertIn("sudo pacman -S htop", self.run_doc("bash: htop: command not found", "arch"))

    def test_command_lookup(self):
        self.assertIn("pack and unpack", self.run_doc("tar"))

    def test_detect_family(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            fh.write('ID="rocky"\nID_LIKE="rhel centos fedora"\n')
        try:
            self.assertEqual(detect_family(fh.name), "rhel")
        finally:
            os.unlink(fh.name)


if __name__ == "__main__":
    unittest.main()
