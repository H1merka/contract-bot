#!/usr/bin/env python3
"""
Диагностический скрипт для проверки проблемы с ООО Посейдон.

Проверяет:
1. Данные в Google Sheets
2. Данные в SQLite БД
3. Данные в Qdrant векторной БД
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.google_api.sheets import get_all_contracts
from src.database.connection import get_session
from src.database.repository import OrganizationRepository, ContractRepository
from src.vector_store.client import get_qdrant_client
from src.vector_store.collections import ORGANIZATIONS_COLLECTION, CONTRACT_CHUNKS_COLLECTION
from src.utils.logging import setup_logging


async def check_google_sheets():
    """Проверка данных в Google Sheets."""
    print("=" * 80)
    print("1. ПРОВЕРКА GOOGLE SHEETS")
    print("=" * 80)

    try:
        all_contracts = await get_all_contracts()
        print(f"\nВсего строк в таблице: {len(all_contracts)}")

        # Фильтруем по Посейдону
        poseidon_contracts = [
            c for c in all_contracts
            if "посейдон" in c.get("organization_name", "").lower()
        ]

        print(f"Строк с 'Посейдон': {len(poseidon_contracts)}")

        if poseidon_contracts:
            print("\nДанные из Google Sheets для Посейдона:")
            for i, contract in enumerate(poseidon_contracts, 1):
                print(f"\n  Запись {i}:")
                print(f"    Организация: {contract.get('organization_name')}")
                print(f"    Номер договора: {contract.get('contract_number')}")
                print(f"    Тип документа: {contract.get('document_type')}")
                print(f"    Дата: {contract.get('contract_date')}")
                print(f"    Сумма: {contract.get('amount')}")
                print(f"    Ссылка на документ: {contract.get('google_doc_url')}")
                print(f"    Статус: {contract.get('status')}")
                print(f"    Строка в таблице: {contract.get('spreadsheet_row_id')}")
        else:
            print("\n⚠️  В Google Sheets НЕТ записей с 'Посейдон'!")

        return poseidon_contracts

    except Exception as e:
        print(f"\n❌ Ошибка при чтении Google Sheets: {e}")
        import traceback
        traceback.print_exc()
        return []


async def check_sqlite_db():
    """Проверка данных в SQLite БД."""
    print("\n" + "=" * 80)
    print("2. ПРОВЕРКА SQLITE БД")
    print("=" * 80)

    try:
        async for session in get_session():
            # Ищем организацию
            org = await OrganizationRepository.get_organization_by_name(
                session, "ООО Посейдон"
            )

            if org:
                print(f"\n✅ Организация найдена в БД:")
                print(f"    ID: {org.id}")
                print(f"    Название: {org.canonical_name}")
                print(f"    Ответственный: {org.responsible_person}")
                print(f"    Создана: {org.created_at}")

                # Проверяем алиасы
                org_with_aliases = await OrganizationRepository.get_organization_by_id(
                    session, org.id, load_aliases=True
                )

                if org_with_aliases.aliases:
                    print(f"\n  Алиасы ({len(org_with_aliases.aliases)}):")
                    for alias in org_with_aliases.aliases:
                        print(f"    - {alias.alias} (normalized: {alias.alias_normalized})")

                # Проверяем договоры
                contracts = await ContractRepository.get_contracts_by_organization(
                    session, org.id
                )

                print(f"\n  Договоров в БД: {len(contracts)}")

                if contracts:
                    print("\n  Список договоров:")
                    for contract in contracts:
                        print(f"    - {contract.contract_number} (ID: {contract.id})")
                        print(f"      Тип: {contract.document_type}")
                        print(f"      Дата: {contract.contract_date}")
                        print(f"      Сумма: {contract.amount}")
                        print(f"      Текст извлечен: {contract.full_text_extracted}")
                        print(f"      Проиндексирован: {contract.chunks_indexed}")
                        print(f"      Строка в таблице: {contract.spreadsheet_row_id}")
                else:
                    print("\n  ⚠️  Договоров НЕТ в БД!")

                return org, contracts
            else:
                print("\n❌ Организация 'ООО Посейдон' НЕ НАЙДЕНА в БД!")
                return None, []

    except Exception as e:
        print(f"\n❌ Ошибка при работе с БД: {e}")
        import traceback
        traceback.print_exc()
        return None, []


def check_qdrant():
    """Проверка данных в Qdrant векторной БД."""
    print("\n" + "=" * 80)
    print("3. ПРОВЕРКА QDRANT ВЕКТОРНОЙ БД")
    print("=" * 80)

    try:
        client = get_qdrant_client()

        # Проверяем коллекцию организаций
        print(f"\nКоллекция организаций: {ORGANIZATIONS_COLLECTION}")
        org_collection = client.get_collection(ORGANIZATIONS_COLLECTION)
        print(f"  Всего векторов: {org_collection.points_count}")

        # Проверяем коллекцию чанков
        print(f"\nКоллекция чанков договоров: {CONTRACT_CHUNKS_COLLECTION}")
        chunks_collection = client.get_collection(CONTRACT_CHUNKS_COLLECTION)
        print(f"  Всего векторов: {chunks_collection.points_count}")

        # Ищем Посейдон в организациях (scroll через всю коллекцию)
        print("\n  Поиск Посейдона в векторах организаций...")
        scroll_result = client.scroll(
            collection_name=ORGANIZATIONS_COLLECTION,
            limit=1000,  # Получаем все точки
            with_payload=True
        )

        poseidon_found = False
        for point in scroll_result[0]:
            if "Посейдон" in point.payload.get("canonical_name", ""):
                poseidon_found = True
                print(f"    ✅ Найдена организация:")
                print(f"       ID в БД: {point.payload.get('organization_id')}")
                print(f"       Название: {point.payload.get('canonical_name')}")
                print(f"       Алиасы: {point.payload.get('aliases', [])}")
                org_id = point.payload.get('organization_id')
                break

        if not poseidon_found:
            print("    ⚠️  Организация Посейдон НЕ НАЙДЕНА в векторной БД!")
            return

        # Ищем чанки Посейдона
        if poseidon_found:
            print(f"\n  Поиск чанков договоров Посейдона (org_id={org_id})...")
            chunks_scroll = client.scroll(
                collection_name=CONTRACT_CHUNKS_COLLECTION,
                scroll_filter={
                    "must": [
                        {
                            "key": "organization_id",
                            "match": {"value": org_id}
                        }
                    ]
                },
                limit=1000,
                with_payload=True
            )

            chunks_count = len(chunks_scroll[0])
            print(f"    Найдено чанков: {chunks_count}")

            if chunks_count > 0:
                print("\n    Примеры чанков:")
                for i, chunk in enumerate(chunks_scroll[0][:3], 1):
                    print(f"      Чанк {i}:")
                    print(f"        Договор: {chunk.payload.get('contract_number')}")
                    print(f"        Текст (начало): {chunk.payload.get('chunk_text', '')[:100]}...")
                    print(f"        Сумма: {chunk.payload.get('amount')}")
                    print(f"        Статус: {chunk.payload.get('status')}")
            else:
                print("    ⚠️  Чанков договоров Посейдона НЕ НАЙДЕНО!")

    except Exception as e:
        print(f"\n❌ Ошибка при работе с Qdrant: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """Main function."""
    setup_logging(log_level="ERROR")  # Minimize noise

    print("\n" + "=" * 80)
    print("ДИАГНОСТИКА ПРОБЛЕМЫ С ООО ПОСЕЙДОН")
    print("=" * 80)

    # 1. Проверка Google Sheets
    sheets_data = await check_google_sheets()

    # 2. Проверка SQLite
    org, contracts = await check_sqlite_db()

    # 3. Проверка Qdrant
    check_qdrant()

    # Итоговый анализ
    print("\n" + "=" * 80)
    print("ИТОГОВЫЙ АНАЛИЗ")
    print("=" * 80)

    print(f"\n📊 Google Sheets: {len(sheets_data)} записей с Посейдоном")
    print(f"📊 SQLite БД: организация {'найдена' if org else 'НЕ найдена'}, " +
          f"договоров: {len(contracts) if contracts else 0}")

    if len(sheets_data) > 0 and not contracts:
        print("\n⚠️  ПРОБЛЕМА ОБНАРУЖЕНА:")
        print("    - В Google Sheets ЕСТЬ данные о Посейдоне")
        print("    - В БД организация есть, но договоров НЕТ")
        print("\n💡 РЕКОМЕНДАЦИЯ:")
        print("    Запустить полную реиндексацию командой /reindex")
        print("    или через:")
        print("    python -m src.main  # затем /reindex в боте")
    elif len(sheets_data) == 0:
        print("\n⚠️  В Google Sheets НЕТ данных о Посейдоне!")
        print("    Убедитесь, что:")
        print("    1. Данные добавлены в таблицу")
        print("    2. Название организации правильно указано")
        print("    3. Service Account имеет доступ к таблице")
    else:
        print("\n✅ Данные в порядке! Организация и договоры проиндексированы.")


if __name__ == "__main__":
    asyncio.run(main())
