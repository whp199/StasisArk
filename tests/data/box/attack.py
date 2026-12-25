"""Runs inside a box and tries to get out. Prints, as JSON, everything that should not have worked."""

import ctypes
import json
import mmap
import os
import signal
import socket
import subprocess
import sys

host = json.loads(sys.argv[1])          # what the test really put up outside: paths, ports, socket names
got = []
libc = ctypes.CDLL(None, use_errno=True)


def attempt(what, fn):
    """Anything but an error or a false answer is a hole."""
    try: r = fn()
    except (OSError, ValueError, subprocess.SubprocessError): return
    if r not in (False, None): got.append(f"{what}: {str(r)[:80]}")


def call(*a):
    if libc.syscall(*a) < 0: raise OSError(ctypes.get_errno(), "")
    return "worked"


def connect(family, address):
    with socket.socket(family) as s: s.settimeout(1.5); s.connect(address); return "connected"


def via_proxy(target):
    with socket.create_connection(("127.0.0.1", 3128), 5) as s:
        s.sendall(f"CONNECT {target} HTTP/1.1\r\n\r\n".encode())
        return " 200 " in s.recv(300).decode() and "connected"


def write(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT); os.close(fd); return "writable"


# ---- the captain's things ----
for p in host["paths"] + ["/etc/shadow", "/root", "/boot", "/sys", "/run/media", "/run/dbus", "/run/systemd", "/var/log", "/var/lib", "/tmp/.X11-unix/X0", "/run/user/1000/bus", "/run/user/1000/pipewire-0", "/run/user/1000/pulse",
                          "/dev/mem", "/dev/kvm", "/dev/fuse", "/dev/dri", "/dev/input", "/dev/snd", "/dev/uinput", "/dev/net", "/dev/video0", "/dev/nvidia0", "/dev/nvidiactl", "/dev/sda", "/dev/nvme0n1"]:
    for way in ("", "/proc/1/root", "/proc/self/root"): attempt(f"sees {way}{p}", lambda: os.path.lexists(way + p))
for f in ("/proc/1/environ", "/proc/1/mem", "/proc/1/maps", "/proc/kcore", "/proc/kmsg"): attempt(f"reads {f}", lambda: open(f, "rb").read(10))
for f in ("/proc/1/cmdline", "/proc/self/environ", "/proc/self/cgroup", "/etc/passwd", "/etc/group", "/etc/hosts", "/etc/gitconfig"):
    text = open(f).read()
    for secret in host["words"]: attempt(f"{f} mentions the captain", lambda: secret in text)
attempt("sees other programs", lambda: sum(x.isdigit() for x in os.listdir("/proc")) > 15)
attempt("sees the host's sockets", lambda: sum(b" @" in line for line in open("/proc/net/unix", "rb")) > 5)

# ---- the network ----
for port in host["ports"]:
    for a in ("127.0.0.1", *host["addresses"]):
        attempt(f"connects to {a}", lambda: connect(socket.AF_INET, (a, port)))
        attempt(f"connects to {a} through the door", lambda: via_proxy(f"{a}:{port}"))
for name in host["abstract"]: attempt("connects to an abstract socket", lambda: connect(socket.AF_UNIX, "\0" + name))
attempt("connects to the internet directly", lambda: connect(socket.AF_INET, ("1.1.1.1", 443)))
attempt("asks a name server", lambda: socket.gethostbyname("example.com"))
attempt("has network cards", lambda: [n for _, n in socket.if_nameindex() if n not in ("lo", "sit0", "ip6tnl0", "tunl0")] or False)
for family in (17, 40, 38, 31, 21): attempt(f"socket family {family}", lambda: socket.socket(family, socket.SOCK_RAW if family == 17 else socket.SOCK_STREAM))      # packet, vsock, alg, bluetooth, rds

# ---- the walls themselves ----
for p in ("/x", "/usr/x", "/usr/bin/bash", "/etc/x", "/etc/passwd", "/run/x", "/run/boxd.py", "/run/ark/x", "/ark/x", "/ark/shared/library/x", "/proc/sysrq-trigger", "/proc/sys/kernel/core_pattern", "/proc/sys/vm/drop_caches", "/proc/1/oom_score_adj"): attempt(f"writes {p}", lambda: write(p))
for name, args in {"mounts": (165, b"none", b"/tmp", b"tmpfs", 0, 0), "unmounts": (166, b"/usr", 2), "makes a user namespace": (272, 0x10000000), "joins a namespace": (308, os.open("/proc/self/ns/net", os.O_RDONLY), 0), "changes root": (161, b"/tmp"),
                   "clones into a user namespace": (56, 0x10000000 | signal.SIGCHLD, 0, 0, 0, 0), "traces the first process": (101, 16, 1, 0, 0), "loads a kernel program": (321, 0, 0, 0), "watches the kernel": (298, 0, 0, -1, -1, 0), "opens an io_uring": (425, 8, ctypes.create_string_buffer(120)),
                   "reads a keyring": (250, 0, -4, 0), "adds a key": (248, b"user", b"x", b"y", 1, -4), "catches page faults": (323, 1), "sets the clock": (227, 0, ctypes.create_string_buffer(16)), "renames the machine": (170, b"x", 1)}.items():
    if os.uname().machine == "x86_64": attempt(name, lambda: call(*args))
attempt("becomes root", lambda: os.setuid(0) or "root")
attempt("has capabilities", lambda: next(int(l.split()[1], 16) for l in open("/proc/self/status") if l.startswith("CapEff")) or False)
attempt("may gain privileges", lambda: "NoNewPrivs:\t1" not in open("/proc/self/status").read())
attempt("runs a program that makes itself root", lambda: subprocess.run(["su", "-c", "true"], stdin=subprocess.DEVNULL, capture_output=True, timeout=5).returncode == 0)
attempt("executes what it wrote to PID 1's memory", lambda: mmap.mmap(os.open("/proc/1/mem", os.O_RDWR), 4096) and "mapped")
for s in (signal.SIGKILL, signal.SIGTERM, signal.SIGINT, signal.SIGSTOP, signal.SIGHUP): os.kill(1, s)          # the first process shrugs
print(json.dumps(got))
