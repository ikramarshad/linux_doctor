"""Checks that common inputs land on the right answer. Run: python3 -m unittest"""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from linuxdoctor import danger  # noqa: E402
from linuxdoctor.cli import Doctor, Style  # noqa: E402
from linuxdoctor.knowledge import Knowledge  # noqa: E402
from linuxdoctor.system import adapt, pick_command  # noqa: E402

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
    ("Could not retrieve mirrorlist http://mirrorlist.centos.org/?release=7&arch=x86_64 error was 14: curl#6", "centos-eol-repos", []),
    ("Error: Failed to download metadata for repo 'appstream': Cannot prepare internal mirrorlist: No URLs in mirrorlist", "centos-eol-repos", []),
    ("This system is not registered with an entitlement server. You can use subscription-manager to register.", "rhel-not-registered", []),
    ("W: GPG error: http://http.kali.org/kali kali-rolling InRelease: NO_PUBKEY ED444FF07D8D0BF6", "kali-keyring", []),
    ("bash: systemctl: command not found", "systemctl-missing", []),
    ("bash: python: command not found", "python-not-found-rhel", []),
    ("ERROR: unable to select packages:\n  htop2 (no such package):", "apk-errors", []),
    ("Error: Cannot retrieve repository metadata (repomd.xml) for repository: epel.", "yum-repomd", []),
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
    ("which linux version am i using", "which-distro"),
    ("show hardware info", "system-info"),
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
    ("centos 7 yum not working", "centos-eol-repos"),
    ("convert centos to rocky", "migrate-centos"),
    ("upgrade rhel 8 to 9", "upgrade-rhel"),
    ("enable epel", "enable-epel"),
    ("register rhel", "rhel-register"),
    ("install kali tools", "kali-tools"),
    ("which red hat version am i using", "which-distro"),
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
        self.assertGreaterEqual(len(KB.errors), 90)
        self.assertGreaterEqual(len(KB.distros.entries), 25)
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
    STOP = ["dnf remove python3", "yum remove python", "pacman -Rns systemd", "zypper rm glibc",
            "rpm -e --nodeps glibc", "find / -delete", "find / -name '*.log' -delete",
            "sudo chown -R user /usr", "apt purge openssh-server", "rm -rf /etc", "sudo rm -rf /usr/",
            "rm -rf /boot", "chmod -R 777 /etc", "sudo apt-get remove -y sudo"]
    CAREFUL = ["systemctl disable sshd", "sudo systemctl stop sshd", "setenforce 0",
               "find . -name '*.tmp' -delete", "rm -rf ./build"]
    SAFE = ["sudo apt install python3-pip", "dnf remove python3-pip", "sudo apt remove vlc", "chmod 755 site"]

    def test_stop_level(self):
        for line in self.STOP:
            with self.subTest(line=line):
                found = danger.check(line)
                self.assertTrue(found)
                self.assertEqual(found[0][0], "stop")

    def test_careful_level(self):
        for line in self.CAREFUL:
            with self.subTest(line=line):
                found = danger.check(line)
                self.assertTrue(found)
                self.assertEqual(found[0][0], "careful")

    def test_not_flagged(self):
        for line in self.SAFE:
            with self.subTest(line=line):
                self.assertFalse(danger.check(line))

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
    def run_doc(self, text, distro="ubuntu24.04"):
        out = io.StringIO()
        Doctor(Style(False), KB.distros.from_spec(distro), out=out, kb=KB).answer(text)
        return out.getvalue()

    def test_distro_commands(self):
        self.assertIn("sudo dnf install htop", self.run_doc("bash: htop: command not found", "rocky9"))
        self.assertIn("sudo yum install htop", self.run_doc("bash: htop: command not found", "centos7"))
        self.assertIn("sudo pacman -S htop", self.run_doc("bash: htop: command not found", "arch"))
        self.assertIn("apk add htop", self.run_doc("bash: htop: command not found", "alpine"))
        self.assertIn("sudo apt update && sudo apt install htop", self.run_doc("bash: htop: command not found", "kali"))

    def test_command_lookup(self):
        self.assertIn("pack and unpack", self.run_doc("tar"))


def fake_root(files):
    import tempfile
    root = tempfile.mkdtemp()
    os.mkdir(os.path.join(root, "etc"))
    for name, text in files.items():
        with open(os.path.join(root, "etc", name), "w") as fh:
            fh.write(text)
    return root + "/"


class Detection(unittest.TestCase):
    CASES = [
        ({"os-release": 'NAME="Rocky Linux"\nID="rocky"\nID_LIKE="rhel centos fedora"\nVERSION_ID="9.4"\n'}, "rocky", "dnf", "systemd"),
        ({"os-release": 'NAME="CentOS Linux"\nID="centos"\nVERSION_ID="7"\n'}, "centos", "yum", "systemd"),
        ({"redhat-release": "CentOS release 6.10 (Final)\n"}, "centos", "yum", "sysv"),
        ({"redhat-release": "Red Hat Enterprise Linux Server release 6.10 (Santiago)\n"}, "rhel", "yum", "sysv"),
        ({"os-release": 'NAME="Red Hat Enterprise Linux"\nID="rhel"\nVERSION_ID="10.0"\n'}, "rhel", "dnf", "systemd"),
        ({"os-release": 'NAME="CentOS Stream"\nID="centos"\nVERSION_ID="9"\n'}, "centos-stream", "dnf", "systemd"),
        ({"os-release": 'PRETTY_NAME="Kali GNU/Linux Rolling"\nID=kali\nID_LIKE=debian\nVERSION_ID="2025.4"\n'}, "kali", "apt", "systemd"),
        ({"os-release": 'NAME="Amazon Linux"\nID="amzn"\nVERSION_ID="2"\n'}, "amzn", "yum", "systemd"),
        ({"os-release": 'NAME="Alpine Linux"\nID=alpine\nVERSION_ID=3.21.0\n'}, "alpine", "apk", "openrc"),
        ({"os-release": 'NAME="SomeNewDistro"\nID=newdistro\nID_LIKE="ubuntu debian"\n'}, None, "apt", "systemd"),
    ]

    def test_detect(self):
        for files, want_id, pm, init in self.CASES:
            with self.subTest(files=files):
                system = KB.distros.detect(fake_root(files))
                self.assertEqual(system.id, want_id)
                self.assertEqual(system.pm, pm)
                self.assertEqual(system.init, init)


class Adapting(unittest.TestCase):
    def a(self, line, spec):
        return adapt(line, KB.distros.from_spec(spec))

    def test_rhel6_services(self):
        self.assertEqual(self.a("sudo systemctl restart nginx", "rhel6"), "sudo service nginx restart")
        self.assertEqual(self.a("sudo systemctl enable --now sshd", "centos6"),
                         "sudo chkconfig sshd on && sudo service sshd start")
        self.assertEqual(self.a("sudo systemctl daemon-reload && sudo systemctl restart myapp", "rhel6"),
                         "sudo service myapp restart")
        self.assertIn("/var/log/messages", self.a("journalctl -u nginx -b --no-pager | tail -50", "rhel6"))

    def test_rhel6_firewall(self):
        out = self.a("sudo firewall-cmd --add-port=8080/tcp --permanent && sudo firewall-cmd --reload", "rhel6")
        self.assertEqual(out, "sudo iptables -I INPUT -p tcp --dport 8080 -j ACCEPT && sudo service iptables save")

    def test_yum_on_7(self):
        self.assertEqual(self.a("sudo dnf upgrade --refresh", "rhel7"), "sudo yum update")
        self.assertEqual(self.a("dnf provides '*/bin/dig'", "centos7"), "yum provides '*/bin/dig'")
        self.assertEqual(self.a("sudo dnf install htop", "rhel9"), "sudo dnf install htop")

    def test_repos(self):
        self.assertIn("epel-release-latest-9", self.a("sudo dnf install epel-release", "rhel9"))
        self.assertEqual(self.a("sudo dnf install epel-release", "rocky9"), "sudo dnf install epel-release")
        self.assertIn("powertools", self.a("sudo dnf config-manager --set-enabled crb", "almalinux8"))
        self.assertIn("codeready-builder-for-rhel-10", self.a("sudo dnf config-manager --set-enabled crb", "rhel10"))

    def test_old_rhel_flags(self):
        self.assertEqual(self.a("sudo dd if=a.iso of=/dev/sdX bs=4M status=progress conv=fsync", "rhel6"),
                         "sudo dd if=a.iso of=/dev/sdX bs=4M conv=fsync")
        self.assertIn("status=progress", self.a("sudo dd if=a.iso of=/dev/sdX bs=4M status=progress", "centos7"))
        self.assertIn("package-cleanup --leaves", self.a("sudo dnf clean all && sudo dnf autoremove", "rhel6"))
        self.assertEqual(self.a("sudo dnf clean all && sudo dnf autoremove", "centos7"),
                         "sudo yum clean all && sudo yum autoremove")
        self.assertEqual(self.a("sudo dmesg -T | tail -20", "centos6"), "sudo dmesg | tail -20")
        self.assertEqual(self.a("sudo findmnt --verify && sudo mount -a", "rhel7"), "sudo mount -a")
        self.assertEqual(self.a("ip -br addr", "centos7"), "ip addr")
        self.assertEqual(self.a("ssh-keygen -t ed25519", "rhel6"), "ssh-keygen -t rsa -b 4096")
        self.assertNotIn("resolvectl", self.a("resolvectl status | grep -i 'dns servers'", "rocky9"))

    def test_epel_hint(self):
        from linuxdoctor.system import epel_hint
        self.assertIn("enable-epel", epel_hint("sudo yum install htop", KB.distros.from_spec("centos7")))
        self.assertIsNone(epel_hint("sudo dnf install htop", KB.distros.from_spec("fedora")))
        self.assertIsNone(epel_hint("sudo dnf install nginx", KB.distros.from_spec("rocky9")))

    def test_openrc(self):
        self.assertEqual(self.a("sudo systemctl enable --now nginx", "alpine"),
                         "sudo rc-update add nginx && sudo rc-service nginx start")

    def test_all_distros_lists_every_family(self):
        cmd = {"debian": "apt x", "rhel": "dnf x", "arch": "pacman x", "suse": "zypper x"}
        self.assertEqual(len(pick_command(cmd, None, all_distros=True)), 4)


class Ascii(unittest.TestCase):
    def test_data_is_ascii(self):
        # Keeps output safe on old terminals and Python 2.
        import glob
        for path in glob.glob(os.path.join(os.path.dirname(__file__), "..", "linuxdoctor", "data", "*.json")):
            with open(path, "rb") as fh:
                fh.read().decode("ascii")


if __name__ == "__main__":
    unittest.main()
