"""
test_capture.py — self-check for capture.py (Phase 1)
Run: python test_capture.py

No frameworks. Fails loudly if anything breaks.
Cleans up its own test files from raw/.
"""

import json
import sys
import uuid
from pathlib import Path

# ── patch RAW_DIR to a temp dir so we don't pollute real raw/ ────────────────
import capture  # noqa: E402 (must import after path setup)

TEST_DIR = Path(__file__).parent / "raw" / "_test_tmp"
TEST_DIR.mkdir(parents=True, exist_ok=True)
capture.RAW_DIR = TEST_DIR  # redirect all writes

created = []  # track files to clean up

# ── helper ───────────────────────────────────────────────────────────────────
import shutil
def load(path):
    with open(path / "meta.json", encoding="utf-8") as f:
        data = json.load(f)
    if (path / "content.txt").exists():
        with open(path / "content.txt", encoding="utf-8") as f:
            data["content"] = f.read()
    else:
        ext = data.get("file_extension", "")
        if ext and (path / f"content{ext}").exists():
            data["content"] = ""
    return data

def ok(label):
    print(f"  PASS  {label}")

# ── tests ────────────────────────────────────────────────────────────────────
print("\n=== capture.py self-check ===\n")

# 1. Note — happy path
path = capture.handle_text("Learning about RAG pipelines today")
data = load(path)
assert data["type"] == "note"
assert data["content"] == "Learning about RAG pipelines today"
assert uuid.UUID(data["id"])          # valid UUID4
assert data["timestamp"].endswith("+00:00") or data["timestamp"].endswith("Z")
created.append(path)
ok("note: happy path, schema correct")

# 2. Note — whitespace only (should sys.exit(1))
try:
    capture.handle_text("   ")
    assert False, "Should have exited"
except SystemExit as e:
    assert e.code == 1
ok("note: rejects whitespace-only input")

# 3. Note — long content truncated, no sidecar (truncate once, consistently)
long = "x" * 10_000
path = capture.handle_text(long)
data = load(path)
assert len(data["content"]) <= capture.MAX_NOTE_CHARS
assert "content_full" not in data   # sidecar dropped — downstream only reads content
created.append(path)
ok("note: long content truncated consistently, no sidecar field")

# 4. Note — UUID collision safety (generate_metadata never reuses existing id)
meta1 = capture.generate_metadata()
meta2 = capture.generate_metadata()
assert meta1["id"] != meta2["id"]
ok("metadata: UUIDs are unique across consecutive calls")

# 5. File — happy path (capture this script itself)
this_file = Path(__file__)
path = capture.handle_file(str(this_file))
data = load(path)
assert data["type"] == "file"
assert data["file_name"] == this_file.name
assert data["file_size_bytes"] > 0
assert data["file_hash"] is not None
created.append(path)

ok("file: happy path, schema correct")

# 6. File — duplicate detection (exits 0 without capturing again)
try:
    capture.handle_file(str(this_file))
    assert False, "Should have exited"
except SystemExit as e:
    assert e.code == 0
ok("file: duplicate is skipped")


# 7. File — nonexistent path
try:
    capture.handle_file("/nonexistent/path/file.txt")
    assert False, "Should have exited"
except SystemExit as e:
    assert e.code == 1
ok("file: nonexistent path exits with error")

# 8. File — directory instead of file
try:
    capture.handle_file(str(Path(__file__).parent))
    assert False, "Should have exited"
except SystemExit as e:
    assert e.code == 1
ok("file: directory path rejected")

# 9. URL — scheme injection blocked (file:// scheme)
try:
    capture.handle_url("file:///etc/passwd")
    assert False, "Should have exited"
except SystemExit as e:
    assert e.code == 1
ok("url: file:// scheme blocked")

# 10. URL — auto-prepend https:// for scheme-less input
# (don't actually fetch — just check the URL is normalised before the fetch attempt)
# We monkey-patch requests.Session.get to avoid a real network call
import requests
class FakeResponse:
    status_code = 200
    headers = {"Content-Type": "text/html"}
    text = "<html><head><title>Test Page</title></head><body>Hello world content here for testing purposes to exceed minimum length</body></html>"

original_get = requests.Session.get

def fake_get(self, url, **kwargs):
    assert url.startswith("https://"), f"Expected https://, got {url}"
    return FakeResponse()

requests.Session.get = fake_get
try:
    path = capture.handle_url("example.com")
    data = load(path)
    assert data["source"] == "https://example.com"
    assert data["title"] == "Test Page"
    created.append(path)
    ok("url: scheme-less input auto-prepends https://")
finally:
    requests.Session.get = original_get  # restore

# 11. URL — a failed fetch can be retried, a successful one is then a duplicate
def offline(self, url, **kwargs):
    raise requests.exceptions.ConnectionError()

try:
    requests.Session.get = offline
    first = capture.handle_url("https://example.org")
    requests.Session.get = lambda self, url, **kwargs: FakeResponse()
    path = capture.handle_url("https://example.org")
    assert load(path)["fetch_failed"] is False
    assert path == first, "a retry must reuse the failed folder"
    created.append(path)
    try:
        capture.handle_url("https://example.org")
        assert False, "Should have exited"
    except SystemExit as e:
        assert e.code == 0
    ok("url: failed fetch is retried, successful capture is deduplicated")
finally:
    requests.Session.get = original_get

# 12. URL — a non-HTML address is a bookmark, captured once
class PdfResponse:
    status_code = 200
    headers = {"Content-Type": "application/pdf"}

try:
    requests.Session.get = lambda self, url, **kwargs: PdfResponse()
    path = capture.handle_url("https://example.org/paper.pdf")
    assert load(path)["fetch_failed"] is False
    created.append(path)
    try:
        capture.handle_url("https://example.org/paper.pdf")
        assert False, "Should have exited"
    except SystemExit as e:
        assert e.code == 0
    ok("url: non-HTML saved once as a bookmark")
finally:
    requests.Session.get = original_get

# 13. Legacy migration copies everything and leaves the originals alone
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    capture.RAW_DIR = Path(tmp)
    binary = Path(tmp) / "old.bin"
    binary.write_bytes(b"binary")
    records = {
        "a.json": {"id": "aaaaaaaa-1", "timestamp": "2026-01-01T00:00:00+00:00", "type": "file",
                   "raw_copy_path": str(binary)},
        "b.json": {"id": "bbbbbbbb-1", "timestamp": "2026-01-01T00:00:00+00:00", "type": "clip",
                   "content": "keep me"},
    }
    for name, record in records.items():
        (Path(tmp) / name).write_text(json.dumps(record), encoding="utf-8")
    capture.migrate_legacy_json()
    capture.migrate_legacy_json()  # a second run changes nothing
    assert all((Path(tmp) / name).exists() for name in records) and binary.exists()
    assert (Path(tmp) / "2026-01-01_aaaaaaaa" / "content.bin").read_bytes() == b"binary"
    assert (Path(tmp) / "2026-01-01_bbbbbbbb" / "content.txt").read_text() == "keep me"
    assert not list(Path(tmp).glob(".tmp_*"))
    capture.RAW_DIR = TEST_DIR
ok("migration: copies are complete and originals stay")

# ── cleanup ──────────────────────────────────────────────────────────────────
for f in created:
    if f and f.exists():
        shutil.rmtree(f)
if TEST_DIR.exists() and not any(TEST_DIR.iterdir()):
    TEST_DIR.rmdir()

print(f"\n=== All checks passed ===\n")
