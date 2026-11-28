"""Workspace operations; the installed launcher owns argument parsing."""
import ctypes
from datetime import datetime, timezone
import errno
import fcntl
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys

AGENTS = ("codex", "cursor-agent", "agent", "pi", "claude")
ID = re.compile(r"(\d{8}T\d{6}Z)-(" + "|".join(AGENTS) + r")-([0-9a-f]{8})", re.ASCII)


class Refused(Exception):
    pass


def workspace_root(create=False):
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not data.is_absolute():
        raise Refused("XDG_DATA_HOME must be absolute")
    root = data / "chat/workspaces"
    if create:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        st = root.lstat()
    except FileNotFoundError:
        return root
    if not (stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and not st.st_mode & 0o077):
        raise Refused(f"expected a private directory owned by you: {root}")
    return root.resolve()


def launch(agent, args):
    exe = shutil.which(agent)
    if exe is None:
        print(f"chat: agent is not installed: {agent}", file=sys.stderr)
        return 127
    exe = os.path.abspath(exe)  # PATH entries can be relative to the caller.
    root = workspace_root(create=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    while True:
        folder = root / f"{stamp}-{agent}-{secrets.token_hex(4)}"
        try:
            folder.mkdir(mode=0o700)
            break
        except FileExistsError:
            continue
    fd = locked_workspace(folder)
    os.set_inheritable(fd, True)
    os.chdir(folder)
    print(f"chat: {folder}", file=sys.stderr, flush=True)
    os.execv(exe, [agent, *args])


def locked_workspace(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not os.path.samestat(os.fstat(fd), path.lstat()):
            raise Refused("workspace changed; try again")
        return fd
    except BlockingIOError:
        os.close(fd)
        raise Refused("workspace is in use; close the harness first") from None
    except BaseException:
        os.close(fd)
        raise


def promote(source, target, root):
    # Resolve the parent, never a final symlink. The OS enforces no-replace
    # atomically even if another process creates the target during promotion.
    dest = target.parent.resolve(strict=True) / target.name
    if dest == root or root in dest.parents:
        raise Refused("choose a destination outside the workspace root")
    libc = ctypes.CDLL(None, use_errno=True)
    a, b = os.fsencode(source), os.fsencode(dest)
    if sys.platform == "linux":
        rc = libc.renameat2(-100, a, -100, b, 1)  # AT_FDCWD, RENAME_NOREPLACE
    elif sys.platform == "darwin":
        rc = libc.renamex_np(a, b, 4)  # RENAME_EXCL
    else:
        raise Refused("atomic promotion requires Linux or macOS")
    if rc:
        code = ctypes.get_errno()
        if code == errno.EXDEV:
            raise Refused("choose a destination on the same filesystem; workspace not moved")
        raise OSError(code, os.strerror(code), str(dest))
    print(dest)


def main(args):
    if args and args[0] in AGENTS:
        return launch(args[0], args[1:])
    cmd = os.environ.get("usage_cmd")
    if cmd not in {"list", "path", "promote", "discard"}:
        raise Refused("run chat --help for available commands")
    root = workspace_root()
    if cmd == "list":
        print("ID\tHARNESS\tCREATED (UTC)")
        for p in sorted(root.iterdir() if root.exists() else (), reverse=True):
            m = ID.fullmatch(p.name)
            if m and not p.is_symlink() and p.is_dir():
                stamp = m[1]
                print(f"{p.name}\t{m[2]}\t{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]} "
                      f"{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}")
        return
    workspace_id = os.environ["usage_id"]
    if not ID.fullmatch(workspace_id):
        raise Refused("invalid workspace ID; use chat list")
    path = root / workspace_id
    if path.is_symlink() or not path.is_dir():
        raise Refused(f"no such workspace: {workspace_id}")
    if cmd == "path":
        print(path)
        return
    fd = locked_workspace(path)
    try:
        if cmd == "promote":
            promote(path, Path(os.environ["usage_destination"]), root)
        else:
            print(f"Permanently delete {path}? Type yes: ", end="", file=sys.stderr, flush=True)
            if sys.stdin.readline().rstrip("\n") != "yes":
                raise Refused("not deleted")
            if not os.path.samestat(os.fstat(fd), path.lstat()):
                raise Refused("workspace changed; not deleted")
            shutil.rmtree(path)
            print(f"Deleted {path}")
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Refused, OSError) as exc:
        sys.exit(f"chat: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
