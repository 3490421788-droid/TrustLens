"""Owned immutable bytes and fail-closed identity checks for private dataset roots."""

from __future__ import annotations

import os
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType


def identity(value: os.stat_result) -> tuple[int, ...]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_nlink,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
        getattr(value, "st_file_attributes", 0),
    )


def inventory(root: Path) -> dict[str, tuple[int, ...]]:
    """Never follow links; include directory identities and empty directories."""
    result: dict[str, tuple[int, ...]] = {}
    folded: set[str] = set()

    def visit(path: Path, relative: str) -> None:
        value = path.lstat()
        if (
            stat.S_ISLNK(value.st_mode)
            or getattr(value, "st_file_attributes", 0) & 1024
        ):
            raise ValueError("DATASET_LINK_REJECTED")
        if not (stat.S_ISDIR(value.st_mode) or stat.S_ISREG(value.st_mode)):
            raise ValueError("DATASET_SPECIAL_FILE_REJECTED")
        if stat.S_ISREG(value.st_mode) and value.st_nlink != 1:
            raise ValueError("DATASET_HARDLINK_REJECTED")
        if relative.casefold() in folded:
            raise ValueError("DATASET_DUPLICATE_MEMBER")
        folded.add(relative.casefold())
        result[relative] = identity(value)
        if stat.S_ISDIR(value.st_mode):
            for child in sorted(path.iterdir()):
                visit(child, f"{relative}/{child.name}" if relative else child.name)

    visit(root, "")
    if not stat.S_ISDIR(result[""][2]):
        raise ValueError("DATASET_ROOT_NOT_DIRECTORY")
    return result


def read_checked(path: Path, expected: tuple[int, ...]) -> bytes:
    if identity(path.lstat()) != expected:
        raise ValueError("DATASET_IDENTITY_CHANGED")
    # fstat binds the actual opened object, not only its pathname.
    with path.open("rb") as handle:
        if identity(os.fstat(handle.fileno())) != expected:
            raise ValueError("DATASET_IDENTITY_CHANGED")
        payload = handle.read()
        if identity(os.fstat(handle.fileno())) != expected:
            raise ValueError("DATASET_IDENTITY_CHANGED")
    if identity(path.lstat()) != expected:
        raise ValueError("DATASET_IDENTITY_CHANGED")
    return payload


@dataclass(frozen=True)
class DatasetSnapshot:
    root: Path
    members: Mapping[str, tuple[int, ...]]
    payloads: Mapping[str, bytes]

    @classmethod
    def capture(cls, root: Path) -> DatasetSnapshot:
        root = root.absolute()  # Do not resolve away a root symlink/reparse point.
        for parent in root.parents:
            value = parent.lstat()
            if (
                stat.S_ISLNK(value.st_mode)
                or getattr(value, "st_file_attributes", 0) & 1024
            ):
                raise ValueError("DATASET_ANCESTOR_LINK_REJECTED")
        members = inventory(root)
        payloads = {
            name: read_checked(root / name, value)
            for name, value in members.items()
            if stat.S_ISREG(value[2])
        }
        if inventory(root) != members:
            raise ValueError("DATASET_IDENTITY_CHANGED")
        return cls(root, MappingProxyType(members), MappingProxyType(payloads))

    def read(self, name: str) -> bytes:
        try:
            return self.payloads[name]
        except KeyError as exc:
            raise FileNotFoundError(name) from exc

    def require_exact(self, files: set[str]) -> None:
        directories = {""}
        for name in files:
            path = PurePosixPath(name)
            if (
                not name
                or "\\" in name
                or ":" in name
                or path.is_absolute()
                or ".." in path.parts
                or path.as_posix() != name
            ):
                raise ValueError("DATASET_UNSAFE_MEMBER")
            directories.update(
                parent.as_posix() for parent in path.parents if parent.as_posix() != "."
            )
        if len({name.casefold() for name in files}) != len(files):
            raise ValueError("DATASET_DUPLICATE_MEMBER")
        if files - set(self.payloads):
            raise FileNotFoundError("DATASET_MISSING_MEMBER")
        if set(self.payloads) != files or set(self.members) != files | directories:
            raise ValueError("DATASET_EXACT_MEMBER_SET_MISMATCH")

    def assert_unchanged(self) -> None:
        """Success attests this snapshot, not any later use of the mutable root."""
        if inventory(self.root) != dict(self.members):
            raise ValueError("DATASET_IDENTITY_CHANGED")
        for name, payload in self.payloads.items():
            if read_checked(self.root / name, self.members[name]) != payload:
                raise ValueError("DATASET_BYTES_CHANGED")
        if inventory(self.root) != dict(self.members):
            raise ValueError("DATASET_IDENTITY_CHANGED")
