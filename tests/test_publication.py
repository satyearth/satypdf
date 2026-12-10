import errno
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from satypdf import publication


@pytest.fixture
def unsupported_links(monkeypatch):
    def refuse_link(*args):
        raise OSError(errno.EOPNOTSUPP, "Hard links are unsupported")

    monkeypatch.setattr(Path, "hardlink_to", refuse_link)


def test_exclusive_copy_publishes_one_concurrent_export(tmp_path, unsupported_links):
    target = tmp_path / "report.pdf"
    staged = [tmp_path / f"{index}.pdf" for index in range(2)]
    barrier = Barrier(2, timeout=5)
    for index, source in enumerate(staged):
        source.write_bytes(bytes([index]) * 400_000)

    def publish(source):
        barrier.wait()
        try:
            publication.publish_by_link(source, target)
        except FileExistsError:
            return None
        return source.read_bytes()

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(publish, staged))
    assert results.count(None) == 1
    assert target.read_bytes() in results


@pytest.mark.parametrize("failure", [OSError(errno.ENOSPC, "Disk full"), KeyboardInterrupt()])
def test_interrupted_fallback_removes_its_incomplete_destination(
    tmp_path, monkeypatch, unsupported_links, failure,
):
    staged = tmp_path / "staged.pdf"
    staged.write_bytes(b"complete render")
    target = tmp_path / "report.pdf"

    def interrupt(source, destination, *, length):
        destination.write(source.read(4))
        raise failure

    monkeypatch.setattr(publication, "copyfileobj", interrupt)
    with pytest.raises(type(failure)):
        publication.publish_by_link(staged, target)
    assert not target.exists()
    assert staged.read_bytes() == b"complete render"


def test_interrupt_after_exclusive_create_cleans_the_empty_destination(
    tmp_path, monkeypatch, unsupported_links,
):
    staged = tmp_path / "staged.pdf"
    staged.write_bytes(b"complete")
    target = tmp_path / "report.pdf"
    fstat = publication.os.fstat
    interrupted = False

    def interrupt_once(fd):
        nonlocal interrupted
        if not interrupted:
            interrupted = True
            raise KeyboardInterrupt
        return fstat(fd)

    monkeypatch.setattr(publication.os, "fstat", interrupt_once)
    with pytest.raises(KeyboardInterrupt):
        publication.publish_by_link(staged, target)
    assert not target.exists()
