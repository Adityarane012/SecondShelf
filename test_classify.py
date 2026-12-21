"""
test_classify.py — self-check for classify.py (Phase 2)
Run: python test_classify.py

No frameworks. Fails loudly if anything breaks.
"""

import sys
import json
from pathlib import Path
import frontmatter

import classify

def ok(label):
    print(f"  PASS  {label}")

print("\n=== classify.py self-check ===\n")

# 1. Clean JSON response (E2-3)
raw_response = "```json\n{\"category\": \"Projects\", \"tags\": [\"a\"], \"summary\": \"s\"}\n```"
cleaned = classify.clean_json_response(raw_response)
assert "```" not in cleaned
parsed = json.loads(cleaned)
assert parsed["category"] == "Projects"
ok("clean_json_response strips markdown fences")

# 2. Test fallback on bad keys (E2-4, E2-5)
# Mock the Groq client
class MockMessage:
    def __init__(self, content):
        self.content = content
class MockChoice:
    def __init__(self, content):
        self.message = MockMessage(content)
class MockCompletions:
    def __init__(self, response_text):
        self.response_text = response_text
    def create(self, **kwargs):
        return type("MockResponse", (), {"choices": [MockChoice(self.response_text)]})()
class MockChat:
    def __init__(self, response_text):
        self.completions = MockCompletions(response_text)
class MockClient:
    def __init__(self, response_text):
        self.chat = MockChat(response_text)

# E2-4: Wrong keys
client = MockClient('{"wrong_key": "Projects"}')
result = classify.classify_note("test", client, "prompt")
assert result is None, f"Expected None so it is retried, got {result}"
ok("classify_note returns None on missing keys, so it is retried")

# E2-5: Invalid Category
client = MockClient('{"category": "Invalid", "tags": [], "summary": "test"}')
result = classify.classify_note("test", client, "prompt")
assert result["category"] == "Resources"
ok("classify_note falls back to Resources on invalid category")

# E2-8: Invalid tags type
client = MockClient('{"category": "Projects", "tags": "not a list", "summary": "test"}')
result = classify.classify_note("test", client, "prompt")
assert result["tags"] == []
ok("classify_note resets tags to empty list if not a list")

# A failed call writes no wiki note; the next run picks it up again
import shutil, tempfile
tmp = Path(tempfile.mkdtemp())
(tmp / "raw" / "cap").mkdir(parents=True)
(tmp / "raw" / "cap" / "meta.json").write_text(json.dumps({"id": "1", "timestamp": "t", "type": "note"}), encoding="utf-8")
(tmp / "raw" / "cap" / "content.txt").write_text("hello", encoding="utf-8")
classify.RAW_DIR, classify.WIKI_DIR = tmp / "raw", tmp / "wiki"
classify.init_groq = lambda: MockClient("not json")
classify.classify_all()
assert not (tmp / "wiki" / "cap.md").exists()
classify.init_groq = lambda: MockClient('{"category": "Areas", "tags": [], "summary": "s"}')
classify.classify_all()
assert frontmatter.load(tmp / "wiki" / "cap.md")["category"] == "Areas"
shutil.rmtree(tmp)
ok("failed classification is retried on the next run")

# File captures: text is read whatever the extension, binaries are left empty
tmp = Path(tempfile.mkdtemp())
(tmp / "content.md").write_text("# Heading", encoding="utf-8")
(tmp / "content.bin").write_bytes(b"\x89PNG\x00\x01")
(tmp / "content.pdf").write_bytes(b"not a pdf")
assert classify.extract_text(tmp / "content.md") == "# Heading"
assert classify.extract_text(tmp / "content.bin") == ""
assert classify.extract_text(tmp / "content.pdf") == ""
# A real one-page PDF, built by hand so no extra dependency is needed
objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length 41>>stream\nBT /F1 12 Tf 10 100 Td (Hello PDF) Tj ET\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
pdf, offsets = b"%PDF-1.4\n", []
for n, body in enumerate(objs, 1):
    offsets.append(len(pdf))
    pdf += b"%d 0 obj" % n + body + b"endobj\n"
xref = len(pdf)
pdf += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
pdf += b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % xref
(tmp / "content.pdf").write_bytes(pdf)
assert "Hello PDF" in classify.extract_text(tmp / "content.pdf")
shutil.rmtree(tmp)
ok("extract_text reads text and PDF files, skips binaries")

# 3. Test Wiki Writer
test_raw = {
    "id": "1234",
    "timestamp": "2026-08-01",
    "type": "note",
    "source": "cli",
    "content": "Test body content"
}
test_classification = {
    "category": "Projects",
    "tags": ["test"],
    "summary": ""  # E2-7: empty summary test
}

test_md = Path("_test_wiki.md")
try:
    classify.write_wiki_note(test_raw, test_classification, test_md)
    post = frontmatter.load(test_md)
    assert post.metadata["id"] == "1234"
    assert post.metadata["category"] == "Projects"
    assert post.metadata["tags"] == ["test"]
    assert post.metadata["summary"] == "Test body content"  # Fallback worked
    assert post.content == "Test body content"
    ok("write_wiki_note generates correct frontmatter and applies summary fallback")
finally:
    if test_md.exists():
        test_md.unlink()

print(f"\n=== All checks passed ===\n")
