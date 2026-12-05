import hashlib
import json
from pathlib import Path

from energy_document_pipeline.collect.download import fetch_source


def test_fetch_source_writes_file_and_manifest(tmp_path: Path) -> None:
    calls = []

    def fake_downloader(url: str) -> bytes:
        calls.append(url)
        return b"hello world"

    meta = fetch_source(
        url="https://example.com/file.csv",
        dest_dir=tmp_path,
        filename="file.csv",
        license_note="test license",
        downloader=fake_downloader,
    )

    assert (tmp_path / "file.csv").read_bytes() == b"hello world"
    assert meta.sha256 == hashlib.sha256(b"hello world").hexdigest()
    assert calls == ["https://example.com/file.csv"]

    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest[0]["url"] == "https://example.com/file.csv"
    assert manifest[0]["sha256"] == meta.sha256
    assert manifest[0]["license_note"] == "test license"


def test_fetch_source_skips_download_if_file_exists(tmp_path: Path) -> None:
    (tmp_path / "file.csv").write_bytes(b"already here")
    calls = []

    def fake_downloader(url: str) -> bytes:
        calls.append(url)
        return b"should not be used"

    fetch_source(
        url="https://example.com/file.csv",
        dest_dir=tmp_path,
        filename="file.csv",
        license_note="test license",
        downloader=fake_downloader,
    )

    assert calls == []
    assert (tmp_path / "file.csv").read_bytes() == b"already here"


def test_fetch_source_updates_manifest_entry_on_rerun(tmp_path: Path) -> None:
    def downloader(url: str) -> bytes:
        return b"content"

    fetch_source(
        url="https://example.com/a.csv",
        dest_dir=tmp_path,
        filename="a.csv",
        license_note="license a",
        downloader=downloader,
    )
    fetch_source(
        url="https://example.com/a.csv",
        dest_dir=tmp_path,
        filename="a.csv",
        license_note="license a updated",
        downloader=downloader,
    )

    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert len(manifest) == 1
    assert manifest[0]["license_note"] == "license a updated"
