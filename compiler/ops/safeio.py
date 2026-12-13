"""Descriptor-based output for the ops layer (EDIT-3 fix round 5). ONE rule: a destination directory is resolved ONCE to
an open directory descriptor, every component below the caller's chosen base is opened with O_NOFOLLOW relative to the
descriptor of its parent (created with mkdirat when missing), and files are created relative to that descriptor with
O_EXCL; no pathname is re-resolved after the descriptor exists, so a symlink planted at any level, or an ancestor swapped
after a check, cannot redirect a write. The caller's own base path is resolved with realpath exactly once (an explicit
user choice: the repository's data directories may themselves be symlinked); that real path is then opened component by
component with O_NOFOLLOW, so a swap between the realpath and the open fails instead of redirecting."""
import os
import secrets
from pathlib import Path


class SafeIOError(OSError):
    pass


class CommittedWriteError(SafeIOError):
    """the rename already happened (the new bytes ARE the file); only the final directory fsync failed, so durability across a
    power loss is uncertain. The caller must report UNCERTAIN (and the intended sha), never a plain failure (EDIT-15 18)."""


def _check_name(name: str):
    if not name or "/" in name or name in (".", "..") or "\x00" in name:
        raise SafeIOError(f"bad file name {name!r}")


def open_dir(base, below=(), create=False) -> int:
    """fd of base/below...; base resolved once (realpath) then opened without following symlinks; `below` parts are
    plain names (no separators), created if `create`. The caller closes the fd."""
    real = os.path.realpath(os.fspath(base))
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in [p for p in Path(real).parts if p != "/"] + list(below):
            _check_name(part)
            try:
                nfd = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(part, 0o755, dir_fd=fd)
                nfd = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = nfd
        return fd
    except BaseException:
        os.close(fd)
        raise


def write_in_dir(dfd: int, name: str, data: bytes):
    """create `name` in the directory dfd: unique O_EXCL temp, fsync, rename over the target (a symlink at the target is
    replaced, never followed), fsync the directory."""
    _check_name(name)
    tmp = f".{name}.{secrets.token_hex(8)}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dfd)
    try:
        with os.fdopen(fd, "wb") as f:
            fd = -1
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), 0o644)
            os.fsync(f.fileno())
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        try:
            os.unlink(tmp, dir_fd=dfd)
        except FileNotFoundError:
            pass
        raise
    try:
        os.fsync(dfd)
    except OSError as e:
        raise CommittedWriteError(e.errno, f"the file was replaced but the directory fsync failed ({e.strerror or e})") from None


def mkdir_excl(parent_fd: int, name: str) -> int:
    """create the NEW directory `name` below parent_fd (FileExistsError if anything of that name exists, a symlink included) and
    return its descriptor opened without following links (EDIT-15 3: a job directory is created exclusively, never reused)"""
    _check_name(name)
    os.mkdir(name, 0o755, dir_fd=parent_fd)
    return os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=parent_fd)


def mkdir_private(parent_fd: int, name: str) -> int:
    """EDIT-25: like mkdir_excl but mode 0700 (and fchmod'd, so the umask cannot widen it): a directory only its owner can enter"""
    _check_name(name)
    os.mkdir(name, 0o700, dir_fd=parent_fd)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=parent_fd)
    os.fchmod(fd, 0o700)
    return fd


def open_below(fd: int, parts) -> int:
    """descriptor of fd/parts... : every component opened without following links, each must be a directory"""
    cur = os.dup(fd)
    try:
        for part in parts:
            _check_name(part)
            nfd = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=cur)
            os.close(cur)
            cur = nfd
        return cur
    except BaseException:
        os.close(cur)
        raise


def fd_path(fd: int) -> str:
    """a pathname that names the OPEN object (resolved by the kernel from the descriptor, not by walking ancestors again)"""
    return f"/proc/self/fd/{fd}"


def clone_tree_links(src_fd: int, dst_fd: int, skip=(), skip_inodes=frozenset()):
    """clone the tree under src_fd into dst_fd with hard links for files (the store is write-once / replaced by rename, so a link
    is never written through) and new directories. EDIT-19 3: every entry is OPENED first (O_NOFOLLOW, so a symlink is refused), the
    OPENED object is classified with fstat, and a file is linked FROM THE OPEN DESCRIPTOR (linkat on /proc/self/fd), so the inode that is
    linked is the one that was inspected, never one swapped in between. Symlinks and special files are refused; names in `skip`
    (top level) are left out; a file whose (st_dev, st_ino) is in `skip_inodes` is never linked (EDIT-27 6: private files)"""
    import stat
    for name in sorted(os.listdir(src_fd)):
        if name in skip:
            continue
        _check_name(name)
        try:
            ofd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=src_fd)
        except OSError as e:
            raise SafeIOError(f"refusing to clone {name!r}: {e.strerror or e}") from None
        try:
            st = os.fstat(ofd)
            if stat.S_ISDIR(st.st_mode):
                sub_d = mkdir_excl(dst_fd, name)
                try:
                    clone_tree_links(ofd, sub_d, **({"skip_inodes": skip_inodes} if skip_inodes else {}))
                finally:
                    os.close(sub_d)
            elif stat.S_ISREG(st.st_mode):
                if (st.st_dev, st.st_ino) in skip_inodes:
                    continue
                os.link(fd_path(ofd), name, dst_dir_fd=dst_fd, follow_symlinks=True)
                got = os.stat(name, dir_fd=dst_fd, follow_symlinks=False)
                if (got.st_dev, got.st_ino) != (st.st_dev, st.st_ino):
                    raise SafeIOError(f"the clone of {name!r} is not the object that was inspected")
            else:
                raise SafeIOError(f"refusing to clone {name!r}: not a regular file or directory")
        finally:
            os.close(ofd)


def identity(path):
    """(st_dev, st_ino) of an existing file, None if it does not exist"""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return None
    return st.st_dev, st.st_ino


def write_atomic(path, data: bytes, forbid=None):
    """`forbid` = {label: path} of INPUT files the destination may not be or hard-link to. The check is made on the opened
    directory descriptor: the destination name is looked up inside the descriptor (no link followed) and its
    (st_dev, st_ino) compared with the inputs' identities, so swapping a parent for a symlink between a pathname check and
    this open cannot make the write land on an input (the alias is seen on the fd that is then written through)."""
    p = Path(path)
    dfd = open_dir(os.path.abspath(p.parent))
    try:
        if forbid:
            _check_name(p.name)
            try:
                st = os.stat(p.name, dir_fd=dfd, follow_symlinks=False)
            except FileNotFoundError:
                st = None
            if st is not None:
                for label, other in forbid.items():
                    if identity(other) == (st.st_dev, st.st_ino):
                        raise SafeIOError(f"output {os.fspath(path)} is the same file as input {label}")
        write_in_dir(dfd, p.name, data)
    finally:
        os.close(dfd)


def write_atomic_under(base, below, name: str, data: bytes):
    """base/below.../name with `below` created and opened without following symlinks"""
    dfd = open_dir(base, below, create=True)
    try:
        write_in_dir(dfd, name, data)
    finally:
        os.close(dfd)


def read_regular_fd(fd: int, cap: int, require_single_link: bool) -> bytes:
    """read (and close) an already O_NONBLOCK|O_NOFOLLOW opened descriptor: regular file only (a FIFO, device or directory is refused
    before anything blocks), optionally exactly one hard link, size checked against the cap BEFORE reading"""
    import stat
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise SafeIOError("not a regular file")
        if require_single_link and st.st_nlink != 1:
            raise SafeIOError(f"has {st.st_nlink} hard links (a layer file must have exactly one)")
        if st.st_size > cap:
            raise SafeIOError(f"file is {st.st_size} bytes, above the {cap} byte limit")
    except BaseException:
        os.close(fd)                                     # this function owns the descriptor on every path
        raise
    with os.fdopen(fd, "rb") as fh:
        return fh.read(cap + 1)
