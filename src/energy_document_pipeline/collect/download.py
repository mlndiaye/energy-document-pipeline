from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import httpx

Downloader = Callable[[str], bytes]


@dataclass
class SourceMeta:
    url: str
    local_path: str
    retrieved_at: str
    sha256: str
    license_note: str


def _http_downloader(url: str) -> bytes:
    response = httpx.get(url, follow_redirects=True, timeout=60.0)
    response.raise_for_status()
    return response.content


def _sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_source(
    url: str,
    dest_dir: Path,
    filename: str,
    license_note: str,
    downloader: Downloader = _http_downloader,
) -> SourceMeta:
    dest_dir.mkdir(parents=True, exist_ok=True)
    local_path = dest_dir / filename

    if not local_path.exists():
        local_path.write_bytes(downloader(url))

    meta = SourceMeta(
        url=url,
        local_path=str(local_path),
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        sha256=_sha256_of(local_path),
        license_note=license_note,
    )
    _upsert_manifest(dest_dir / "manifest.json", meta)
    return meta


def _upsert_manifest(manifest_path: Path, meta: SourceMeta) -> None:
    entries = []
    if manifest_path.exists():
        entries = json.loads(manifest_path.read_text())
    entries = [e for e in entries if e["local_path"] != meta.local_path]
    entries.append(asdict(meta))
    manifest_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False))
