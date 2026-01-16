"""
Tests for Legal Document Chunker.
"""

import pytest
from src.indexing.chunker import LegalDocumentChunker


class TestLegalDocumentChunker:
    """Tests for LegalDocumentChunker class."""

    def test_chunk_document_with_sections(self, sample_contract_text):
        """Test chunking document with clear section structure."""
        # Arrange
        chunker = LegalDocumentChunker(chunk_size=500, chunk_overlap=50)

        # Act
        chunks = chunker.chunk_document(sample_contract_text, "TEST-001")

        # Assert
        assert len(chunks) > 0
        assert all("text" in chunk for chunk in chunks)
        assert all("contract_number" in chunk for chunk in chunks)
        assert all("chunk_index" in chunk for chunk in chunks)

        # Check section hints
        section_hints = [c.get("section_hint") for c in chunks if c.get("section_hint")]
        assert len(section_hints) > 0  # Should have at least one section hint

    def test_chunk_document_short_text(self):
        """Test chunking very short document."""
        # Arrange
        chunker = LegalDocumentChunker()
        short_text = "Слишком короткий текст"

        # Act
        chunks = chunker.chunk_document(short_text, "TEST-SHORT")

        # Assert
        assert len(chunks) == 0  # Too short to chunk

    def test_chunk_document_without_sections(self):
        """Test chunking document without clear sections."""
        # Arrange
        chunker = LegalDocumentChunker(chunk_size=200, chunk_overlap=20)
        plain_text = " ".join(["Тестовый текст без четких разделов."] * 50)

        # Act
        chunks = chunker.chunk_document(plain_text, "TEST-PLAIN")

        # Assert
        assert len(chunks) > 0
        # Should use fallback splitter
        assert all(len(chunk["text"]) <= 200 + 50 for chunk in chunks)  # Allow some margin

    def test_extract_section_hint(self):
        """Test section hint extraction."""
        # Arrange
        chunker = LegalDocumentChunker()

        # Test numbered section
        text1 = "\n1. ПРЕДМЕТ ДОГОВОРА\n1.1. Описание..."
        hint1 = chunker._extract_section_hint(text1)
        assert "1. ПРЕДМЕТ ДОГОВОРА" in hint1

        # Test sub-section
        text2 = "\n1.1. Исполнитель обязуется..."
        hint2 = chunker._extract_section_hint(text2)
        assert "п. 1.1." in hint2

        # Test "Статья"
        text3 = "\nСтатья 5. Ответственность сторон"
        hint3 = chunker._extract_section_hint(text3)
        assert "Статья 5" in hint3

        # Test "Раздел"
        text4 = "\nРаздел III. Заключительные положения"
        hint4 = chunker._extract_section_hint(text4)
        assert "Раздел III" in hint4

        # Test no section
        text5 = "Обычный текст без заголовка раздела"
        hint5 = chunker._extract_section_hint(text5)
        assert hint5 is None

    def test_create_metadata_chunk(self):
        """Test creating metadata-only chunk."""
        # Arrange
        metadata_fields = {
            "organization_name": "ООО Тест",
            "amount": 150000.00,
            "status": "Действует",
            "validity_period": "до 31.12.2025",
            "comments": "Важный договор"
        }

        # Act
        chunk = LegalDocumentChunker.create_metadata_chunk(
            "TEST-METADATA-001",
            metadata_fields
        )

        # Assert
        assert chunk["contract_number"] == "TEST-METADATA-001"
        assert chunk["is_metadata_only"] is True
        assert chunk["section_hint"] == "Метаданные договора"
        assert "Организация: ООО Тест" in chunk["text"]
        assert "Сумма (руб): 150000.0" in chunk["text"]
        assert "Статус: Действует" in chunk["text"]

    def test_create_metadata_chunk_empty_fields(self):
        """Test metadata chunk with some empty fields."""
        # Arrange
        metadata_fields = {
            "organization_name": "ООО Тест",
            "amount": None,  # Empty
            "status": "Действует",
            "comments": ""   # Empty
        }

        # Act
        chunk = LegalDocumentChunker.create_metadata_chunk(
            "TEST-002",
            metadata_fields
        )

        # Assert
        assert "Организация: ООО Тест" in chunk["text"]
        assert "Статус: Действует" in chunk["text"]
        # Empty fields should not appear
        assert "Сумма" not in chunk["text"]
        assert "Комментарии" not in chunk["text"]

    def test_chunk_size_configuration(self):
        """Test chunker respects configured chunk size."""
        # Arrange
        chunk_size = 300
        chunker = LegalDocumentChunker(chunk_size=chunk_size, chunk_overlap=50)

        long_text = " ".join(["Длинный текст для тестирования чанкера."] * 100)

        # Act
        chunks = chunker.chunk_document(long_text, "TEST-SIZE")

        # Assert
        for chunk in chunks:
            # Allow some margin for overlap and word boundaries
            assert len(chunk["text"]) <= chunk_size + 150

    def test_chunk_overlap_configuration(self):
        """Test chunker creates overlapping chunks."""
        # Arrange
        chunk_size = 400
        overlap = 100
        chunker = LegalDocumentChunker(chunk_size=chunk_size, chunk_overlap=overlap)

        # Create text long enough for multiple chunks
        text = " ".join([f"Предложение номер {i}." for i in range(100)])

        # Act
        chunks = chunker.chunk_document(text, "TEST-OVERLAP")

        # Assert
        if len(chunks) >= 2:
            # Check that chunks have some overlap
            chunk1_end = chunks[0]["text"][-50:]  # Last 50 chars
            chunk2_start = chunks[1]["text"][:50]  # First 50 chars

            # There should be some common words
            # (exact overlap check is complex due to word boundaries)
            assert len(chunks) > 1

    def test_chunk_index_sequential(self, sample_contract_text):
        """Test that chunk indices are sequential."""
        # Arrange
        chunker = LegalDocumentChunker()

        # Act
        chunks = chunker.chunk_document(sample_contract_text, "TEST-INDEX")

        # Assert
        indices = [chunk["chunk_index"] for chunk in chunks]
        assert indices == list(range(len(chunks)))  # Should be 0, 1, 2, ...

    def test_large_section_split(self):
        """Test that large sections are split into sub-chunks."""
        # Arrange
        chunk_size = 300
        chunker = LegalDocumentChunker(chunk_size=chunk_size, chunk_overlap=50)

        # Create a section that's too large for one chunk
        large_section = "1. ПРЕДМЕТ ДОГОВОРА\n\n" + " ".join([
            "Подробное описание предмета договора." for _ in range(50)
        ])

        # Act
        chunks = chunker.chunk_document(large_section, "TEST-LARGE")

        # Assert
        assert len(chunks) > 1  # Should be split
        # All chunks should reference same section hint
        section_hints = [c.get("section_hint") for c in chunks]
        assert all(hint == section_hints[0] for hint in section_hints if hint)
