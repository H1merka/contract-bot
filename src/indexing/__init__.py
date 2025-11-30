"""
Indexing Pipeline

Orchestrates document indexing from Google Sheets/Docs to vector database.
"""

from src.indexing.chunker import LegalDocumentChunker
from src.indexing.alias_generator import AliasGenerator
from src.indexing.pipeline import run_full_indexing, index_single_contract

__all__ = [
    "LegalDocumentChunker",
    "AliasGenerator",
    "run_full_indexing",
    "index_single_contract",
]
