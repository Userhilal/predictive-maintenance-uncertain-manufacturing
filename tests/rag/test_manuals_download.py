"""Download of the public manuals: a refusal by a site is explained, and a changed file is never kept. No network is used."""
import hashlib
import io
import json
from urllib.error import HTTPError

import pytest

from scripts import build_manufacturing_rag as build


@pytest.fixture
def sources(tmp_path, monkeypatch):
    rows = [{"path": f"{name}.pdf", "source_reference": f"https://example.org/{name}.pdf", "bytes": 4, "content_sha256": hashlib.sha256(b"%PDF").hexdigest()}
            for name in ("closed", "open")]
    path = tmp_path / "sources.json"
    path.write_text(json.dumps({"documents": rows}), encoding="utf-8")
    monkeypatch.setattr(build, "SOURCES", path)
    monkeypatch.setattr(build, "WORK", tmp_path / "work")
    return tmp_path / "work/corpus"


def test_a_refused_address_is_named_and_the_others_are_kept(sources, monkeypatch):
    def fetch(url, timeout):
        if "closed" in url:
            raise HTTPError(url, 403, "Forbidden", None, None)
        return io.BytesIO(b"%PDF")
    monkeypatch.setattr(build, "urlopen", fetch)
    with pytest.raises(SystemExit, match=r"closed\.pdf.*403(.|\n)*browser"):
        build.build(download=True)
    assert [path.name for path in sources.iterdir()] == ["open.pdf"]


def test_a_changed_document_is_not_kept(sources, monkeypatch):
    monkeypatch.setattr(build, "urlopen", lambda url, timeout: io.BytesIO(b"else"))
    with pytest.raises(ValueError, match="identity check"):
        build.build(download=True)
    assert list(sources.iterdir()) == []
