#!/usr/bin/env python3
"""
Скрипт для анализа структуры Google Sheets таблицы.

Получает информацию о всех листах в книге:
- Названия листов
- Структуру колонок (заголовки)
- Количество строк с данными
- Примеры первых строк
"""

import asyncio
import sys
import json
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.google_api.auth import get_sheets_service
from src.config import settings


def get_all_sheets_info(spreadsheet_id: str) -> dict:
    """
    Получить информацию о всех листах в книге.

    Args:
        spreadsheet_id: ID Google Spreadsheet

    Returns:
        Словарь с информацией о книге и листах
    """
    service = get_sheets_service()

    # Получить метаданные книги
    spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()

    result = {
        "spreadsheet_id": spreadsheet_id,
        "title": spreadsheet.get("properties", {}).get("title", "Unknown"),
        "locale": spreadsheet.get("properties", {}).get("locale", "Unknown"),
        "timezone": spreadsheet.get("properties", {}).get("timeZone", "Unknown"),
        "sheets": []
    }

    # Получить информацию о каждом листе
    for sheet in spreadsheet.get("sheets", []):
        sheet_properties = sheet.get("properties", {})
        sheet_info = {
            "sheet_id": sheet_properties.get("sheetId"),
            "title": sheet_properties.get("title"),
            "index": sheet_properties.get("index"),
            "sheet_type": sheet_properties.get("sheetType", "GRID"),
            "grid_properties": sheet_properties.get("gridProperties", {}),
            "row_count": sheet_properties.get("gridProperties", {}).get("rowCount", 0),
            "column_count": sheet_properties.get("gridProperties", {}).get("columnCount", 0),
        }

        result["sheets"].append(sheet_info)

    return result


def get_sheet_data_sync(spreadsheet_id: str, sheet_name: str, range_notation: str = None):
    """
    Получить данные из конкретного листа (синхронная версия).

    Args:
        spreadsheet_id: ID Google Spreadsheet
        sheet_name: Название листа
        range_notation: Диапазон в A1 нотации (опционально)

    Returns:
        Список строк с данными
    """
    service = get_sheets_service()

    if range_notation is None:
        range_notation = f"'{sheet_name}'!A:Z"

    try:
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=range_notation
        ).execute()

        return result.get('values', [])
    except Exception as e:
        print(f"⚠️  Ошибка при чтении листа '{sheet_name}': {e}")
        return []


def analyze_sheet_structure(spreadsheet_id: str, sheet_name: str) -> dict:
    """
    Детальный анализ структуры конкретного листа.

    Args:
        spreadsheet_id: ID Google Spreadsheet
        sheet_name: Название листа

    Returns:
        Словарь с детальной информацией о структуре
    """
    # Получить все данные листа
    data = get_sheet_data_sync(spreadsheet_id, sheet_name)

    if not data:
        return {
            "sheet_name": sheet_name,
            "status": "empty",
            "headers": [],
            "total_rows": 0,
            "sample_rows": []
        }

    # Первая строка - заголовки
    headers = data[0] if data else []

    # Подсчитать непустые строки
    non_empty_rows = 0
    for row in data[1:]:
        # Строка считается непустой если хотя бы одна ячейка заполнена
        if any(cell and str(cell).strip() for cell in row):
            non_empty_rows += 1

    # Получить примеры строк (первые 3 непустых)
    sample_rows = []
    sample_count = 0
    for row_index, row in enumerate(data[1:], start=2):
        if any(cell and str(cell).strip() for cell in row):
            sample_rows.append({
                "row_number": row_index,
                "values": row
            })
            sample_count += 1
            if sample_count >= 3:
                break

    return {
        "sheet_name": sheet_name,
        "status": "ok",
        "headers": headers,
        "header_count": len(headers),
        "total_rows": len(data) - 1,  # Всего строк без заголовка
        "non_empty_rows": non_empty_rows,
        "sample_rows": sample_rows
    }


def print_analysis_report(sheets_info: dict, detailed_analysis: list):
    """
    Вывести красивый отчет о структуре таблицы.

    Args:
        sheets_info: Информация о книге и листах
        detailed_analysis: Детальный анализ каждого листа
    """
    print("\n" + "="*80)
    print("📊 АНАЛИЗ СТРУКТУРЫ GOOGLE SHEETS")
    print("="*80)

    print(f"\n📖 Название книги: {sheets_info['title']}")
    print(f"🆔 ID: {sheets_info['spreadsheet_id']}")
    print(f"🌍 Локаль: {sheets_info['locale']}")
    print(f"🕐 Часовой пояс: {sheets_info['timezone']}")
    print(f"📄 Количество листов: {len(sheets_info['sheets'])}")

    print("\n" + "-"*80)
    print("📋 СПИСОК ЛИСТОВ В КНИГЕ:")
    print("-"*80)

    for sheet in sheets_info['sheets']:
        print(f"\n  {sheet['index'] + 1}. {sheet['title']}")
        print(f"     • ID: {sheet['sheet_id']}")
        print(f"     • Размер: {sheet['row_count']} строк × {sheet['column_count']} колонок")

    print("\n" + "="*80)
    print("🔍 ДЕТАЛЬНЫЙ АНАЛИЗ КАЖДОГО ЛИСТА")
    print("="*80)

    for analysis in detailed_analysis:
        print(f"\n{'='*80}")
        print(f"📄 ЛИСТ: {analysis['sheet_name']}")
        print(f"{'='*80}")

        if analysis['status'] == 'empty':
            print("⚠️  Лист пустой или недоступен\n")
            continue

        print(f"\n📊 Статистика:")
        print(f"  • Колонок: {analysis['header_count']}")
        print(f"  • Всего строк (включая пустые): {analysis['total_rows']}")
        print(f"  • Строк с данными: {analysis['non_empty_rows']}")

        print(f"\n📋 Заголовки колонок:")
        for i, header in enumerate(analysis['headers']):
            print(f"  {i:2d}. {header}")

        if analysis['sample_rows']:
            print(f"\n📝 Примеры строк:")
            for sample in analysis['sample_rows']:
                print(f"\n  Строка {sample['row_number']}:")
                for i, value in enumerate(sample['values']):
                    if i < len(analysis['headers']) and value:
                        header = analysis['headers'][i]
                        print(f"    {header}: {value}")

        print()


def main():
    """Главная функция."""
    print("🚀 Запуск анализа структуры Google Sheets...")
    print(f"📌 Используется SPREADSHEET_ID из конфигурации")

    spreadsheet_id = settings.GOOGLE_SPREADSHEET_ID

    try:
        # Шаг 1: Получить информацию о всех листах
        print("\n1️⃣  Получение списка листов...")
        sheets_info = get_all_sheets_info(spreadsheet_id)
        print(f"✅ Найдено листов: {len(sheets_info['sheets'])}")

        # Шаг 2: Детальный анализ каждого листа
        print("\n2️⃣  Анализ структуры каждого листа...")
        detailed_analysis = []

        for sheet in sheets_info['sheets']:
            sheet_name = sheet['title']
            print(f"  📄 Анализ листа '{sheet_name}'...")

            analysis = analyze_sheet_structure(spreadsheet_id, sheet_name)
            detailed_analysis.append(analysis)

            print(f"     ✅ Колонок: {analysis.get('header_count', 0)}, "
                  f"Строк с данными: {analysis.get('non_empty_rows', 0)}")

        # Шаг 3: Вывести отчет
        print("\n3️⃣  Формирование отчета...")
        print_analysis_report(sheets_info, detailed_analysis)

        # Шаг 4: Сохранить в JSON
        output_file = project_root / "sheets_structure_analysis.json"
        output_data = {
            "spreadsheet_info": sheets_info,
            "detailed_analysis": detailed_analysis
        }

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)

        print(f"\n💾 Результаты сохранены в: {output_file}")
        print("\n✅ Анализ завершен успешно!")

    except Exception as e:
        print(f"\n❌ Ошибка при анализе: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
