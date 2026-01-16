#!/usr/bin/env python3
"""
Manually index Горчица organization in Qdrant
"""
import asyncio
from src.database.connection import get_session
from src.database.repository import OrganizationRepository
from src.indexing.alias_generator import AliasGenerator
from src.rag.embeddings import get_embeddings
from src.vector_store.search import index_organization, delete_organization_vectors

async def main():
    print("=== Indexing Горчица organization in Qdrant ===\n")

    async for session in get_session():
        # Get organization
        org = await OrganizationRepository.get_organization_by_name(session, "Горчица")

        if not org:
            print("❌ Organization 'Горчица' not found in database")
            return

        print(f"Found organization: {org.canonical_name} (id: {org.id})")

        # Get aliases from database directly (avoid lazy loading issue)
        from src.database.models import OrganizationAlias
        from sqlalchemy import select as sql_select

        alias_query = sql_select(OrganizationAlias).where(
            OrganizationAlias.organization_id == org.id
        )
        alias_result = await session.execute(alias_query)
        existing_aliases = alias_result.scalars().all()

        if not existing_aliases:
            # Generate new aliases
            alias_gen = AliasGenerator()
            aliases = alias_gen.generate_aliases(org.canonical_name)
            await OrganizationRepository.add_aliases(session, org.id, aliases)
            print(f"  Generated {len(aliases)} aliases")
        else:
            # Use existing aliases
            aliases = [(a.alias, 1.0) for a in existing_aliases]
            print(f"  Using {len(aliases)} existing aliases: {', '.join([a[0] for a in aliases[:5]])}")

        # Delete old vectors (if any)
        await delete_organization_vectors(org.id)
        print(f"  Deleted old vectors (if any)")

        # Generate embedding
        embeddings = get_embeddings()
        org_text = f"{org.canonical_name} {' '.join([a[0] for a in aliases])}"
        org_embedding = await embeddings.aembed_query(org_text)
        print(f"  Generated embedding for: '{org_text[:100]}...'")

        # Index in Qdrant
        indexed = await index_organization(
            organization_id=org.id,
            canonical_name=org.canonical_name,
            aliases=[a[0] for a in aliases],
            embedding=org_embedding
        )

        if indexed:
            print(f"  ✅ Successfully indexed {org.canonical_name} (ID: {org.id}) in Qdrant")
        else:
            print(f"  ❌ Failed to index {org.canonical_name}")

if __name__ == "__main__":
    asyncio.run(main())
