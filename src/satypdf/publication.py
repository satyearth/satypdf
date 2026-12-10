"""Publish a rendered file without replacing an existing destination."""

import errno
import os
from pathlib import Path
from shutil import copyfileobj

_LINK_UNAVAILABLE = frozenset({
    errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS, errno.EPERM, errno.EXDEV,
})


def publish_document(staged: Path, destination: Path) -> None:
    if os.name == "nt":
        staged.rename(destination)
    else:
        publish_by_link(staged, destination)


def publish_by_link(staged: Path, destination: Path) -> None:
    try:
        destination.hardlink_to(staged)
    except OSError as exc:
        if exc.errno not in _LINK_UNAVAILABLE:
            raise
        _copy_exclusively(staged, destination)


def _copy_exclusively(staged: Path, destination: Path) -> None:
    with staged.open("rb") as source:
        target = destination.open("xb")
        created = None
        try:
            with target:
                try:
                    created = os.fstat(target.fileno())
                except KeyboardInterrupt:
                    # Record ownership before closing, so an interrupted stat can
                    # still clean up the exclusively created, empty destination.
                    created = os.fstat(target.fileno())
                    raise
                copyfileobj(source, target, length=1024 * 1024)
        except BaseException:
            try:
                if created is not None and os.path.samestat(created, destination.lstat()):
                    destination.unlink()
            except FileNotFoundError:
                pass
            raise
