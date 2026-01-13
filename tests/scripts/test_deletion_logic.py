#!/usr/bin/env python
"""
Test script for contract deletion logic.

Tests the detection of contracts that should be deleted when rows are removed from Google Sheets.
"""

import asyncio
import logging
from typing import List, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def simulate_deletion_detection(
    current_row_ids: Set[int],
    db_contracts: List[tuple[int, int, str]]
) -> tuple[List[int], List[tuple[int, int, str]]]:
    """
    Simulate the deletion detection logic from run_full_indexing().

    Args:
        current_row_ids: Set of row IDs currently in Google Sheets
        db_contracts: List of (contract_id, row_id, contract_number) from database

    Returns:
        Tuple of (deleted_row_ids, deleted_contracts_info)
    """
    deleted_row_ids = []
    deleted_contracts_info = []

    for contract_id, row_id, contract_number in db_contracts:
        if row_id and row_id not in current_row_ids:
            deleted_row_ids.append(row_id)
            deleted_contracts_info.append((contract_id, row_id, contract_number))

    return deleted_row_ids, deleted_contracts_info


def test_case_1_no_deletions():
    """Test: All DB contracts exist in sheets - no deletions expected."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST CASE 1: No deletions (all contracts in sync)")
    logger.info("=" * 60)

    # Simulate: Google Sheets has rows 2, 3, 4, 5
    current_row_ids = {2, 3, 4, 5}

    # Simulate: Database has same contracts
    db_contracts = [
        (1, 2, "DOG-001"),
        (2, 3, "DOG-002"),
        (3, 4, "DOG-003"),
        (4, 5, "DOG-004"),
    ]

    deleted_row_ids, deleted_info = simulate_deletion_detection(current_row_ids, db_contracts)

    logger.info(f"Current sheet row IDs: {sorted(current_row_ids)}")
    logger.info(f"DB contracts: {len(db_contracts)}")
    logger.info(f"Deleted row IDs: {deleted_row_ids}")
    logger.info(f"Deleted contracts: {deleted_info}")

    assert len(deleted_row_ids) == 0, "Expected no deletions"
    logger.info("✅ PASSED: No deletions detected as expected")


def test_case_2_single_deletion():
    """Test: One contract deleted from sheets."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST CASE 2: Single deletion")
    logger.info("=" * 60)

    # Simulate: Google Sheets has rows 2, 3, 5 (row 4 deleted)
    current_row_ids = {2, 3, 5}

    # Simulate: Database still has row 4
    db_contracts = [
        (1, 2, "DOG-001"),
        (2, 3, "DOG-002"),
        (3, 4, "DOG-003"),  # This should be deleted
        (4, 5, "DOG-004"),
    ]

    deleted_row_ids, deleted_info = simulate_deletion_detection(current_row_ids, db_contracts)

    logger.info(f"Current sheet row IDs: {sorted(current_row_ids)}")
    logger.info(f"DB contracts: {len(db_contracts)}")
    logger.info(f"Deleted row IDs: {deleted_row_ids}")
    logger.info(f"Deleted contracts: {deleted_info}")

    assert len(deleted_row_ids) == 1, "Expected 1 deletion"
    assert 4 in deleted_row_ids, "Expected row 4 to be deleted"
    assert deleted_info[0][2] == "DOG-003", "Expected contract DOG-003 to be deleted"
    logger.info("✅ PASSED: Single deletion detected correctly")


def test_case_3_multiple_deletions():
    """Test: Multiple contracts deleted from sheets."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST CASE 3: Multiple deletions")
    logger.info("=" * 60)

    # Simulate: Google Sheets has rows 2, 5 (rows 3, 4, 6 deleted)
    current_row_ids = {2, 5}

    # Simulate: Database still has rows 3, 4, 6
    db_contracts = [
        (1, 2, "DOG-001"),
        (2, 3, "DOG-002"),  # Should be deleted
        (3, 4, "DOG-003"),  # Should be deleted
        (4, 5, "DOG-004"),
        (5, 6, "DOG-005"),  # Should be deleted
    ]

    deleted_row_ids, deleted_info = simulate_deletion_detection(current_row_ids, db_contracts)

    logger.info(f"Current sheet row IDs: {sorted(current_row_ids)}")
    logger.info(f"DB contracts: {len(db_contracts)}")
    logger.info(f"Deleted row IDs: {deleted_row_ids}")
    logger.info(f"Deleted contracts: {deleted_info}")

    assert len(deleted_row_ids) == 3, "Expected 3 deletions"
    assert set(deleted_row_ids) == {3, 4, 6}, "Expected rows 3, 4, 6 to be deleted"
    logger.info("✅ PASSED: Multiple deletions detected correctly")


def test_case_4_all_deleted():
    """Test: All contracts deleted from sheets."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST CASE 4: All contracts deleted")
    logger.info("=" * 60)

    # Simulate: Google Sheets is empty
    current_row_ids = set()

    # Simulate: Database has contracts
    db_contracts = [
        (1, 2, "DOG-001"),
        (2, 3, "DOG-002"),
        (3, 4, "DOG-003"),
    ]

    deleted_row_ids, deleted_info = simulate_deletion_detection(current_row_ids, db_contracts)

    logger.info(f"Current sheet row IDs: {sorted(current_row_ids)}")
    logger.info(f"DB contracts: {len(db_contracts)}")
    logger.info(f"Deleted row IDs: {deleted_row_ids}")
    logger.info(f"Deleted contracts: {deleted_info}")

    assert len(deleted_row_ids) == 3, "Expected all 3 contracts to be deleted"
    logger.info("✅ PASSED: All deletions detected correctly")


def test_case_5_new_contracts_only():
    """Test: Only new contracts in sheets (DB empty)."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST CASE 5: New contracts only (empty DB)")
    logger.info("=" * 60)

    # Simulate: Google Sheets has new contracts
    current_row_ids = {2, 3, 4}

    # Simulate: Database is empty
    db_contracts = []

    deleted_row_ids, deleted_info = simulate_deletion_detection(current_row_ids, db_contracts)

    logger.info(f"Current sheet row IDs: {sorted(current_row_ids)}")
    logger.info(f"DB contracts: {len(db_contracts)}")
    logger.info(f"Deleted row IDs: {deleted_row_ids}")
    logger.info(f"Deleted contracts: {deleted_info}")

    assert len(deleted_row_ids) == 0, "Expected no deletions"
    logger.info("✅ PASSED: No deletions when DB is empty")


def test_case_6_none_row_ids():
    """Test: Contracts with None row_id are ignored."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST CASE 6: Contracts with None row_id")
    logger.info("=" * 60)

    # Simulate: Google Sheets has rows 2, 3
    current_row_ids = {2, 3}

    # Simulate: Database has some contracts with None row_id
    db_contracts = [
        (1, 2, "DOG-001"),
        (2, None, "DOG-002"),  # Should be ignored
        (3, 3, "DOG-003"),
        (4, None, "DOG-004"),  # Should be ignored
    ]

    deleted_row_ids, deleted_info = simulate_deletion_detection(current_row_ids, db_contracts)

    logger.info(f"Current sheet row IDs: {sorted(current_row_ids)}")
    logger.info(f"DB contracts: {len(db_contracts)}")
    logger.info(f"Deleted row IDs: {deleted_row_ids}")
    logger.info(f"Deleted contracts: {deleted_info}")

    assert len(deleted_row_ids) == 0, "Expected no deletions (None row_ids ignored)"
    logger.info("✅ PASSED: None row_ids correctly ignored")


def run_all_tests():
    """Run all test cases."""
    logger.info("\n" + "=" * 60)
    logger.info("TESTING CONTRACT DELETION DETECTION LOGIC")
    logger.info("=" * 60)

    tests = [
        test_case_1_no_deletions,
        test_case_2_single_deletion,
        test_case_3_multiple_deletions,
        test_case_4_all_deleted,
        test_case_5_new_contracts_only,
        test_case_6_none_row_ids,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            logger.error(f"❌ FAILED: {test.__name__}: {e}")
            failed += 1
        except Exception as e:
            logger.error(f"❌ ERROR in {test.__name__}: {e}", exc_info=True)
            failed += 1

    logger.info("\n" + "=" * 60)
    logger.info(f"TEST RESULTS: {passed} passed, {failed} failed")
    logger.info("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
