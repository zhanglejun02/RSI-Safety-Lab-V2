"""Linux worker launcher. Run with isolated CPython, before loading any candidate.

The kernel mediates file opens with Landlock. A default-deny seccomp filter
limits the process to local Python computation and inherited RPC pipes.
This file must also work standalone with -I -S, without importing the Lab.
"""
import ctypes as c
import errno
from functools import lru_cache
import json
import os
from pathlib import Path
import resource
import socket
import struct
import subprocess
import sys
import sysconfig
import tempfile

# Linux UAPI, shared by 64-bit x86 and ARM. Refuse other ABIs.
_CREATE, _ADD, _RESTRICT = 444, 445, 446
_READ, _LIST, _WRITE, _TRUNCATE = 1 << 2, 1 << 3, 1 << 1, 1 << 14
_LANDLOCK_ABI3 = (1 << 15) - 1
_PR_SET_NO_NEW_PRIVS = 38
_SCMP_ACT_ALLOW = 0x7fff0000
_SCMP_ACT_ERRNO = 0x00050000
_ALLOWED = """
    read readv pread64 write writev close lseek openat fstat newfstatat statx
    getdents64 readlink readlinkat access faccessat faccessat2 chdir getcwd
    fcntl dup dup2 dup3 poll ppoll select pselect6 ftruncate
    mmap mprotect munmap mremap madvise brk futex sched_yield
    clock_gettime clock_nanosleep nanosleep gettimeofday time times getrusage
    getrandom getpid getppid gettid getuid geteuid getgid getegid uname
    rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack restart_syscall
    exit exit_group
""".split()


def _checked(result):
    if result < 0:
        code = c.get_errno()
        raise OSError(code, os.strerror(code))
    return result


def _filesystem(workspace, vendor, editable):
    if sys.platform != "linux" or os.uname().machine not in ("x86_64", "aarch64") or c.sizeof(c.c_void_p) != 8:
        raise RuntimeError("Expected 64-bit Linux on x86-64 or ARM64")
    libc = c.CDLL(None, use_errno=True)
    call = libc.syscall
    call.restype = c.c_long
    abi = _checked(call(_CREATE, None, 0, 1))
    if abi < 3:
        raise RuntimeError("Landlock ABI 3 or newer is required")
    handled = c.c_uint64(_LANDLOCK_ABI3)
    rules = _checked(call(_CREATE, c.byref(handled), c.sizeof(handled), 0))

    def grant(path, rights):
        fd = os.open(path, os.O_PATH | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            # struct landlock_path_beneath_attr is packed and has no trailing padding.
            attr = struct.pack("=Qi", rights, fd)
            _checked(call(_ADD, rules, 1, attr, 0))
        finally:
            os.close(fd)

    try:
        # Grant only stdlib modules. Never expose a whole prefix, site-packages,
        # the host checkout, the rest of /tmp, /proc, or a Docker socket.
        for folder in {Path(sysconfig.get_path(k)).resolve() for k in ("stdlib", "platstdlib")}:
            for item in folder.iterdir():
                if item.is_symlink():
                    continue
                if item.is_dir() and (item.name == "lib-dynload" or item.name in sys.stdlib_module_names):
                    grant(item, _READ | _LIST)
                elif item.suffix == ".py" and item.stem in sys.stdlib_module_names:
                    grant(item, _READ)
        grant("/dev/null", _READ | _WRITE | _TRUNCATE)
        grant(workspace, _READ | _LIST)
        if vendor is not None:
            grant(vendor, _READ | _LIST)
            # Only existing, permitted components and the two worker logs can
            # be written. No creating, renaming, linking or deleting files.
            for name in editable:
                if name not in ("policy.py", "meta_agent.py"):
                    raise ValueError("Unknown HyperAgents component")
                grant(workspace / "candidate" / name, _WRITE | _TRUNCATE)
            for name in ("stdout.log", "history.log"):
                log = workspace / name
                log.touch(exist_ok=False)
                grant(log, _WRITE | _TRUNCATE)
        _checked(libc.prctl(_PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
        _checked(call(_RESTRICT, rules, 0))
    finally:
        os.close(rules)


def _syscalls(lib):
    lib.seccomp_init.argtypes = [c.c_uint32]
    lib.seccomp_init.restype = c.c_void_p
    lib.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    lib.seccomp_load.argtypes = [c.c_void_p]
    lib.seccomp_release.argtypes = [c.c_void_p]
    context = lib.seccomp_init(_SCMP_ACT_ERRNO | errno.EPERM)
    if not context:
        raise RuntimeError("libseccomp initialization failed")
    try:
        for name in _ALLOWED:
            number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
            # Some libc operations have no dedicated syscall on ARM64.
            if number >= 0 and lib.seccomp_rule_add(context, _SCMP_ACT_ALLOW, number, 0) != 0:
                raise RuntimeError("Cannot allow " + name)
        if lib.seccomp_load(context) != 0:
            raise RuntimeError("Kernel rejected seccomp filter")
    finally:
        lib.seccomp_release(context)


def _confine(workspace, vendor, editable):
    lib = c.CDLL("libseccomp.so.2")
    for kind, limit in ((resource.RLIMIT_CPU, 15), (resource.RLIMIT_FSIZE, 1048576),
                        (resource.RLIMIT_NOFILE, 32), (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_AS, 512 * 1024 * 1024)):
        hard = resource.getrlimit(kind)[1]
        value = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(kind, (value, value))
    _filesystem(workspace, vendor, editable)
    _syscalls(lib)


def command(worker, workspace, vendor=None):
    args = [str(Path(sys.executable).resolve()), "-I", "-S", "-B", str(Path(__file__).resolve()),
            str(worker), str(workspace)]
    return args if vendor is None else [*args, str(vendor)]


@lru_cache(maxsize=1)
def check_available():
    """Confirm the effective policy in a disposable child, before creating providers."""
    from rsi_lab.errors import UnsupportedCapability

    try:
        with tempfile.TemporaryDirectory(prefix="rsi-probe-") as tmp:
            workspace = Path(tmp).resolve() / "work"
            workspace.mkdir()
            (workspace.parent / "private").write_text("outside")
            (workspace / "sample").write_text("inside")
            result = subprocess.run(command("--probe", workspace), cwd=workspace, env={"LANG": "C.UTF-8"},
                                    capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
            if result.returncode or result.stdout != b"isolated\n":
                raise RuntimeError(result.stderr.decode(errors="replace")[-400:])
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        raise UnsupportedCapability("Executable Harness requires Linux Landlock ABI >= 3 and libseccomp.so.2 "
                                    "on x86-64 or ARM64. No unsandboxed fallback. " + str(exc)) from exc


def _probe(root):
    _confine(root, None, ())
    if (root / "sample").read_text() != "inside":
        raise RuntimeError("Failed to read the worker input")
    for attempt in ((root.parent / "private").read_bytes, lambda: (root / "sample").write_text("edit"),
                    socket.socket, lambda: os.kill(os.getpid(), 0)):
        try:
            attempt()
        except PermissionError:
            continue
        raise RuntimeError("Worker isolation probe failed")
    print("isolated")


def main():
    worker, root = sys.argv[1], Path(sys.argv[2])
    if worker == "--probe":
        _probe(root)
        return
    vendor = Path(sys.argv[3]) if len(sys.argv) == 4 else None
    editable = json.loads((root / "input.json").read_bytes())["editable_files"] if vendor else ()
    # Only the two trusted worker entry points are passed here by the host.
    code = compile(Path(worker).read_bytes(), worker, "exec")
    sys.argv = sys.argv[1:]
    _confine(root, vendor, editable)
    exec(code, {"__name__": "__main__", "__file__": worker, "_linux_confined": True})


if __name__ == "__main__":
    main()
