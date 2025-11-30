"""
Qdrant Collection Schemas

Defines vector collection configurations for organizations and contract chunks.
"""

from qdrant_client.models import Distance, VectorParams

# Collection names
ORGANIZATIONS_COLLECTION = "organizations"
CONTRACT_CHUNKS_COLLECTION = "contract_chunks"

# Vector configuration for Gemini embeddings
# gemini-embedding-001 produces 3072-dimensional vectors
VECTOR_SIZE = 3072

# Organizations collection configuration
# Used for semantic organization search
ORGANIZATIONS_CONFIG = VectorParams(
    size=VECTOR_SIZE,
    distance=Distance.COSINE  # Cosine similarity for semantic search
)

# Organizations collection payload schema:
# {
#     "organization_id": int,
#     "canonical_name": str,
#     "aliases": List[str],  # All aliases joined for search
#     "responsible_person": Optional[str]
# }

# Contract chunks collection configuration
# Used for RAG retrieval
CONTRACT_CHUNKS_CONFIG = VectorParams(
    size=VECTOR_SIZE,
    distance=Distance.COSINE
)

# Contract chunks collection payload schema:
# {
#     "chunk_text": str,              # Actual chunk text
#     "organization_id": int,         # For filtering by organization
#     "organization_name": str,       # For display
#     "contract_id": int,             # Link to database contract
#     "contract_number": str,         # For source references
#     "document_type": Optional[str], # "Договор", "Доп.соглашение"
#     "parent_contract_number": Optional[str],
#     "section_hint": Optional[str],  # "1. ПРЕДМЕТ ДОГОВОРА", "п. 2.3"
#     "chunk_index": int              # Order in document
# }
