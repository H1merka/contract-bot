#!/usr/bin/env python3
"""
Проверка данных ООО Посейдон в Google Sheets
"""

import asyncio
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.google_api.sheets import get_all_contracts
from src.utils.logging import setup_logging


async def main():
    setup_logging(log_level="ERROR")  # Минимизируем шум

    print("=" * 80)
    print("ПРОВЕРКА ДАННЫХ ООО ПОСЕЙДОН В GOOGLE SHEETS")
    print("=" * 80)

    try:
        # Загружаем все контракты из Google Sheets
        print("\n🔍 Загрузка данных из Google Sheets...")
        all_contracts = await get_all_contracts()
        print(f"✅ Загружено {len(all_contracts)} строк")

        # Ищем все записи с Посейдоном
        poseidon_contracts = [
            c for c in all_contracts
            if "посейдон" in c.get("organization_name", "").lower()
        ]

        print(f"\n📊 Найдено записей с 'Посейдон': {len(poseidon_contracts)}")

        if poseidon_contracts:
            print("\n" + "=" * 80)
            print("ДАННЫЕ ПО ООО ПОСЕЙДОН ИЗ GOOGLE SHEETS:")
            print("=" * 80)

            for i, contract in enumerate(poseidon_contracts, 1):
                print(f"\n📄 Запись #{i}:")
                print(f"   Организация: {contract.get('organization_name')}")
                print(f"   Номер договора: {contract.get('contract_number')}")
                print(f"   Тип документа: {contract.get('document_type')}")
                print(f"   Дата: {contract.get('contract_date')}")
                print(f"   Сумма: {contract.get('amount')}")
                print(f"   Статус: {contract.get('status')}")
                print(f"   Google Docs URL: {contract.get('google_doc_url')}")
                print(f"   Строка в таблице: {contract.get('spreadsheet_row_id')}")
                print(f"   Ответственный: {contract.get('responsible_person')}")
                print(f"   Автогенерированный номер: {contract.get('_is_auto_generated_number', False)}")

                # Проверка критических полей
                warnings = []
                if not contract.get('google_doc_url'):
                    warnings.append("⚠️  Отсутствует Google Docs URL!")
                if contract.get('_is_auto_generated_number'):
                    warnings.append("⚠️  Номер договора был автогенерирован (отсутствовал в источнике)")
                if not contract.get('contract_number'):
                    warnings.append("❌ КРИТИЧНО: Отсутствует номер договора!")

                if warnings:
                    print("\n   Предупреждения:")
                    for warning in warnings:
                        print(f"      {warning}")

        else:
            print("\n❌ В Google Sheets НЕТ записей с названием 'Посейдон'!")
            print("\nПроверьте:")
            print("  1. Правильно ли указано название организации в таблице")
            print("  2. Есть ли вообще строки для этой организации")
            print("  3. Имеет ли Service Account доступ к таблице")

        # Проверяем другие организации для сравнения
        print("\n" + "=" * 80)
        print("СТАТИСТИКА ПО ДРУГИМ ОРГАНИЗАЦИЯМ (для сравнения):")
        print("=" * 80)

        org_counts = {}
        for contract in all_contracts:
            org_name = contract.get("organization_name", "UNKNOWN")
            org_counts[org_name] = org_counts.get(org_name, 0) + 1

        # Топ 10 организаций
        sorted_orgs = sorted(org_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        print("\nТоп 10 организаций по количеству договоров:")
        for org_name, count in sorted_orgs:
            print(f"  {count:3d} договоров - {org_name}")

    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
