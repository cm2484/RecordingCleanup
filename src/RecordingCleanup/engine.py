"""Independent, conservative retention engine. No Enigma2 imports."""
import os
import re
import stat
import time
import json
import tempfile
import subprocess
from collections import namedtuple

LOCAL_FS = {"ext2", "ext3", "ext4", "xfs", "btrfs"}
SIDECARS = (".meta", ".ap", ".sc", ".cuts")
MAX_RULES = 100
MIN_AGE_SECONDS = 3600

def unescape_mount(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), value)

def mount_identity(path):
    path = os.path.realpath(path)
    best = None
    with open("/proc/self/mountinfo", encoding="utf-8") as f:
        for line in f:
            a, b = line.rstrip("\n").split(" - ", 1)
            fields, rest = a.split(), b.split()
            target = unescape_mount(fields[4])
            if path == target or path.startswith(target.rstrip("/") + "/"):
                if best is None or len(target) >= len(best[0]):
                    best = (target, fields[2], rest[0], unescape_mount(rest[1]))
    if not best or best[0] == "/" or best[2] not in LOCAL_FS:
        raise ValueError("Kein lokales Aufnahme-Dateisystem (ext4/ext3/ext2/XFS/Btrfs)")
    target, dev, fs, source = best
    if not os.path.isdir(path) or not path.startswith("/media/"):
        raise ValueError("Nur vorhandene Aufnahmeordner unter /media/ sind erlaubt")
    major, minor = map(int, dev.split(":"))
    info = os.stat(path)
    if (os.major(info.st_dev), os.minor(info.st_dev)) != (major, minor):
        raise ValueError("Mount-Zuordnung hat sich geändert")
    # Require a persistent block UUID, not a volatile /dev/sdX name.
    uuid = None
    try:
        for name in os.listdir("/dev/disk/by-uuid"):
            s = os.stat("/dev/disk/by-uuid/" + name)
            if stat.S_ISBLK(s.st_mode) and (os.major(s.st_rdev), os.minor(s.st_rdev)) == (major, minor):
                uuid = name
                break
    except OSError:
        pass
    if not uuid and source.startswith("/dev/"):
        s = os.stat(source)
        if stat.S_ISBLK(s.st_mode) and (os.major(s.st_rdev), os.minor(s.st_rdev)) == (major, minor):
            try:
                uuid = subprocess.check_output(["blkid", "-s", "UUID", "-o", "value", source],
                                               stderr=subprocess.DEVNULL, timeout=3).decode().strip()
            except (OSError, subprocess.SubprocessError):
                pass
    if not uuid:
        raise ValueError("Dateisystem-UUID nicht ermittelbar; keine automatische Löschung")
    if path == target:
        raise ValueError("Bitte einen Serien-Unterordner statt des Mount-Stammverzeichnisses wählen")
    return uuid, info.st_dev

def validate_rule(rule):
    if not isinstance(rule, dict) or set(rule) != {"path", "uuid", "mode", "count", "days"}:
        raise ValueError("Ungültige Regel")
    if not isinstance(rule["path"], str) or not rule["path"].startswith("/media/"):
        raise ValueError("Ungültiger Pfad")
    if not isinstance(rule["uuid"], str) or not rule["uuid"]:
        raise ValueError("UUID fehlt")
    if rule["mode"] not in ("count", "age", "both"):
        raise ValueError("Ungültiger Modus")
    for key in ("count", "days"):
        if type(rule[key]) is not int or not 1 <= rule[key] <= 9999:
            raise ValueError("Anzahl/Tage müssen 1 bis 9999 sein")
    return rule

def new_rule(path, mode="count", count=5, days=30):
    path = os.path.realpath(path.strip())
    uuid, _ = mount_identity(path)
    return validate_rule(dict(path=path, uuid=uuid, mode=mode, count=count, days=days))

DEFAULT_DAILY_TIME = "02:00"

def validate_daily_time(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError("Bitte eine Uhrzeit im Format HH:MM (00:00–23:59) eingeben.")
    return value

def default_config():
    return {"enabled": False, "rules": [], "daily_time": DEFAULT_DAILY_TIME}

def load_config(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return default_config()
    if (not isinstance(data, dict) or set(data) not in ({"enabled", "rules"}, {"enabled", "rules", "daily_time"})
            or type(data["enabled"]) is not bool):
        raise ValueError("Ungültige Konfiguration")
    data.setdefault("daily_time", DEFAULT_DAILY_TIME)  # Migration from 1.0.0/1.0.1.
    validate_daily_time(data["daily_time"])
    rules = data["rules"]
    if not isinstance(rules, list) or len(rules) > MAX_RULES:
        raise ValueError("Ungültige Regelliste")
    for rule in rules:
        validate_rule(rule)
    if len({r["path"] for r in rules}) != len(rules):
        raise ValueError("Doppelte Ordnerregeln")
    return data

def save_config(path, data):
    # Atomic write; settings never partially overwritten.
    fd, tmp = tempfile.mkstemp(prefix=".recordingcleanup-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

Recording = namedtuple("Recording", "name stamp members fingerprints")

def fingerprint(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def recording_time(dirfd, name, fallback, now):
    # Enigma2 .meta line 4 holds recording start (epoch).
    try:
        fd = os.open(name + ".meta", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dirfd)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return fallback
            lines = [f.readline(65536) for _ in range(4)]
        value = int(lines[3].strip())
        if 946684800 <= value <= now + 60:
            return float(value)
    except (OSError, ValueError):
        pass
    return fallback

def enumerate_recordings(dirfd, now):
    names = set(os.listdir(dirfd))
    result = []
    for name in sorted(names):
        if not name.endswith(".ts") or name.startswith("."):
            continue
        s = os.stat(name, dir_fd=dirfd, follow_symlinks=False)
        if not stat.S_ISREG(s.st_mode):
            continue
        # Exact sidecar names; never wildcard unrelated files.
        members = [name] + [name + suf for suf in SIDECARS]
        members += [name[:-3] + ".eit", name[:-3] + ".txt"]
        members += sorted(n for n in names if re.fullmatch(re.escape(name) + r"\.[0-9]{3}", n))
        kept, sigs = [], []
        valid = True
        for member in members:
            if member not in names:
                continue
            st = os.stat(member, dir_fd=dirfd, follow_symlinks=False)
            if not stat.S_ISREG(st.st_mode) or st.st_dev != s.st_dev or st.st_nlink != 1:
                valid = False
                break
            kept.append(member)
            sigs.append(fingerprint(st))
        if valid:
            result.append(Recording(name, recording_time(dirfd, name, s.st_mtime, now), tuple(kept), tuple(sigs)))
    return sorted(result, key=lambda x: (x.stamp, x.name), reverse=True)

def choose(recordings, rule, now):
    candidates = []
    for index, rec in enumerate(recordings):
        excess = index >= rule["count"]
        old = rec.stamp <= now - rule["days"] * 86400
        remove = (excess if rule["mode"] == "count" else old if rule["mode"] == "age" else excess or old)
        # Keep recently modified recordings and sidecars regardless of policy.
        if remove and all(sig[3] / 1e9 <= now - MIN_AGE_SECONDS and sig[4] / 1e9 <= now - MIN_AGE_SECONDS for sig in rec.fingerprints):
            candidates.append(rec)
    return list(reversed(candidates))

def open_rule(rule):
    validate_rule(rule)
    path = rule["path"]
    if os.path.realpath(path) != path:
        raise ValueError("Pfad verweist inzwischen auf einen anderen Ordner")
    uuid, dev = mount_identity(path)
    if uuid != rule["uuid"]:
        raise ValueError("Falsche Festplatte: UUID stimmt nicht überein")
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    if os.fstat(fd).st_dev != dev:
        os.close(fd)
        raise ValueError("Mount hat sich geändert")
    return fd

def scan(rule, now=None):
    if now is None:
        now = time.time()
    fd = open_rule(rule)
    try:
        recs = enumerate_recordings(fd, now)
        return len(recs), choose(recs, rule, now)
    finally:
        os.close(fd)

def still_current(dirfd, rec):
    try:
        return all(fingerprint(os.stat(n, dir_fd=dirfd, follow_symlinks=False)) == s
                   for n, s in zip(rec.members, rec.fingerprints))
    except OSError:
        return False

def any_open(rec):
    # Compare device + inode against open file descriptors (including other processes).
    targets = {(s[0], s[1]) for s in rec.fingerprints}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            fds = os.listdir("/proc/" + pid + "/fd")
        except FileNotFoundError:
            continue
        except PermissionError:
            return True
        for fd in fds:
            try:
                s = os.stat("/proc/" + pid + "/fd/" + fd)
            except FileNotFoundError:
                continue
            except PermissionError:
                return True
            except OSError:
                continue
            if (s.st_dev, s.st_ino) in targets:
                return True
    return False

def apply(rule, idle, log, now=None):
    """Delete eligible recordings only after revalidating their identity and idle state."""
    if now is None:
        now = time.time()
    if not idle():
        return 0
    fd = open_rule(rule)
    count = 0
    try:
        recs = enumerate_recordings(fd, now)
        for rec in choose(recs, rule, now):
            if not idle():
                break
            if not still_current(fd, rec) or any_open(rec):
                log("Übersprungen (geändert/offen): " + rec.name)
                continue
            # Ensure no new split part or sidecar appeared since planning.
            current = set(os.listdir(fd))
            matching = {n for n in current if n == rec.name or n in [rec.name + s for s in SIDECARS]
                        or n in (rec.name[:-3] + ".eit", rec.name[:-3] + ".txt")
                        or re.fullmatch(re.escape(rec.name) + r"\.[0-9]{3}", n)}
            if matching != set(rec.members):
                log("Übersprungen (Dateisatz geändert): " + rec.name)
                continue
            # Recheck mount identity and directory inode, then unlink via pinned fd.
            check = open_rule(rule)
            try:
                if fingerprint(os.fstat(check))[:2] != fingerprint(os.fstat(fd))[:2]:
                    raise ValueError("Ordner wurde ersetzt")
            finally:
                os.close(check)
            if not idle() or not still_current(fd, rec):
                continue
            log("Lösche: " + rule["path"] + "/" + rec.name)
            # Remove main file first. Stop on any error rather than proceeding blindly.
            for member in rec.members:
                os.unlink(member, dir_fd=fd)
            count += 1
        return count
    finally:
        os.close(fd)
