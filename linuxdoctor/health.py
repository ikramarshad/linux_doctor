"""'ldoc check': a quick, read-only look at the machine.

Nothing here changes the system. It reads /proc, asks the kernel for disk
numbers and, if present, asks systemd which services failed.
"""

import io
import os
import subprocess

SKIP_FS = set(["proc", "sysfs", "devtmpfs", "devpts", "tmpfs", "cgroup", "cgroup2", "pstore",
           "securityfs", "debugfs", "tracefs", "configfs", "fusectl", "mqueue", "hugetlbfs",
           "bpf", "autofs", "binfmt_misc", "squashfs", "overlay", "nsfs", "ramfs", "efivarfs",
           "rpc_pipefs", "selinuxfs", "fuse.portal", "fuse.gvfsd-fuse"])


def _which(name):
    for d in os.environ.get("PATH", "/usr/bin:/bin").split(os.pathsep):
        path = os.path.join(d, name)
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def _cpu_count():
    try:
        import multiprocessing
        return multiprocessing.cpu_count()
    except (ImportError, NotImplementedError):
        return 1


def _open(path):
    return io.open(path, encoding="utf-8", errors="replace")


def _mounts():
    seen = set()
    try:
        with _open("/proc/mounts") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) < 3:
                    continue
                dev, mnt, fs = parts[0], parts[1].replace("\\040", " "), parts[2]
                if (fs in SKIP_FS and mnt != "/") or mnt.startswith(("/snap/", "/proc", "/sys", "/run/user")):
                    continue
                if dev in seen:
                    continue
                seen.add(dev)
                yield mnt, fs
    except OSError:
        yield "/", "?"


def _meminfo():
    info = {}
    try:
        with _open("/proc/meminfo") as fh:
            for line in fh:
                key, val = line.split(":", 1)
                info[key] = int(val.split()[0]) * 1024
    except (OSError, ValueError):
        pass
    return info


def _human(n):
    for unit in ("B", "K", "M", "G", "T"):
        if n < 1024 or unit == "T":
            return ("%.1f%s" % (n, unit)) if unit != "B" else "%d%s" % (n, unit)
        n /= 1024.0


def run_checks():
    """Return a list of findings: (status, title, detail, recipe_id or None).

    status is "ok", "warn" or "bad".
    """
    out = []

    # Disk space and inodes on each real filesystem.
    seen_fs = set()
    for mnt, fs in _mounts():
        try:
            st = os.statvfs(mnt)
        except OSError:
            continue
        sig = (st.f_blocks, st.f_files, st.f_fsid if hasattr(st, "f_fsid") else 0)
        if sig in seen_fs:
            continue
        seen_fs.add(sig)
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        used = (st.f_blocks - st.f_bfree) * st.f_frsize
        # Skip tiny helper mounts and huge network shares; they are not "your disk".
        if total < 1024 ** 3 or total >= 1024 ** 5 or fs.startswith(("nfs", "cifs", "fuse.sshfs", "9p")):
            continue
        pct = used * 100 // max(used + free, 1)
        status = "bad" if pct >= 95 else "warn" if pct >= 85 else "ok"
        out.append((status, "Disk %s" % mnt,
                    "%d%% used (%s free of %s)" % (pct, _human(free), _human(total)),
                    "disk-full" if status != "ok" else None))
        if st.f_files:
            ipct = (st.f_files - st.f_ffree) * 100 // st.f_files
            if ipct >= 85:
                out.append(("bad" if ipct >= 95 else "warn", "Inodes %s" % mnt,
                            "%d%% of file slots used: too many small files" % ipct, "inodes-full"))

    # Memory and swap.
    mem = _meminfo()
    if mem.get("MemTotal"):
        avail = mem.get("MemAvailable", mem.get("MemFree", 0))
        pct = 100 - avail * 100 // mem["MemTotal"]
        status = "bad" if pct >= 95 else "warn" if pct >= 85 else "ok"
        out.append((status, "Memory", "%d%% used (%s available of %s)"
                    % (pct, _human(avail), _human(mem["MemTotal"])),
                    "memory-full" if status != "ok" else None))
        if mem.get("SwapTotal"):
            used = mem["SwapTotal"] - mem.get("SwapFree", 0)
            spct = used * 100 // mem["SwapTotal"]
            if spct >= 50:
                out.append(("warn", "Swap", "%d%% of swap in use, the machine may feel slow" % spct,
                            "slow-system"))
        else:
            out.append(("ok", "Swap", "no swap set up (fine if RAM is enough)", None))

    # Load compared with CPU count.
    try:
        load1, load5, _ = os.getloadavg()
        cpus = _cpu_count()
        status = "bad" if load5 > cpus * 2 else "warn" if load5 > cpus else "ok"
        out.append((status, "CPU load", "%.2f over 5 min on %d CPU%s"
                    % (load5, cpus, "" if cpus == 1 else "s"),
                    "slow-system" if status != "ok" else None))
    except OSError:
        pass

    # Zombie processes.
    zombies = 0
    for pid in os.listdir("/proc") if os.path.isdir("/proc") else []:
        if pid.isdigit():
            try:
                with _open("/proc/%s/stat" % pid) as fh:
                    if fh.read().rsplit(")", 1)[1].split()[0] == "Z":
                        zombies += 1
            except (OSError, IndexError):
                pass
    if zombies:
        out.append(("warn", "Zombie processes", "%d found" % zombies, "zombie-process"))

    # Failed systemd services.
    if _which("systemctl") and os.path.isdir("/run/systemd/system"):
        try:
            proc = subprocess.Popen(["systemctl", "--failed", "--no-legend", "--plain"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    universal_newlines=True)
            stdout, _ = proc.communicate()
            failed = [l.split()[0] for l in stdout.splitlines() if l.strip()]
            if proc.returncode == 0:
                if failed:
                    out.append(("bad", "Failed services", ", ".join(failed[:6])
                                + (" ..." if len(failed) > 6 else ""), "service-failed"))
                else:
                    out.append(("ok", "Services", "no failed services", None))
        except (OSError, ValueError):
            pass

    # Big log folder.
    total = 0
    for root, _dirs, files in os.walk("/var/log"):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    if total > 2 * 1024 ** 3:
        out.append(("warn", "Logs", "/var/log is %s" % _human(total), "big-logs"))

    # Reboot needed after updates (Debian/Ubuntu marker).
    if os.path.exists("/var/run/reboot-required"):
        out.append(("warn", "Reboot", "updates are waiting for a restart", None))

    # Uptime, for information.
    try:
        with _open("/proc/uptime") as fh:
            secs = float(fh.read().split()[0])
        days = int(secs // 86400)
        out.append(("ok", "Uptime", "%d day%s %d h" % (days, "" if days == 1 else "s",
                                                     int(secs % 86400 // 3600)), None))
    except (OSError, ValueError):
        pass

    return out
