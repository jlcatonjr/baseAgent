"""`OutputDir`: the one filesystem authority the analytics runners hold (report 06 §6.1, F3: "a scoped grant").

An `OutputDir` writes NEW files under its root and nothing else:

  * a path is a relative POSIX path of plain names: no absolute path, no `..`, no `.`, no backslash, no empty part;
  * no component may be a symbolic link: each directory is opened relative to its parent's descriptor with
    O_NOFOLLOW, so a link planted inside the root, even one swapped in during a batch, cannot redirect a write;
  * a file is created with O_CREAT | O_EXCL | O_NOFOLLOW, so an existing file (or a link in its place) is never
    overwritten or followed;
  * `sub(name)` returns an `OutputDir` attenuated to a subdirectory, which is what a single run receives.

It grants no read, delete, rename or listing authority. It confines the RUNNER's writes only: a model runs in the
same process with ordinary Python authority, so `OutputDir` does not confine what model code itself does (plain models
are trusted, modeller-authored code; report 06 §6.1). Opening the root requires that it be an empty directory or
not exist yet (`fresh=True`, the default), so a batch never mixes its files with an earlier one's.
"""
from __future__ import annotations

import hashlib
import os
import pathlib

from baseagent.capability import Capability


class OutputDirError(PermissionError):
    """A write the `OutputDir` refuses (a path outside its root, a link, an existing file, a non-empty root)."""


def _parts(rel: str) -> list:
    if not isinstance(rel, str) or not rel or "\\" in rel or "\x00" in rel or rel.startswith("/"):
        raise OutputDirError(f"not a relative POSIX path: {rel!r}")
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise OutputDirError(f"path parts must be plain names: {rel!r}")
    return parts


class OutputDir(Capability):
    """A write-only, create-only handle on one directory."""

    __slots__ = ("_root", "_prefix")

    def __init__(self, root, *, fresh: bool = True, _checked: bool = False, _prefix: tuple = ()) -> None:
        root = pathlib.Path(root)
        if not _checked:
            root = root.absolute()
            if root.is_symlink():
                raise OutputDirError(f"the output directory is a symbolic link: {root}")
            if root.exists():
                if not root.is_dir():
                    raise OutputDirError(f"the output path exists and is not a directory: {root}")
                if fresh and any(root.iterdir()):
                    raise OutputDirError(f"the output directory is not empty: {root} (choose a new one)")
            else:
                root.mkdir(parents=True)
        self._root = root
        self._prefix = tuple(_prefix)     # a sub-directory handle walks from the batch root, never from its own path

    @property
    def root(self) -> str:
        """The directory's path, for messages and records (holding the string grants nothing)."""
        return str(self._root.joinpath(*self._prefix))

    def _dir_for(self, parts: list) -> None:
        """Create (or reuse) the plain subdirectories `parts` under the root; returns their path."""
        os.close(self._walk(parts))

    def _walk(self, parts: list) -> int:
        """An fd on root/parts, opened one component at a time with O_NOFOLLOW relative to its parent's fd, so a
        directory swapped for a link after a check is refused instead of followed. The caller closes the fd."""
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(self._root, flags)
        except OSError:
            raise OutputDirError(f"the output directory is not a plain directory: {self._root}") from None
        try:
            for name in self._prefix + tuple(parts):
                try:
                    os.mkdir(name, dir_fd=fd)
                except FileExistsError:
                    pass
                try:
                    nfd = os.open(name, flags, dir_fd=fd)
                except OSError:
                    raise OutputDirError(f"not a plain directory inside the output directory: {name}") from None
                os.close(fd)
                fd = nfd
            return fd
        except BaseException:
            os.close(fd)
            raise

    def sub(self, rel: str) -> "OutputDir":
        """An `OutputDir` confined to the subdirectory `rel` (created if needed)."""
        parts = _parts(rel)
        self._dir_for(parts)
        return OutputDir(self._root, fresh=False, _checked=True, _prefix=self._prefix + tuple(parts))

    def write_bytes(self, rel: str, data: bytes) -> dict:
        """Create the file `rel` with `data`; returns {"path": rel, "sha256": ..., "bytes": n}."""
        parts = _parts(rel)
        dfd = self._walk(parts[:-1])
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(parts[-1], flags, 0o644, dir_fd=dfd)
        except FileExistsError:
            raise OutputDirError(f"refusing to overwrite an existing file: {rel}") from None
        finally:
            os.close(dfd)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        return {"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

    def write_text(self, rel: str, text: str) -> dict:
        return self.write_bytes(rel, text.encode("utf-8"))
