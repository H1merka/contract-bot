#!/usr/bin/env python3
"""
Проверка новой организации в Google Sheets и БД
"""

import asyncio
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.google_api.sheets import get_all_contracts
from src.database.connection import get_session
from src.database.repository import OrganizationRepository
from src.utils.logging import setup_logging


async def main():
    setup_logging(log_level="ERROR")

    print("=" * 80)
    print("ПРОВЕРКА НОВЫХ ОРГАНИЗАЦИЙ")
    print("=" * 80)

    # 1. Загрузить все из Google Sheets
    print("\n🔍 Загрузка данных из Google Sheets...")
    sheets_contracts = await get_all_contracts()
    print(f"✅ Загружено {len(sheets_contracts)} строк из Google Sheets")

    # Извлечь уникальные организации из Google Sheets
    sheets_orgs = set()
    for contract in sheets_contracts:
        org_name = contract.get("organization_name", "").strip()
        if org_name:
            sheets_orgs.add(org_name)

    print(f"📊 Уникальных организаций в Google Sheets: {len(sheets_orgs)}")

    # 2. Загрузить все из БД
    print("\n🔍 Загрузка данных из БД...")
    async for session in get_session():
        db_orgs_list = await OrganizationRepository.get_all_organizations(session)
        break  # Only need one session

    db_orgs = {org.canonical_name for org in db_orgs_list}
    print(f"📊 Организаций в БД: {len(db_orgs)}")

    # 3. Найти разницу
    print("\n" + "=" * 80)
    print("НОВЫЕ ОРГАНИЗАЦИИ (есть в Google Sheets, нет в БД):")
    print("=" * 80)

    new_orgs = sheets_orgs - db_orgs

    if new_orgs:
        print(f"\n✅ Найдено {len(new_orgs)} новых организаций:\n")
        for i, org_name in enumerate(sorted(new_orgs), 1):
            print(f"{i:2d}. {org_name}")

            # Найти контракты этой организации
            org_contracts = [
                c for c in sheets_contracts
                if c.get("organization_name", "").strip() == org_name
            ]
            print(f"    Договоров в Google Sheets: {len(org_contracts)}")

            # Показать первый договор
            if org_contracts:
                first_contract = org_contracts[0]
                print(f"    Пример договора:")
                print(f"      - Номер: {first_contract.get('contract_number')}")
                print(f"      - Строка: {first_contract.get('spreadsheet_row_id')}")
                url = first_contract.get('google_doc_url') or 'N/A'
                url_display = url[:60] if len(url) > 60 else url
                print(f"      - URL: {url_display}...")
    else:
        print("\n❌ Новых организаций не найдено!")
        print("Все организации из Google Sheets уже в БД.")

    # 4. Показать последние добавленные в Google Sheets (по row_id)
    print("\n" + "=" * 80)
    print("ПОСЛЕДНИЕ 10 СТРОК В GOOGLE SHEETS:")
    print("=" * 80)

    sorted_contracts = sorted(
        sheets_contracts,
        key=lambda x: x.get("spreadsheet_row_id", 0),
        reverse=True
    )[:10]

    for contract in sorted_contracts:
        row_id = contract.get("spreadsheet_row_id")
        org_name = contract.get("organization_name", "N/A")
        contract_num = contract.get("contract_number", "N/A")
        print(f"Row {row_id:3d}: {org_name} - договор {contract_num}")


if __name__ == "__main__":
    asyncio.run(main())
