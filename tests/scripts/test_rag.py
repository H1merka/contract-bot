#!/usr/bin/env python3
"""
Manual test script for RAG functionality.

Usage:
    python tests/scripts/test_rag.py --org-id 1 --question "Какие условия оплаты?"
    python tests/scripts/test_rag.py --org-id 1 --question "Срок действия договора?" --enable-intent
    python tests/scripts/test_rag.py --help
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.rag.chain import run_rag_chain
from src.rag.llm import get_gemini_llm
from src.database.connection import get_session
from src.database.repository import OrganizationRepository
from src.utils.logging import setup_logging


async def test_rag_answer(
    org_id: int,
    question: str,
    enable_intent: bool = True,
    verbose: bool = False
):
    """
    Test RAG answer generation.

    Args:
        org_id: Organization ID
        question: User question
        enable_intent: Enable intent classification
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: RAG Answer Generation")
    print("=" * 60)

    print(f"\n📋 Organization ID: {org_id}")
    print(f"❓ Question: {question}")
    print(f"🎯 Intent classification: {'Enabled' if enable_intent else 'Disabled'}\n")

    try:
        # Get organization name
        async for session in get_session():
            org = await OrganizationRepository.get_by_id(session, org_id)
            if org:
                print(f"🏢 Organization: {org.canonical_name}\n")
            break

        # Run RAG chain
        print("🔄 Processing...")
        result = await run_rag_chain(
            question=question,
            organization_id=org_id,
            enable_intent=enable_intent
        )

        # Display results
        print("\n" + "=" * 60)
        print("RESULTS")
        print("=" * 60)

        if enable_intent and result.get('intent'):
            print(f"\n🎯 Detected Intent: {result['intent']}")

        print(f"\n📄 Answer:\n")
        print(result.get('answer', 'No answer generated'))

        if verbose:
            print(f"\n📊 Metadata:")
            print(f"  Chunks used: {len(result.get('chunks_used', []))}")
            print(f"  Total tokens: {result.get('total_tokens', 'N/A')}")

            if result.get('chunks_used'):
                print(f"\n📚 Retrieved chunks:")
                for i, chunk in enumerate(result['chunks_used'], 1):
                    print(f"\n  {i}. Contract: {chunk.get('contract_number')}")
                    print(f"     Section: {chunk.get('section_hint', 'N/A')}")
                    print(f"     Score: {chunk.get('score', 0):.4f}")
                    print(f"     Preview: {chunk.get('text', '')[:150]}...")

        return result

    except Exception as e:
        print(f"\n❌ RAG answer generation failed: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return None


async def test_intent_classification(questions: list, verbose: bool = False):
    """
    Test intent classification for multiple questions.

    Args:
        questions: List of questions to classify
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Intent Classification")
    print("=" * 60)

    llm = get_gemini_llm()

    print(f"\n🎯 Classifying {len(questions)} questions...\n")

    for i, question in enumerate(questions, 1):
        try:
            intent = await llm.classify_intent(question)
            print(f"{i}. Question: {question}")
            print(f"   Intent: {intent}\n")

        except Exception as e:
            print(f"{i}. Question: {question}")
            print(f"   Error: {e}\n")


async def test_rag_multiple_questions(
    org_id: int,
    questions: list,
    enable_intent: bool = True,
    verbose: bool = False
):
    """
    Test RAG with multiple questions.

    Args:
        org_id: Organization ID
        questions: List of questions
        enable_intent: Enable intent classification
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Multiple Questions RAG")
    print("=" * 60)

    print(f"\n📋 Organization ID: {org_id}")
    print(f"📝 Questions: {len(questions)}\n")

    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 60}")
        print(f"Question {i}/{len(questions)}: {question}")
        print('─' * 60)

        result = await run_rag_chain(
            question=question,
            organization_id=org_id,
            enable_intent=enable_intent
        )

        if result:
            if enable_intent and result.get('intent'):
                print(f"🎯 Intent: {result['intent']}")

            print(f"\n📄 Answer:")
            print(result.get('answer', 'No answer'))
        else:
            print("❌ Failed to generate answer")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Test RAG functionality",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single question
  python tests/scripts/test_rag.py --org-id 1 --question "Какие условия оплаты?"

  # With intent classification
  python tests/scripts/test_rag.py --org-id 1 --question "Срок действия?" --enable-intent

  # Multiple questions
  python tests/scripts/test_rag.py --org-id 1 --multiple-questions

  # Test intent classification
  python tests/scripts/test_rag.py --test-intent
        """
    )

    parser.add_argument(
        "--org-id",
        type=int,
        metavar="ID",
        help="Organization ID"
    )

    parser.add_argument(
        "--question",
        type=str,
        metavar="QUESTION",
        help="Question to ask"
    )

    parser.add_argument(
        "--enable-intent",
        action="store_true",
        help="Enable intent classification"
    )

    parser.add_argument(
        "--multiple-questions",
        action="store_true",
        help="Test with predefined multiple questions"
    )

    parser.add_argument(
        "--test-intent",
        action="store_true",
        help="Test intent classification only"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output"
    )

    args = parser.parse_args()

    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    setup_logging(log_level=log_level)

    # Predefined questions for testing
    test_questions = [
        "Какие условия оплаты по договору?",
        "Каков срок действия договора?",
        "Кто ответственное лицо?",
        "Какая сумма договора?",
        "Есть ли пролонгация?"
    ]

    # Run tests
    if args.test_intent:
        asyncio.run(test_intent_classification(test_questions, args.verbose))

    elif args.multiple_questions:
        if not args.org_id:
            print("❌ Error: --org-id required")
            sys.exit(1)
        asyncio.run(test_rag_multiple_questions(
            args.org_id,
            test_questions,
            args.enable_intent,
            args.verbose
        ))

    elif args.question:
        if not args.org_id:
            print("❌ Error: --org-id required")
            sys.exit(1)
        asyncio.run(test_rag_answer(
            args.org_id,
            args.question,
            args.enable_intent,
            args.verbose
        ))

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
