"""
Smart Legal Document Chunker

Splits legal documents into chunks with section awareness.
"""

import re
import logging
from typing import List, Dict, Optional

from langchain.text_splitter import RecursiveCharacterTextSplitter

from src.config import settings

logger = logging.getLogger(__name__)


class LegalDocumentChunker:
    """
    Smart chunker for legal documents with section awareness.

    Recognizes common legal document structures:
    - "1. ПРЕДМЕТ ДОГОВОРА"
    - "1.1. Исполнитель обязуется..."
    - "Статья 1. Общие положения"
    - "Раздел I. ОБЩИЕ ПОЛОЖЕНИЯ"
    """

    # Regex patterns for detecting section headers
    SECTION_PATTERNS = [
        r'(?=\n\s*\d+\.\s+[А-ЯЁA-Z])',       # "1. ПРЕДМЕТ"
        r'(?=\n\s*\d+\.\d+\.\s)',              # "1.1. "
        r'(?=\n\s*Статья\s+\d+)',              # "Статья 1"
        r'(?=\n\s*Раздел\s+[IVX\d]+)',         # "Раздел I"
    ]

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None
    ):
        """
        Initialize chunker.

        Args:
            chunk_size: Maximum chunk size in characters
            chunk_overlap: Overlap between chunks
        """
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP
        self.min_chunk_size = 100

        # Fallback splitter for large sections
        self.fallback_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

        logger.debug(
            f"Initialized chunker (size: {self.chunk_size}, "
            f"overlap: {self.chunk_overlap})"
        )

    def chunk_document(
        self,
        text: str,
        contract_number: str
    ) -> List[Dict]:
        """
        Split document into chunks with metadata.

        Args:
            text: Full document text
            contract_number: Contract number for reference

        Returns:
            List of chunk dictionaries with metadata
        """
        if not text or len(text.strip()) < self.min_chunk_size:
            logger.warning(f"Document too short to chunk: {contract_number}")
            return []

        chunks = []

        # First, try to split by sections
        sections = self._split_by_sections(text)

        for section in sections:
            section_hint = self._extract_section_hint(section)

            # If section is too large, split it further
            if len(section) > self.chunk_size * 1.5:
                sub_chunks = self.fallback_splitter.split_text(section)
                for sub_chunk in sub_chunks:
                    if len(sub_chunk.strip()) >= self.min_chunk_size:
                        chunks.append({
                            "text": sub_chunk.strip(),
                            "section_hint": section_hint,
                            "chunk_index": len(chunks),
                            "contract_number": contract_number
                        })
            else:
                # Section fits in one chunk
                if len(section.strip()) >= self.min_chunk_size:
                    chunks.append({
                        "text": section.strip(),
                        "section_hint": section_hint,
                        "chunk_index": len(chunks),
                        "contract_number": contract_number
                    })

        # If no sections detected, use fallback splitting
        if not chunks:
            logger.debug(f"No sections found, using fallback splitter for {contract_number}")
            raw_chunks = self.fallback_splitter.split_text(text)
            for i, chunk in enumerate(raw_chunks):
                if len(chunk.strip()) >= self.min_chunk_size:
                    chunks.append({
                        "text": chunk.strip(),
                        "section_hint": None,
                        "chunk_index": i,
                        "contract_number": contract_number
                    })

        logger.info(f"Split document {contract_number} into {len(chunks)} chunks")
        return chunks

    def _split_by_sections(self, text: str) -> List[str]:
        """
        Split text by section headers.

        Args:
            text: Full document text

        Returns:
            List of section texts
        """
        # Combine all patterns
        combined_pattern = '|'.join(self.SECTION_PATTERNS)

        # Split by pattern
        sections = re.split(combined_pattern, text)

        # Filter out empty sections
        sections = [s for s in sections if s and s.strip()]

        return sections

    def _extract_section_hint(self, text: str) -> Optional[str]:
        """
        Extract section hint from text beginning.

        Args:
            text: Section text

        Returns:
            Section hint string or None
        """
        # Look at first 100 characters
        first_part = text[:100]

        # Try to match section headers
        # Pattern: "1. ПРЕДМЕТ ДОГОВОРА"
        match = re.match(r'^\s*(\d+\.)\s*([А-ЯЁA-Z][А-ЯЁA-Z\s]+)', first_part)
        if match:
            return f"{match.group(1)} {match.group(2).strip()}"

        # Pattern: "1.1. "
        match = re.match(r'^\s*(\d+\.\d+\.)', first_part)
        if match:
            return f"п. {match.group(1)}"

        # Pattern: "Статья 1"
        match = re.match(r'^\s*(Статья\s+\d+)', first_part)
        if match:
            return match.group(1)

        # Pattern: "Раздел I"
        match = re.match(r'^\s*(Раздел\s+[IVX\d]+)', first_part)
        if match:
            return match.group(1)

        return None

    @staticmethod
    def create_metadata_chunk(
        contract_number: str,
        metadata_fields: Dict[str, any]
    ) -> Dict:
        """
        Create a single chunk from contract metadata.

        Used when no document text is available - allows RAG to answer
        questions based on contract metadata from Google Sheets.

        Args:
            contract_number: Contract number
            metadata_fields: Dictionary of metadata fields

        Returns:
            Chunk dictionary with metadata text

        Example:
            >>> chunker = LegalDocumentChunker()
            >>> metadata = {
            ...     "organization_name": "ООО Тест",
            ...     "amount": 100000,
            ...     "status": "Действует"
            ... }
            >>> chunk = chunker.create_metadata_chunk("123", metadata)
            >>> print(chunk["text"])
            Организация: ООО Тест
            Сумма (руб): 100000
            Статус: Действует
        """
        # Собираем все непустые поля
        parts = []

        # Определяем читаемые названия полей
        field_labels = {
            "organization_name": "Организация",
            "document_type": "Тип документа",
            "contract_date": "Дата договора",
            "amount": "Сумма (руб)",
            "status": "Статус",
            "service_type": "Тип услуги",
            "validity_period": "Срок действия",
            "signing_date": "Дата подписания",
            "carrier": "Носитель",
            "prolongation": "Пролонгация",
            "responsible_person": "Ответственный",
            "parent_contract_number": "Доп. соглашение к договору",
            "comments": "Комментарии",
            "project": "Проект",
        }

        # Собираем все заполненные поля
        for field, label in field_labels.items():
            value = metadata_fields.get(field)
            if value:
                parts.append(f"{label}: {value}")

        metadata_text = "\n".join(parts)

        return {
            "text": metadata_text,
            "section_hint": "Метаданные договора",
            "chunk_index": 0,
            "contract_number": contract_number,
            "is_metadata_only": True
        }
