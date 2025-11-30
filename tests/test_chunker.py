"""
Tests for Legal Document Chunker
"""

import pytest
from src.indexing.chunker import LegalDocumentChunker


def test_chunker_initialization():
    """Test chunker initialization with defaults."""
    chunker = LegalDocumentChunker()
    assert chunker.chunk_size == 800
    assert chunker.chunk_overlap == 150
    assert chunker.min_chunk_size == 100


def test_chunker_custom_parameters():
    """Test chunker initialization with custom parameters."""
    chunker = LegalDocumentChunker(chunk_size=1000, chunk_overlap=200)
    assert chunker.chunk_size == 1000
    assert chunker.chunk_overlap == 200


def test_chunk_document_basic(sample_doc_text):
    """Test basic document chunking."""
    chunker = LegalDocumentChunker()
    chunks = chunker.chunk_document(sample_doc_text, "TEST-001")

    assert len(chunks) > 0
    assert all("text" in chunk for chunk in chunks)
    assert all("chunk_index" in chunk for chunk in chunks)
    assert all("contract_number" in chunk for chunk in chunks)
    assert all(chunk["contract_number"] == "TEST-001" for chunk in chunks)


def test_chunk_document_section_detection(sample_doc_text):
    """Test that sections are properly detected."""
    chunker = LegalDocumentChunker()
    chunks = chunker.chunk_document(sample_doc_text, "TEST-001")

    # Check that section hints are extracted
    section_hints = [c.get("section_hint") for c in chunks if c.get("section_hint")]
    assert len(section_hints) > 0

    # Should detect "1. ПРЕДМЕТ ДОГОВОРА", "2. УСЛОВИЯ ОПЛАТЫ", etc.
    assert any("ПРЕДМЕТ" in str(hint) for hint in section_hints)
    assert any("ОПЛАТЫ" in str(hint) for hint in section_hints)


def test_chunk_document_min_size():
    """Test that chunks below minimum size are filtered."""
    chunker = LegalDocumentChunker()

    # Very short text
    short_text = "Короткий текст"
    chunks = chunker.chunk_document(short_text, "TEST-001")

    assert len(chunks) == 0  # Below min_chunk_size


def test_chunk_document_empty():
    """Test chunking empty document."""
    chunker = LegalDocumentChunker()
    chunks = chunker.chunk_document("", "TEST-001")

    assert len(chunks) == 0


def test_extract_section_hint():
    """Test section hint extraction."""
    chunker = LegalDocumentChunker()

    # Test "1. НАЗВАНИЕ"
    text1 = "1. ПРЕДМЕТ ДОГОВОРА\n1.1. Исполнитель..."
    hint1 = chunker._extract_section_hint(text1)
    assert hint1 == "1. ПРЕДМЕТ ДОГОВОРА"

    # Test "1.1. "
    text2 = "1.1. Исполнитель обязуется..."
    hint2 = chunker._extract_section_hint(text2)
    assert hint2 == "п. 1.1."

    # Test no pattern match
    text3 = "Какой-то текст без разделов"
    hint3 = chunker._extract_section_hint(text3)
    assert hint3 is None


def test_chunk_large_section():
    """Test that large sections are split."""
    chunker = LegalDocumentChunker(chunk_size=200, chunk_overlap=50)

    # Create large section
    large_text = "1. РАЗДЕЛ\n" + ("Текст. " * 200)  # Much larger than chunk_size

    chunks = chunker.chunk_document(large_text, "TEST-001")

    # Should be split into multiple chunks
    assert len(chunks) > 1


def test_chunk_indices():
    """Test that chunk indices are sequential."""
    chunker = LegalDocumentChunker()
    chunks = chunker.chunk_document(
        "1. РАЗДЕЛ 1\n" + ("Текст. " * 100) + "\n2. РАЗДЕЛ 2\n" + ("Текст. " * 100),
        "TEST-001"
    )

    indices = [c["chunk_index"] for c in chunks]
    assert indices == list(range(len(chunks)))  # 0, 1, 2, ...
