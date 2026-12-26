import hashlib

from ingest.versions import version_of

DOC = "# Акт\n- **Lex ID:** 123\n1. Текст.\n"


def test_version_reads_lex_id_and_hashes_text():
    v = version_of(DOC, 1, "published", "import")
    assert (v.lex_id, v.version, v.source) == ("123", 1, "import")
    assert v.sha256 == hashlib.sha256(DOC.encode()).hexdigest()
    assert v.published_at is not None


def test_draft_is_not_published():
    assert version_of(DOC, 2, "draft", "lex_url", "u1").published_at is None
