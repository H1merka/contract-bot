#!/usr/bin/env python3
"""
Скрипт для запуска полной реиндексации из командной строки.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.indexing.pipeline import run_full_indexing
from src.utils.logging import setup_logging


async def main():
    """Main function."""
    # Setup logging
    setup_logging(log_level="INFO")

    print("=" * 80)
    print("ЗАПУСК ПОЛНОЙ РЕИНДЕКСАЦИИ")
    print("=" * 80)
    print("\nЭто может занять несколько минут...")
    print("Будут обработаны все строки из Google Sheets\n")

    try:
        result = await run_full_indexing(trigger="manual_script")

        print("\n" + "=" * 80)
        print("РЕЗУЛЬТАТЫ ИНДЕКСАЦИИ")
        print("=" * 80)

        if result.get("status") == "completed":
            print(f"\n✅ Индексация успешно завершена!")
            print(f"\n📊 Статистика:")
            print(f"   Всего строк: {result.get('total_contracts', 0)}")
            print(f"   Обработано: {result.get('processed_contracts', 0)}")
            print(f"   Организаций создано: {result.get('organizations_created', 0)}")
            print(f"   Организаций проиндексировано: {result.get('organizations_indexed', 0)}")
            print(f"   Договоров проиндексировано: {result.get('contracts_indexed', 0)}")
            print(f"   Всего чанков: {result.get('total_chunks', 0)}")
            print(f"   Текстов извлечено: {result.get('texts_extracted', 0)}")
            print(f"   Ошибок: {result.get('errors', 0)}")
            print(f"   Время: {result.get('duration_seconds', 0):.1f}с")

            if result.get('errors', 0) > 0:
                print(f"\n⚠️  Обнаружены ошибки! Проверьте логи.")

        else:
            print(f"\n❌ Индексация завершилась с ошибкой!")
            print(f"   Ошибка: {result.get('error', 'Unknown error')}")
            sys.exit(1)

    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
