# 🚀 ДЕТАЛЬНЫЙ ПЛАН МАСШТАБИРОВАНИЯ СИСТЕМЫ

**Дата**: 2026-01-28
**Версия**: 1.0 FINAL
**Статус**: Требует утверждения

---

## 📋 EXECUTIVE SUMMARY

### Цели масштабирования:
1. ✅ **Multi-Sheet Indexing**: Индексация всех 22 существующих листов
2. ✅ **Dynamic Schema Support**: Поддержка листов с произвольной структурой
3. ✅ **Extensibility**: Добавление новых листов без изменения кода
4. ✅ **Unified RAG**: Единый поиск по всем данным
5. ✅ **Webhook Integration**: Google Apps Script для автоматической индексации

### Масштаб изменений:
- **Затронутых модулей**: 12 файлов
- **Новых модулей**: 5 файлов
- **Строк кода**: ~2,000+ новых, ~500 изменённых
- **Время реализации**: 14-21 день
- **Риск**: 🟡 СРЕДНИЙ (при правильной реализации)

---

## 🏗️ АРХИТЕКТУРНЫЙ ДИЗАЙН

### Новая архитектура (multi-layer):

```
┌─────────────────────────────────────────────────────────┐
│                  TELEGRAM BOT                           │
│              (без изменений)                            │
└────────────────┬────────────────────────────────────────┘
                 │
    ┌────────────▼────────────┐
    │     RAG LAYER           │
    │  (обновлён для         │
    │   multi-source)        │
    └────────────┬────────────┘
                 │
    ┌────────────▼────────────────────────────────┐
    │     INDEXING ORCHESTRATOR (НОВЫЙ)          │
    │  - Multi-sheet coordinator                 │
    │  - Schema-aware processing                 │
    └────────────┬────────────────────────────────┘
                 │
        ┌────────┴────────┐
        │                 │
┌───────▼────────┐  ┌────▼─────────────────┐
│ SCHEMA REGISTRY│  │  SHEET PROCESSORS   │
│    (НОВЫЙ)     │  │     (НОВЫЙ)         │
│                │  │                      │
│ - Схемы листов│  │ - Standard Parser    │
│ - Маппинги    │  │ - NDA Parser         │
│ - Версии      │  │ - Custom Parsers     │
└───────┬────────┘  └────┬─────────────────┘
        │                │
        └────────┬───────┘
                 │
    ┌────────────▼──────────────────┐
    │     DATA LAYER                │
    │  (расширен)                   │
    │                               │
    │  SQLite: + sheet_metadata     │
    │  Qdrant: + source_sheet       │
    └───────────────────────────────┘
```

### Ключевые компоненты:

#### 1. **Schema Registry** (новый модуль)
```python
src/schema_registry/
├── __init__.py
├── registry.py          # Центральный реестр схем
├── schema_detector.py   # Автоматическое определение схем
├── field_mapper.py      # Маппинг полей между схемами
└── schemas/             # Определения схем
    ├── base_contract.py
    ├── ir_contracts.py
    ├── dp_contracts.py
    ├── nda_schema.py
    └── custom_schema.py
```

**Функции**:
- Хранение метаданных о структуре каждого листа
- Автоматическое определение типа листа
- Маппинг полей к единой модели данных
- Версионирование схем

#### 2. **Multi-Sheet Configuration** (изменения в config.py)

**Было**:
```python
GOOGLE_SHEET_NAME: str = "Contract Registry 2025"  # ❌ Один лист
```

**Станет**:
```python
GOOGLE_SHEETS_CONFIG: Dict[str, SheetConfig] = {
    "Contract Registry 2025": SheetConfig(
        sheet_type="standard_contract",
        schema_version="1.0",
        enabled=True,
        priority=1
    ),
    "Internal Registry 2025": SheetConfig(
        sheet_type="standard_contract",
        schema_version="1.0",
        enabled=True,
        priority=1
    ),
    # ... остальные 20 листов
    "NDA": SheetConfig(
        sheet_type="nda",
        schema_version="1.0",
        enabled=True,
        priority=2
    )
}

# Автоматическое обнаружение новых листов
AUTO_DISCOVER_SHEETS: bool = True
AUTO_INDEX_NEW_SHEETS: bool = False  # Требует ручного подтверждения
```

#### 3. **Dynamic Sheet Processor** (новый модуль)

```python
src/sheet_processing/
├── __init__.py
├── base_processor.py      # Базовый класс процессора
├── standard_processor.py  # Для стандартных реестров
├── nda_processor.py       # Для NDA
├── custom_processor.py    # Для произвольных структур
└── processor_factory.py   # Фабрика процессоров
```

**Интерфейс**:
```python
class BaseSheetProcessor(ABC):
    @abstractmethod
    async def parse_row(self, row: List, headers: List, row_num: int) -> Optional[Dict]:
        """Парсинг строки листа"""

    @abstractmethod
    async def validate_structure(self, headers: List) -> bool:
        """Валидация структуры листа"""

    @abstractmethod
    def get_unified_model(self, row_data: Dict) -> UnifiedDataModel:
        """Преобразование к единой модели"""
```

#### 4. **Enhanced Database Models** (изменения в models.py)

**Новые поля**:
```python
class Contract(Base):
    # ... существующие поля ...

    # НОВЫЕ ПОЛЯ для multi-sheet:
    source_sheet_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
        comment="Название листа-источника"
    )

    source_sheet_type: Mapped[str | None] = mapped_column(
        String(100),
        comment="Тип листа (standard_contract, nda, custom)"
    )

    schema_version: Mapped[str | None] = mapped_column(
        String(20),
        comment="Версия схемы при индексации"
    )

    raw_data_json: Mapped[str | None] = mapped_column(
        Text,
        comment="Сырые данные в JSON для произвольных структур"
    )

# НОВАЯ ТАБЛИЦА:
class SheetMetadata(Base):
    """Метаданные о листах в Google Sheets"""
    __tablename__ = "sheet_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sheet_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    sheet_type: Mapped[str] = mapped_column(String(100))  # standard_contract, nda, custom
    schema_version: Mapped[str] = mapped_column(String(20))
    column_count: Mapped[int] = mapped_column(Integer)
    detected_headers: Mapped[str] = mapped_column(Text)  # JSON array
    field_mapping: Mapped[str | None] = mapped_column(Text)  # JSON object
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_indexed_at: Mapped[datetime | None] = mapped_column(DateTime)
    total_rows: Mapped[int | None] = mapped_column(Integer)
    indexed_rows: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=func.now())
```

#### 5. **Enhanced Vector Store** (изменения в Qdrant payloads)

**Новые payload поля**:
```python
# Для каждого вектора в contract_chunks:
{
    "contract_id": 123,
    "organization_id": 45,
    "text": "...",

    # НОВЫЕ ПОЛЯ:
    "source_sheet_name": "Contract Registry 2025",
    "source_sheet_type": "standard_contract",
    "data_category": "contract",  # contract, nda, internal, etc.
    "schema_version": "1.0"
}
```

**Преимущества**:
- Фильтрация по типу листа в RAG
- Приоритизация источников
- Отладка и аналитика

---

## 📝 ДЕТАЛЬНЫЙ ПЛАН РЕАЛИЗАЦИИ

### ФАЗА 0: Подготовка и анализ рисков (2-3 дня)

#### 0.1 Создание backup и rollback-стратегии

**Действия**:
1. Создать полную резервную копию базы данных:
   ```bash
   cp data/contracts.db data/contracts.db.backup_$(date +%Y%m%d)
   cp -r data/qdrant_storage data/qdrant_storage.backup_$(date +%Y%m%d)
   ```

2. Создать скрипт rollback:
   ```python
   # scripts/rollback_to_single_sheet.py
   # Откат к версии с одним листом
   ```

3. Задокументировать процедуру отката

**Риски**:
- 🔴 КРИТИЧНЫЙ: Потеря данных при миграции

**Минимизация**:
- ✅ Автоматический backup перед каждым шагом
- ✅ Тестирование rollback на dev-окружении
- ✅ Сохранение старой версии кода в отдельной ветке

#### 0.2 Создание test-окружения

**Действия**:
1. Создать копию production spreadsheet для тестов
2. Настроить отдельную БД для тестов
3. Создать test-конфигурацию (.env.test)

**Файлы**:
- `.env.test` - тестовая конфигурация
- `tests/test_multi_sheet.py` - тесты для multi-sheet
- `tests/fixtures/sample_sheets.json` - примеры структур

#### 0.3 Анализ и документирование всех 22 листов

**Действия**:
1. Для каждого листа создать schema definition:
   ```python
   {
       "sheet_name": "Contract Registry 2025",
       "sheet_type": "standard_contract",
       "column_count": 19,
       "required_fields": ["organization_name"],
       "field_mapping": {
           0: "organization_name",
           1: "responsible_person",
           # ...
       }
   }
   ```

2. Сгруппировать листы по типам:
   - **Standard Contracts** (8 листов): ДП и ИР 2022-2025
   - **Special Types** (5 листов): NDA, Service Memos, Внутренние, Агентские, Поставщики
   - **Client-Specific** (6 листов): Client A, Client B, Client C, Client D
   - **Reference** (2 листа): Проекты, эл.почты
   - **Archive** (1 лист): Реестр 2019-2021

**Результат**:
- `schema_registry/schemas/schema_definitions.json` (детальные схемы всех листов)

---

### ФАЗА 1: Schema Registry (3-4 дня)

#### 1.1 Создание базовой структуры Schema Registry

**Файлы**:
```
src/schema_registry/
├── __init__.py
├── registry.py
├── schema_detector.py
├── field_mapper.py
└── schemas/
    ├── __init__.py
    ├── base.py
    ├── standard_contract.py
    ├── nda.py
    └── custom.py
```

**Код** (`src/schema_registry/registry.py`):
```python
"""
Schema Registry - центральный реестр схем листов
"""
import json
import logging
from typing import Dict, Optional, List
from pathlib import Path
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class SheetSchema:
    """Схема листа"""
    sheet_name: str
    sheet_type: str  # standard_contract, nda, custom
    column_count: int
    required_fields: List[str]
    field_mapping: Dict[int, str]  # {column_index: field_name}
    optional_fields: List[str] = None
    schema_version: str = "1.0"

class SchemaRegistry:
    """Реестр схем всех листов"""

    def __init__(self, schemas_path: Optional[Path] = None):
        self.schemas: Dict[str, SheetSchema] = {}
        self.schemas_path = schemas_path or (Path(__file__).parent / "schemas")
        self._load_schemas()

    def _load_schemas(self):
        """Загрузка схем из JSON файлов"""
        schema_file = self.schemas_path / "schema_definitions.json"

        if not schema_file.exists():
            logger.warning(f"Schema file not found: {schema_file}")
            return

        with open(schema_file, 'r', encoding='utf-8') as f:
            schemas_data = json.load(f)

        for schema_data in schemas_data:
            schema = SheetSchema(**schema_data)
            self.schemas[schema.sheet_name] = schema

        logger.info(f"Loaded {len(self.schemas)} sheet schemas")

    def get_schema(self, sheet_name: str) -> Optional[SheetSchema]:
        """Получить схему по названию листа"""
        return self.schemas.get(sheet_name)

    def register_schema(self, schema: SheetSchema):
        """Зарегистрировать новую схему"""
        self.schemas[schema.sheet_name] = schema
        logger.info(f"Registered schema for sheet: {schema.sheet_name}")

    def get_all_schemas(self) -> Dict[str, SheetSchema]:
        """Получить все схемы"""
        return self.schemas

# Singleton instance
_registry: Optional[SchemaRegistry] = None

def get_schema_registry() -> SchemaRegistry:
    """Получить глобальный экземпляр реестра"""
    global _registry
    if _registry is None:
        _registry = SchemaRegistry()
    return _registry
```

**Код** (`src/schema_registry/schema_detector.py`):
```python
"""
Schema Detector - автоматическое определение типа листа
"""
import logging
from typing import List, Optional, Dict
from .registry import SheetSchema

logger = logging.getLogger(__name__)

class SchemaDetector:
    """Определение типа листа по заголовкам"""

    # Сигнатуры для разных типов листов
    TYPE_SIGNATURES = {
        "standard_contract": {
            "required": ["Название организации", "Номер", "Дата"],
            "optional": ["Тип документа", "Ответственный", "Ссылка на документ"]
        },
        "nda": {
            "required": ["Контрагент", "дата соглашения"],
            "optional": ["юр.лицо", "Исходный файл"]
        },
        "internal_contract": {
            "required": ["Сторона 1", "Сторона 2", "Номер договора"],
            "optional": ["Комментарии"]
        },
        "service_notes": {
            "required": ["Номер", "Дата", "Ответственный", "Юр. лицо"],
            "optional": ["Проект"]
        }
    }

    def detect_sheet_type(self, headers: List[str]) -> str:
        """
        Определить тип листа по заголовкам

        Returns:
            Тип листа или "custom" если не распознан
        """
        if not headers:
            return "custom"

        # Нормализуем заголовки (lowercase, strip)
        norm_headers = [h.lower().strip() for h in headers]

        # Проверяем каждую сигнатуру
        for sheet_type, signature in self.TYPE_SIGNATURES.items():
            required_count = 0

            for required_field in signature["required"]:
                if any(required_field.lower() in h for h in norm_headers):
                    required_count += 1

            # Если найдены все обязательные поля
            if required_count == len(signature["required"]):
                logger.info(f"Detected sheet type: {sheet_type} (matched {required_count} required fields)")
                return sheet_type

        logger.warning(f"Could not detect sheet type, using 'custom'. Headers: {headers[:5]}...")
        return "custom"

    def create_dynamic_schema(
        self,
        sheet_name: str,
        headers: List[str],
        sheet_type: Optional[str] = None
    ) -> SheetSchema:
        """
        Создать схему динамически на основе заголовков
        """
        if sheet_type is None:
            sheet_type = self.detect_sheet_type(headers)

        # Создаем базовый маппинг (индекс -> название колонки)
        field_mapping = {i: header for i, header in enumerate(headers)}

        # Определяем обязательные поля (первая непустая колонка)
        required_fields = []
        if headers and headers[0].strip():
            required_fields.append(headers[0])

        schema = SheetSchema(
            sheet_name=sheet_name,
            sheet_type=sheet_type,
            column_count=len(headers),
            required_fields=required_fields,
            field_mapping=field_mapping,
            schema_version="dynamic_1.0"
        )

        return schema
```

**Код** (`src/schema_registry/field_mapper.py`):
```python
"""
Field Mapper - маппинг полей между разными схемами
"""
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class FieldMapper:
    """Маппинг полей к единой модели данных"""

    # Карта алиасов полей (разные названия одного поля)
    FIELD_ALIASES = {
        "organization_name": [
            "Название организации",
            "клиент",
            "Контрагент",
            "Организация"
        ],
        "contract_number": [
            "Номер",
            "Номер договора",
            "№"
        ],
        "contract_date": [
            "Дата",
            "Дата договора",
            "дата соглашения"
        ],
        "responsible_person": [
            "Ответственный",
            "сотрудник",
            "Ответственный менеджер"
        ],
        # ... остальные поля
    }

    def normalize_field_name(self, field_name: str) -> Optional[str]:
        """
        Нормализовать название поля к каноническому виду

        Args:
            field_name: Исходное название поля

        Returns:
            Каноническое название или None если не найдено
        """
        field_name_lower = field_name.lower().strip()

        # Проверяем каждый alias
        for canonical_name, aliases in self.FIELD_ALIASES.items():
            for alias in aliases:
                if alias.lower() in field_name_lower or field_name_lower in alias.lower():
                    return canonical_name

        # Если не найдено, возвращаем исходное (для custom полей)
        return field_name

    def map_row_to_unified(
        self,
        row_data: Dict[str, Any],
        sheet_type: str
    ) -> Dict[str, Any]:
        """
        Преобразовать данные строки к единой модели

        Args:
            row_data: Исходные данные строки {field_name: value}
            sheet_type: Тип листа

        Returns:
            Нормализованные данные в едином формате
        """
        unified = {}

        # Базовые обязательные поля
        for key, value in row_data.items():
            canonical_key = self.normalize_field_name(key)
            if canonical_key:
                unified[canonical_key] = value

        # Добавляем метаданные
        unified["_source_sheet_type"] = sheet_type
        unified["_original_fields"] = row_data  # Сохраняем оригинал

        return unified
```

**Риски этой фазы**:
- 🟡 СРЕДНИЙ: Неправильное определение типа листа
- 🟡 СРЕДНИЙ: Потеря данных при маппинге полей

**Минимизация**:
- ✅ Сохранение raw_data_json с оригинальными данными
- ✅ Логирование всех маппингов для отладки
- ✅ Fallback на "custom" тип для неизвестных структур

---

### ФАЗА 2: Multi-Sheet Configuration (2 дня)

#### 2.1 Обновление config.py

**Изменения**:

```python
# src/config.py

from typing import List, Dict, Optional
from pydantic import Field
from dataclasses import dataclass

@dataclass
class SheetConfig:
    """Конфигурация отдельного листа"""
    sheet_type: str  # standard_contract, nda, custom
    schema_version: str = "1.0"
    enabled: bool = True
    priority: int = 1  # Приоритет при RAG (1=highest)
    incremental_indexing: bool = True  # Поддержка инкрементальной индексации

class Settings(BaseSettings):
    # ... существующие поля ...

    # ===== LEGACY (для обратной совместимости) =====
    GOOGLE_SHEET_NAME: str = Field(
        default="Contract Registry 2025",
        description="Legacy: single sheet name (deprecated)"
    )

    # ===== NEW: Multi-Sheet Configuration =====
    GOOGLE_SHEETS_CONFIG: Dict[str, Dict] = Field(
        default={
            # Основные реестры ДП
            "Contract Registry 2025": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Contract Registry 2024": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1
            },
            "Contract Registry 2023": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 2
            },
            "Contract Registry 2022": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 2
            },

            # Основные реестры ИР
            "Internal Registry 2025": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1
            },
            "Internal Registry 2024": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1
            },
            "Internal Registry 2023": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 2
            },
            "Internal Registry 2022": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 2
            },

            # Архив
            "Archive 2019-2021": {
                "sheet_type": "standard_contract",
                "enabled": False,  # Отключен по умолчанию (большой объем)
                "priority": 3
            },

            # Специальные типы
            "NDA": {
                "sheet_type": "nda",
                "enabled": True,
                "priority": 2
            },
            "Service Memos": {
                "sheet_type": "service_notes",
                "enabled": False,  # Отключены (внутренние документы)
                "priority": 3
            },
            "Internal Contracts": {
                "sheet_type": "internal_contract",
                "enabled": False,
                "priority": 3
            },
            "Agency Contracts": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 2
            },
            "Supplier Contracts": {
                "sheet_type": "supplier_contract",
                "enabled": False,
                "priority": 3
            },

            # Клиентские листы (специфичные)
            "Client A 2023": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 2
            },
            "Client A 2024": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 2
            },
            "Client A 2022": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 3
            },
            "Client B": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 3
            },
            "Client C": {
                "sheet_type": "custom",
                "enabled": False,
                "priority": 3
            },
            "Client D": {
                "sheet_type": "custom",
                "enabled": False,
                "priority": 3
            },

            # Справочники (не договоры)
            "Projects & Legal Entities": {
                "sheet_type": "reference",
                "enabled": False,
                "priority": 4
            },
            "Email Contacts": {
                "sheet_type": "reference",
                "enabled": False,
                "priority": 4
            }
        },
        description="Configuration for all Google Sheets"
    )

    # Автоматическое обнаружение новых листов
    AUTO_DISCOVER_SHEETS: bool = Field(
        default=True,
        description="Automatically detect new sheets in spreadsheet"
    )

    AUTO_INDEX_NEW_SHEETS: bool = Field(
        default=False,
        description="Automatically index newly discovered sheets (requires manual confirmation)"
    )

    # Фильтрация листов для индексации
    SHEET_TYPES_TO_INDEX: List[str] = Field(
        default=["standard_contract", "nda", "client_specific"],
        description="Which sheet types to index"
    )

    def get_enabled_sheets(self) -> List[str]:
        """Получить список включённых листов"""
        return [
            name for name, config in self.GOOGLE_SHEETS_CONFIG.items()
            if config.get("enabled", False)
        ]

    def get_sheet_config(self, sheet_name: str) -> Optional[Dict]:
        """Получить конфигурацию листа"""
        return self.GOOGLE_SHEETS_CONFIG.get(sheet_name)
```

**Обновление .env.example**:
```bash
# ===== Multi-Sheet Configuration =====
# По умолчанию индексируются только основные реестры
# Для включения дополнительных листов используйте admin команду:
# /enable_sheet "Название листа"

# Автоматическое обнаружение новых листов
AUTO_DISCOVER_SHEETS=true

# Автоматическая индексация новых листов (ОСТОРОЖНО!)
AUTO_INDEX_NEW_SHEETS=false

# Типы листов для индексации (через запятую)
SHEET_TYPES_TO_INDEX=standard_contract,nda
```

**Риски**:
- 🟢 НИЗКИЙ: Конфигурация слишком сложная для пользователей

**Минимизация**:
- ✅ Разумные defaults (только основные листы enabled)
- ✅ Admin команды для управления (/enable_sheet, /disable_sheet)
- ✅ Подробная документация

---

### ФАЗА 3: Dynamic Sheet Processor (4-5 дней)

#### 3.1 Создание базового процессора

**Файлы**:
```
src/sheet_processing/
├── __init__.py
├── base_processor.py
├── standard_processor.py
├── nda_processor.py
├── custom_processor.py
└── processor_factory.py
```

**Код** (`src/sheet_processing/base_processor.py`):
```python
"""
Base Sheet Processor - базовый класс для обработки листов
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

class BaseSheetProcessor(ABC):
    """Базовый класс для обработки листов"""

    def __init__(self, sheet_name: str, sheet_type: str):
        self.sheet_name = sheet_name
        self.sheet_type = sheet_type

    @abstractmethod
    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """
        Парсинг строки листа

        Args:
            row: Данные строки
            headers: Заголовки колонок
            row_number: Номер строки (1-indexed)

        Returns:
            Словарь с данными или None если строка невалидна
        """
        pass

    @abstractmethod
    async def validate_structure(self, headers: List[str]) -> bool:
        """
        Валидация структуры листа

        Args:
            headers: Заголовки колонок

        Returns:
            True если структура валидна
        """
        pass

    @abstractmethod
    def get_required_fields(self) -> List[str]:
        """Получить список обязательных полей"""
        pass

    def normalize_to_unified_model(self, row_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Преобразование к единой модели данных

        Базовая реализация - добавление метаданных
        """
        unified = row_data.copy()
        unified["_source_sheet_name"] = self.sheet_name
        unified["_source_sheet_type"] = self.sheet_type

        return unified
```

**Код** (`src/sheet_processing/standard_processor.py`):
```python
"""
Standard Contract Processor - обработка стандартных реестров
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from .base_processor import BaseSheetProcessor
from src.schema_registry.field_mapper import FieldMapper

logger = logging.getLogger(__name__)

class StandardContractProcessor(BaseSheetProcessor):
    """Процессор для стандартных реестров (ДП, ИР)"""

    def __init__(self, sheet_name: str):
        super().__init__(sheet_name, "standard_contract")
        self.field_mapper = FieldMapper()

    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """Парсинг строки стандартного реестра"""

        if not row or len(row) < 1:
            return None

        # Helper функции
        def get_cell(index: int, default: Any = None) -> Any:
            return row[index] if index < len(row) else default

        def parse_date(date_str: str) -> Optional[datetime]:
            if not date_str or date_str.strip() == "":
                return None
            try:
                for fmt in ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"]:
                    try:
                        return datetime.strptime(date_str.strip(), fmt)
                    except ValueError:
                        continue
                return None
            except Exception:
                return None

        def parse_float(value: str) -> Optional[float]:
            if not value or value.strip() == "":
                return None
            try:
                clean_value = str(value).replace("р.", "").replace(" ", "").replace(",", ".")
                return float(clean_value)
            except (ValueError, AttributeError):
                return None

        # Маппинг полей через field_mapper
        raw_data = {}
        for i, header in enumerate(headers):
            if i < len(row):
                canonical_field = self.field_mapper.normalize_field_name(header)
                raw_data[canonical_field] = row[i]

        # Создаем contract_data с нормализованными именами
        contract_data = {
            "organization_name": raw_data.get("organization_name", "").strip() if isinstance(raw_data.get("organization_name"), str) else "",
            "responsible_person": raw_data.get("responsible_person", "").strip() or None if isinstance(raw_data.get("responsible_person"), str) else None,
            "document_type": raw_data.get("document_type", "").strip() if isinstance(raw_data.get("document_type"), str) else "",
            "contract_number": raw_data.get("contract_number", "").strip() if isinstance(raw_data.get("contract_number"), str) else "",
            "contract_date": parse_date(raw_data.get("contract_date", "") if isinstance(raw_data.get("contract_date"), str) else ""),
            "parent_contract_number": raw_data.get("parent_contract_number", "").strip() or None if isinstance(raw_data.get("parent_contract_number"), str) else None,
            "service_type": raw_data.get("service_type", "").strip() or None if isinstance(raw_data.get("service_type"), str) else None,
            "status": raw_data.get("status", "").strip() or None if isinstance(raw_data.get("status"), str) else None,
            "carrier": raw_data.get("carrier", "").strip() or None if isinstance(raw_data.get("carrier"), str) else None,
            "amount": parse_float(raw_data.get("amount", "") if isinstance(raw_data.get("amount"), (str, int, float)) else ""),
            "google_doc_url": raw_data.get("google_doc_url", "").strip() or None if isinstance(raw_data.get("google_doc_url"), str) else None,
            "validity_period": raw_data.get("validity_period", "").strip() or None if isinstance(raw_data.get("validity_period"), str) else None,
            "prolongation": raw_data.get("prolongation", "").strip() or None if isinstance(raw_data.get("prolongation"), str) else None,
            "folder_source": raw_data.get("folder_source", "").strip() or None if isinstance(raw_data.get("folder_source"), str) else None,
            "scan_url": raw_data.get("scan_url", "").strip() or None if isinstance(raw_data.get("scan_url"), str) else None,
            "signing_date": parse_date(raw_data.get("signing_date", "") if isinstance(raw_data.get("signing_date"), str) else ""),
            "comments": raw_data.get("comments", "").strip() or None if isinstance(raw_data.get("comments"), str) else None,
            "project": raw_data.get("project", "").strip() or None if isinstance(raw_data.get("project"), str) else None,
            "deadline_extension": raw_data.get("deadline_extension", "").strip() or None if isinstance(raw_data.get("deadline_extension"), str) else None,
        }

        # Валидация
        if not contract_data["organization_name"]:
            logger.warning(f"Row {row_number} in {self.sheet_name}: missing organization_name")
            return None

        # Автогенерация номера если отсутствует
        if not contract_data["contract_number"]:
            contract_data["contract_number"] = f"AUTO_{self.sheet_name}_{row_number}"
            contract_data["_is_auto_generated_number"] = True

        # Добавляем метаданные листа
        contract_data["source_sheet_name"] = self.sheet_name
        contract_data["source_sheet_type"] = self.sheet_type

        return contract_data

    async def validate_structure(self, headers: List[str]) -> bool:
        """Валидация структуры стандартного реестра"""

        # Проверяем наличие критичных полей
        required_headers = ["организаци", "номер"]  # Частичное совпадение

        headers_lower = [h.lower() for h in headers]

        for required in required_headers:
            if not any(required in h for h in headers_lower):
                logger.warning(f"Missing required header '{required}' in {self.sheet_name}")
                return False

        return True

    def get_required_fields(self) -> List[str]:
        return ["organization_name"]
```

**Код** (`src/sheet_processing/processor_factory.py`):
```python
"""
Processor Factory - создание процессоров для разных типов листов
"""
import logging
from typing import Optional

from .base_processor import BaseSheetProcessor
from .standard_processor import StandardContractProcessor
from .nda_processor import NDAProcessor
from .custom_processor import CustomProcessor

logger = logging.getLogger(__name__)

class ProcessorFactory:
    """Фабрика для создания процессоров листов"""

    @staticmethod
    def create_processor(
        sheet_name: str,
        sheet_type: str
    ) -> BaseSheetProcessor:
        """
        Создать процессор для листа

        Args:
            sheet_name: Название листа
            sheet_type: Тип листа (standard_contract, nda, custom, etc.)

        Returns:
            Экземпляр процессора
        """
        if sheet_type == "standard_contract":
            return StandardContractProcessor(sheet_name)

        elif sheet_type == "nda":
            return NDAProcessor(sheet_name)

        elif sheet_type in ["custom", "client_specific", "reference"]:
            return CustomProcessor(sheet_name, sheet_type)

        else:
            logger.warning(f"Unknown sheet type '{sheet_type}', using CustomProcessor")
            return CustomProcessor(sheet_name, sheet_type)

def get_processor_for_sheet(sheet_name: str, sheet_type: str) -> BaseSheetProcessor:
    """Удобная функция для получения процессора"""
    return ProcessorFactory.create_processor(sheet_name, sheet_type)
```

#### 3.2 Обновление sheets.py для multi-sheet

**Изменения в** `src/google_api/sheets.py`:

```python
# Добавить новую функцию:

async def get_all_contracts_multi_sheet(
    sheet_names: Optional[List[str]] = None
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Fetch and parse contracts from multiple sheets.

    Args:
        sheet_names: List of sheet names to process (defaults to enabled sheets from config)

    Returns:
        Dictionary mapping sheet_name -> list of contracts
    """
    from src.schema_registry.registry import get_schema_registry
    from src.schema_registry.schema_detector import SchemaDetector
    from src.sheet_processing.processor_factory import get_processor_for_sheet
    from src.config import settings

    if sheet_names is None:
        sheet_names = settings.get_enabled_sheets()

    if not sheet_names:
        logger.warning("No sheets enabled for indexing")
        return {}

    logger.info(f"Fetching contracts from {len(sheet_names)} sheets")

    registry = get_schema_registry()
    detector = SchemaDetector()

    results = {}

    for sheet_name in sheet_names:
        try:
            logger.info(f"Processing sheet: {sheet_name}")

            # Получить данные листа
            data = await get_sheet_data(sheet_name=sheet_name)

            if not data or len(data) < 2:
                logger.warning(f"Sheet '{sheet_name}' is empty")
                results[sheet_name] = []
                continue

            # Заголовки
            headers = data[0]

            # Получить или создать схему
            schema = registry.get_schema(sheet_name)

            if schema is None:
                # Автоматическое определение схемы
                logger.info(f"Auto-detecting schema for '{sheet_name}'")
                schema = detector.create_dynamic_schema(sheet_name, headers)
                registry.register_schema(schema)

            # Получить конфигурацию листа
            sheet_config = settings.get_sheet_config(sheet_name)
            sheet_type = sheet_config.get("sheet_type", "custom") if sheet_config else "custom"

            # Создать процессор
            processor = get_processor_for_sheet(sheet_name, sheet_type)

            # Валидация структуры
            is_valid = await processor.validate_structure(headers)
            if not is_valid:
                logger.warning(f"Sheet '{sheet_name}' has invalid structure, skipping")
                results[sheet_name] = []
                continue

            # Парсинг строк
            contracts = []
            skipped = 0

            for row_index, row in enumerate(data[1:], start=2):
                contract = await processor.parse_row(row, headers, row_index)

                if contract:
                    contract["spreadsheet_row_id"] = row_index
                    contract["source_sheet_name"] = sheet_name
                    contracts.append(contract)
                else:
                    skipped += 1

            logger.info(
                f"✅ Parsed {len(contracts)} contracts from '{sheet_name}' "
                f"(skipped: {skipped})"
            )

            results[sheet_name] = contracts

        except Exception as e:
            logger.error(f"Failed to process sheet '{sheet_name}': {e}", exc_info=True)
            results[sheet_name] = []

    total_contracts = sum(len(contracts) for contracts in results.values())
    logger.info(
        f"✅ Total: {total_contracts} contracts from {len(results)} sheets"
    )

    return results
```

**Риски**:
- 🟡 СРЕДНИЙ: Ошибки парсинга ломают всю индексацию
- 🟡 СРЕДНИЙ: Производительность при большом количестве листов

**Минимизация**:
- ✅ Try-catch для каждого листа отдельно
- ✅ Продолжение обработки при ошибке в одном листе
- ✅ Параллельная обработка листов (async)
- ✅ Прогресс-бар для пользователя

---

### ФАЗА 4: Database Migration (2-3 дня)

#### 4.1 Создание миграционного скрипта

**Файл**: `scripts/migrate_to_multi_sheet.py`

```python
"""
Migration Script: Single Sheet -> Multi Sheet

Добавляет новые поля в существующие таблицы без потери данных
"""
import asyncio
import logging
import sys
from pathlib import Path
from datetime import datetime

# Добавляем корень проекта в PYTHONPATH
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import text
from src.database.connection import get_session, engine
from src.config import settings

logger = logging.getLogger(__name__)

async def backup_database():
    """Создать backup базы данных"""
    import shutil

    db_path = Path(settings.DATABASE_PATH)
    backup_path = db_path.parent / f"{db_path.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"

    logger.info(f"Creating backup: {backup_path}")
    shutil.copy2(db_path, backup_path)
    logger.info(f"✅ Backup created: {backup_path}")

    return backup_path

async def run_migration():
    """Выполнить миграцию схемы БД"""

    logger.info("Starting database migration...")

    async with engine.begin() as conn:
        # 1. Добавить новые колонки в contracts
        logger.info("Adding new columns to 'contracts' table...")

        try:
            await conn.execute(text("""
                ALTER TABLE contracts
                ADD COLUMN source_sheet_name TEXT NOT NULL DEFAULT 'Contract Registry 2025'
            """))
            logger.info("✅ Added column: source_sheet_name")
        except Exception as e:
            logger.warning(f"Column source_sheet_name might already exist: {e}")

        try:
            await conn.execute(text("""
                ALTER TABLE contracts
                ADD COLUMN source_sheet_type TEXT DEFAULT 'standard_contract'
            """))
            logger.info("✅ Added column: source_sheet_type")
        except Exception as e:
            logger.warning(f"Column source_sheet_type might already exist: {e}")

        try:
            await conn.execute(text("""
                ALTER TABLE contracts
                ADD COLUMN schema_version TEXT DEFAULT '1.0'
            """))
            logger.info("✅ Added column: schema_version")
        except Exception as e:
            logger.warning(f"Column schema_version might already exist: {e}")

        try:
            await conn.execute(text("""
                ALTER TABLE contracts
                ADD COLUMN raw_data_json TEXT
            """))
            logger.info("✅ Added column: raw_data_json")
        except Exception as e:
            logger.warning(f"Column raw_data_json might already exist: {e}")

        # 2. Создать таблицу sheet_metadata
        logger.info("Creating 'sheet_metadata' table...")

        try:
            await conn.execute(text("""
                CREATE TABLE IF NOT EXISTS sheet_metadata (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sheet_name TEXT UNIQUE NOT NULL,
                    sheet_type TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    column_count INTEGER NOT NULL,
                    detected_headers TEXT NOT NULL,
                    field_mapping TEXT,
                    is_enabled BOOLEAN DEFAULT 1,
                    last_indexed_at DATETIME,
                    total_rows INTEGER,
                    indexed_rows INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME
                )
            """))
            logger.info("✅ Created table: sheet_metadata")
        except Exception as e:
            logger.error(f"Failed to create sheet_metadata table: {e}")

        # 3. Создать индексы для новых полей
        logger.info("Creating indexes...")

        try:
            await conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_contracts_source_sheet
                ON contracts(source_sheet_name)
            """))
            logger.info("✅ Created index: idx_contracts_source_sheet")
        except Exception as e:
            logger.warning(f"Index might already exist: {e}")

        try:
            await conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_sheet_metadata_name
                ON sheet_metadata(sheet_name)
            """))
            logger.info("✅ Created index: idx_sheet_metadata_name")
        except Exception as e:
            logger.warning(f"Index might already exist: {e}")

    logger.info("✅ Database migration completed successfully")

async def verify_migration():
    """Проверить успешность миграции"""

    logger.info("Verifying migration...")

    async with engine.connect() as conn:
        # Проверить новые колонки
        result = await conn.execute(text("PRAGMA table_info(contracts)"))
        columns = [row[1] for row in result]

        required_columns = ["source_sheet_name", "source_sheet_type", "schema_version", "raw_data_json"]

        for col in required_columns:
            if col in columns:
                logger.info(f"✅ Column '{col}' exists")
            else:
                logger.error(f"❌ Column '{col}' NOT found!")
                return False

        # Проверить таблицу sheet_metadata
        result = await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='sheet_metadata'"))
        if result.fetchone():
            logger.info("✅ Table 'sheet_metadata' exists")
        else:
            logger.error("❌ Table 'sheet_metadata' NOT found!")
            return False

    logger.info("✅ Migration verification passed")
    return True

async def main():
    """Главная функция миграции"""

    print("="*80)
    print("DATABASE MIGRATION: Single Sheet -> Multi Sheet")
    print("="*80)
    print()
    print("⚠️  WARNING: This will modify your database schema!")
    print("⚠️  A backup will be created automatically.")
    print()

    response = input("Continue? (yes/no): ")

    if response.lower() not in ['yes', 'y']:
        print("Migration cancelled.")
        return

    try:
        # 1. Backup
        backup_path = await backup_database()
        print(f"\n✅ Backup created: {backup_path}\n")

        # 2. Migration
        await run_migration()
        print("\n✅ Migration completed\n")

        # 3. Verification
        success = await verify_migration()

        if success:
            print("\n" + "="*80)
            print("✅ MIGRATION SUCCESSFUL!")
            print("="*80)
            print(f"\nBackup location: {backup_path}")
            print("You can now restart the bot with multi-sheet support.")
        else:
            print("\n" + "="*80)
            print("❌ MIGRATION VERIFICATION FAILED!")
            print("="*80)
            print("Please check the logs and restore from backup if needed:")
            print(f"  cp {backup_path} {settings.DATABASE_PATH}")

    except Exception as e:
        logger.error(f"Migration failed: {e}", exc_info=True)
        print("\n" + "="*80)
        print("❌ MIGRATION FAILED!")
        print("="*80)
        print(f"\nError: {e}")
        print("\nTo rollback, restore from backup:")
        print(f"  cp [backup_file] {settings.DATABASE_PATH}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
```

**Запуск миграции**:
```bash
python scripts/migrate_to_multi_sheet.py
```

**Риски**:
- 🔴 КРИТИЧНЫЙ: Потеря данных при миграции
- 🔴 КРИТИЧНЫЙ: Несовместимость новой схемы с существующими данными

**Минимизация**:
- ✅ Автоматический backup перед миграцией
- ✅ Проверка миграции после выполнения
- ✅ Rollback скрипт
- ✅ DEFAULT значения для новых колонок
- ✅ Тестирование на копии БД

---

### ФАЗА 5: Indexing Pipeline Update (3-4 дня)

#### 5.1 Обновление pipeline.py

**Изменения в** `src/indexing/pipeline.py`:

```python
# Добавить в начало файла:
from src.google_api.sheets import get_all_contracts_multi_sheet
from src.database.repository import SheetMetadataRepository  # Новый репозиторий

# Заменить функцию run_full_indexing():

async def run_full_indexing(trigger: str = "manual") -> dict:
    """
    Run full reindexing of all enabled sheets.

    UPDATED FOR MULTI-SHEET SUPPORT
    """
    if _full_reindex_lock.locked():
        logger.warning("Full reindexing already in progress")
        return {
            "status": "skipped",
            "reason": "already_running"
        }

    async with _full_reindex_lock:
        logger.info(f"Starting multi-sheet full reindexing (trigger: {trigger})")
        start_time = datetime.now()

        # Создать log
        async for session in get_session():
            log = await IndexingLogRepository.create_log(session, trigger=trigger)
            log_id = log.id

        # Получить список включённых листов
        enabled_sheets = settings.get_enabled_sheets()

        if not enabled_sheets:
            logger.warning("No sheets enabled for indexing")
            return {"status": "failed", "error": "No sheets enabled"}

        logger.info(f"Indexing {len(enabled_sheets)} sheets: {enabled_sheets}")

        # Статистика
        total_stats = {
            "total_sheets": len(enabled_sheets),
            "successful_sheets": 0,
            "failed_sheets": 0,
            "total_contracts": 0,
            "processed_contracts": 0,
            "contracts_indexed": 0,
            "texts_extracted": 0,
            "errors": 0,
            "sheet_details": {}
        }

        try:
            # ШАГ 1: Получить контракты из всех листов
            logger.info("Fetching contracts from all enabled sheets...")

            sheets_contracts = await get_all_contracts_multi_sheet(enabled_sheets)

            # ШАГ 2: Обработать каждый лист
            for sheet_name, contracts_data in sheets_contracts.items():
                try:
                    logger.info(f"\n📄 Processing sheet: {sheet_name} ({len(contracts_data)} contracts)")

                    sheet_stats = {
                        "total_contracts": len(contracts_data),
                        "processed": 0,
                        "indexed": 0,
                        "texts_extracted": 0,
                        "errors": 0,
                        "duration_seconds": 0
                    }

                    sheet_start = datetime.now()

                    # Обновить метаданные листа
                    async for session in get_session():
                        await SheetMetadataRepository.update_or_create(
                            session,
                            sheet_name=sheet_name,
                            total_rows=len(contracts_data),
                            last_indexed_at=datetime.now()
                        )

                    # Индексировать контракты из этого листа
                    for contract_data in contracts_data:
                        try:
                            result = await index_single_contract(contract_data)

                            sheet_stats["processed"] += 1
                            total_stats["processed_contracts"] += 1

                            if result.get("text_extracted"):
                                sheet_stats["texts_extracted"] += 1
                                total_stats["texts_extracted"] += 1

                            if result.get("chunks_indexed"):
                                sheet_stats["indexed"] += 1
                                total_stats["contracts_indexed"] += 1

                        except Exception as e:
                            logger.error(f"Failed to index contract from {sheet_name}: {e}")
                            sheet_stats["errors"] += 1
                            total_stats["errors"] += 1

                    sheet_duration = (datetime.now() - sheet_start).total_seconds()
                    sheet_stats["duration_seconds"] = sheet_duration

                    total_stats["sheet_details"][sheet_name] = sheet_stats
                    total_stats["successful_sheets"] += 1

                    logger.info(
                        f"✅ Sheet '{sheet_name}' completed in {sheet_duration:.1f}s: "
                        f"{sheet_stats['indexed']}/{sheet_stats['total_contracts']} indexed"
                    )

                except Exception as e:
                    logger.error(f"Failed to process sheet '{sheet_name}': {e}", exc_info=True)
                    total_stats["failed_sheets"] += 1
                    total_stats["sheet_details"][sheet_name] = {
                        "error": str(e),
                        "status": "failed"
                    }

            # Финализация
            duration = (datetime.now() - start_time).total_seconds()

            async for session in get_session():
                await IndexingLogRepository.update_log(
                    session,
                    log_id,
                    status="completed",
                    total_rows=total_stats["processed_contracts"]
                )

            total_stats["status"] = "completed"
            total_stats["duration_seconds"] = duration

            logger.info(
                f"\n✅ Multi-sheet indexing completed in {duration:.1f}s:\n"
                f"   📊 Sheets: {total_stats['successful_sheets']}/{total_stats['total_sheets']} successful\n"
                f"   📄 Contracts: {total_stats['processed_contracts']} processed\n"
                f"   🔍 Indexed: {total_stats['contracts_indexed']} contracts\n"
                f"   📝 Texts extracted: {total_stats['texts_extracted']}\n"
                f"   ⚠️  Errors: {total_stats['errors']}"
            )

            return total_stats

        except Exception as e:
            logger.error(f"Multi-sheet indexing failed: {e}", exc_info=True)

            async for session in get_session():
                await IndexingLogRepository.update_log(
                    session,
                    log_id,
                    status="failed",
                    errors=str(e)
                )

            return {
                "status": "failed",
                "error": str(e)
            }
```

**Риски**:
- 🟡 СРЕДНИЙ: Ошибка в одном листе блокирует индексацию остальных
- 🟡 СРЕДНИЙ: OOM при большом количестве данных

**Минимизация**:
- ✅ Try-catch для каждого листа отдельно
- ✅ Batch processing (по 100 контрактов)
- ✅ Memory monitoring
- ✅ Graceful degradation

---

### ФАЗА 6: Enhanced Webhooks (2-3 дня)

#### 6.1 Обновление webhook handlers

**Изменения в** `src/webhooks/handlers.py`:

```python
async def handle_spreadsheet_update(resource_id: str, metadata: Dict[str, Any]) -> None:
    """
    Handle Google Sheets update event.

    UPDATED FOR MULTI-SHEET SUPPORT
    """
    logger.info(f"Handling spreadsheet update: {resource_id}")

    # Извлечь sheet_name из metadata
    sheet_name = metadata.get("sheet_name")

    if not sheet_name:
        logger.warning("No sheet_name in metadata, falling back to full reindex")
        result = await run_full_indexing(trigger="webhook_no_sheet")
        return

    # Проверить, включён ли этот лист
    sheet_config = settings.get_sheet_config(sheet_name)

    if not sheet_config or not sheet_config.get("enabled", False):
        logger.info(f"Sheet '{sheet_name}' is not enabled for indexing, skipping")
        return

    # Проверить поддержку инкрементальной индексации
    supports_incremental = sheet_config.get("incremental_indexing", True)

    edited_range = metadata.get("edited_range")
    deleted_rows = metadata.get("deleted_rows")

    # Обработка удалений
    if deleted_rows and len(deleted_rows) > 0:
        from src.indexing.incremental import delete_contracts_by_rows
        delete_result = await delete_contracts_by_rows(deleted_rows, sheet_name)

        if delete_result.get("status") == "completed":
            logger.info(f"✅ Soft-deleted {delete_result.get('marked_deleted_count', 0)} contracts")

    # Инкрементальная индексация
    if supports_incremental and edited_range and settings.ENABLE_INCREMENTAL_INDEXING:
        from src.indexing.incremental import index_contracts_by_rows

        result = await index_contracts_by_rows(
            edited_range=edited_range,
            sheet_name=sheet_name,  # НОВЫЙ ПАРАМЕТР!
            trigger="webhook_incremental"
        )

        if result["status"] == "completed":
            logger.info(f"✅ Incremental indexing completed for '{sheet_name}'")
    else:
        # Fallback: переиндексировать только этот лист
        logger.info(f"Reindexing sheet '{sheet_name}'...")

        # Новая функция для индексации одного листа
        from src.indexing.pipeline import index_single_sheet

        result = await index_single_sheet(sheet_name, trigger="webhook_sheet")

        if result["status"] == "completed":
            logger.info(f"✅ Sheet '{sheet_name}' reindexed: {result['contracts_indexed']} contracts")
```

#### 6.2 Обновление Google Apps Script

**Новый** `google_apps_script_multi_sheet.js`:

```javascript
/**
 * Google Apps Script для multi-sheet webhook support
 *
 * Отправляет webhook при изменении любого листа в книге
 */

const WEBHOOK_URL = 'http://your-server:8080/webhook';
const WEBHOOK_SECRET = 'your_secret_token_here';

/**
 * Триггер onEdit - вызывается при изменении ячеек
 */
function onEdit(e) {
  if (!e) return;

  const sheet = e.range.getSheet();
  const sheetName = sheet.getName();
  const spreadsheetId = SpreadsheetApp.getActiveSpreadsheet().getId();

  // Получить диапазон изменения
  const editedRange = e.range.getA1Notation();

  // Определить тип изменения
  const oldValue = e.oldValue;
  const newValue = e.value;

  // Подготовить payload
  const payload = {
    event_type: 'spreadsheet_update',
    resource_id: spreadsheetId,
    metadata: {
      sheet_name: sheetName,  // КРИТИЧНО: название листа!
      edited_range: sheetName + '!' + editedRange,
      timestamp: new Date().toISOString(),
      user: Session.getActiveUser().getEmail(),
      change_type: oldValue ? 'update' : 'insert'
    }
  };

  // Отправить webhook
  sendWebhook(payload);
}

/**
 * Триггер onOpen - обнаружение удалённых строк
 * (более сложная логика, требует хранения состояния)
 */
function detectDeletedRows() {
  const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheets = spreadsheet.getSheets();

  sheets.forEach(sheet => {
    const sheetName = sheet.getName();
    const currentRows = sheet.getLastRow();

    // Получить предыдущее количество строк из PropertiesService
    const propsKey = 'lastRowCount_' + sheetName;
    const lastRowCount = PropertiesService.getScriptProperties().getProperty(propsKey);

    if (lastRowCount !== null) {
      const previousCount = parseInt(lastRowCount);

      if (currentRows < previousCount) {
        // Строки удалены!
        const deletedCount = previousCount - currentRows;

        Logger.log(`Detected ${deletedCount} deleted rows in ${sheetName}`);

        // Отправить webhook
        const payload = {
          event_type: 'spreadsheet_update',
          resource_id: spreadsheet.getId(),
          metadata: {
            sheet_name: sheetName,
            deleted_rows: Array.from({length: deletedCount}, (_, i) => currentRows + i + 1),
            timestamp: new Date().toISOString()
          }
        };

        sendWebhook(payload);
      }
    }

    // Обновить сохранённое количество строк
    PropertiesService.getScriptProperties().setProperty(propsKey, currentRows.toString());
  });
}

/**
 * Отправка webhook
 */
function sendWebhook(payload) {
  const options = {
    method: 'post',
    contentType: 'application/json',
    headers: {
      'Authorization': 'Bearer ' + WEBHOOK_SECRET
    },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true
  };

  try {
    const response = UrlFetchApp.fetch(WEBHOOK_URL, options);
    const statusCode = response.getResponseCode();

    if (statusCode === 200) {
      Logger.log('Webhook sent successfully');
    } else {
      Logger.log('Webhook failed: ' + statusCode + ' - ' + response.getContentText());
    }
  } catch (error) {
    Logger.log('Webhook error: ' + error.toString());
  }
}

/**
 * Создать триггеры (запустить один раз при установке)
 */
function setupTriggers() {
  // Удалить старые триггеры
  const triggers = ScriptApp.getProjectTriggers();
  triggers.forEach(trigger => ScriptApp.deleteTrigger(trigger));

  // Создать новый onEdit trigger
  ScriptApp.newTrigger('onEdit')
    .forSpreadsheet(SpreadsheetApp.getActiveSpreadsheet())
    .onEdit()
    .create();

  // Создать периодический триггер для обнаружения удалений
  ScriptApp.newTrigger('detectDeletedRows')
    .timeBased()
    .everyMinutes(5)
    .create();

  Logger.log('Triggers created successfully');
}
```

**Инструкция по установке** (добавить в docs/):

1. Открыть Google Sheets → Extensions → Apps Script
2. Вставить код выше
3. Изменить WEBHOOK_URL и WEBHOOK_SECRET
4. Запустить функцию `setupTriggers()` один раз
5. Дать разрешения скрипту

**Риски**:
- 🟡 СРЕДНИЙ: Google Apps Script не отправляет sheet_name
- 🟡 СРЕДНИЙ: Превышение квот Apps Script

**Минимизация**:
- ✅ Fallback на full reindex если нет sheet_name
- ✅ Debouncing (не более 1 webhook в минуту для листа)
- ✅ Мониторинг квот Apps Script

---

### ФАЗА 7: RAG Enhancement (2 дня)

#### 7.1 Обновление RAG chain для multi-source

**Изменения в** `src/rag/chain.py`:

```python
def format_chunks(chunks: List[Dict]) -> str:
    """
    Format retrieved chunks for LLM context.

    UPDATED: добавлена информация об источнике (лист)
    """
    if not chunks:
        return "Релевантная информация не найдена."

    formatted = []

    for i, chunk in enumerate(chunks, 1):
        # Источник с указанием листа
        source_sheet = chunk.get('source_sheet_name', 'Неизвестный лист')
        doc_type = chunk.get('document_type', 'Документ')
        contract_num = chunk.get('contract_number', 'б/н')

        source = f"[{doc_type} №{contract_num}] (Лист: {source_sheet})"

        # Добавить section hint
        if chunk.get('section_hint'):
            source += f" ({chunk['section_hint']})"

        # Метаданные
        metadata_lines = []

        if chunk.get('contract_date'):
            metadata_lines.append(f"Дата: {chunk['contract_date']}")

        if chunk.get('amount') is not None:
            amount_str = f"{chunk['amount']:,.2f}".replace(',', ' ')
            metadata_lines.append(f"Сумма: {amount_str} руб.")

        # ... остальные поля как раньше ...

        # Собрать chunk
        chunk_parts = [source]

        if metadata_lines:
            metadata_block = "Метаданные: " + " | ".join(metadata_lines)
            chunk_parts.append(metadata_block)

        chunk_parts.append(chunk['text'])

        formatted.append("\n".join(chunk_parts))

    return "\n\n---\n\n".join(formatted)


async def get_rag_answer(
    question: str,
    organization_id: int,
    organization_name: str,
    top_k: int = 10,  # Увеличено с 7 до 10 для multi-source
    sheet_filter: Optional[List[str]] = None  # НОВЫЙ ПАРАМЕТР
) -> str:
    """
    Get RAG answer for a question.

    UPDATED: поддержка фильтрации по листам
    """
    logger.info(f"RAG query for org {organization_id}: {question[:100]}")

    try:
        embeddings = get_embeddings()
        question_embedding = await embeddings.aembed_query(question)

        # Поиск с фильтром по листам (если указан)
        chunks = await search_contract_chunks(
            query_vector=question_embedding,
            organization_id=organization_id,
            top_k=top_k,
            sheet_filter=sheet_filter  # НОВЫЙ ПАРАМЕТР
        )

        if not chunks:
            return (
                f"По организации «{organization_name}» не найдено релевантной информации. "
                "Возможно, документы ещё не проиндексированы."
            )

        # ... остальной код без изменений ...
```

#### 7.2 Обновление vector search

**Изменения в** `src/vector_store/search.py`:

```python
async def search_contract_chunks(
    query_vector: List[float],
    organization_id: int,
    top_k: int = 10,
    sheet_filter: Optional[List[str]] = None,  # НОВЫЙ ПАРАМЕТР
    score_threshold: float = 0.3
) -> List[Dict]:
    """
    Search contract chunks with optional sheet filtering.

    UPDATED: добавлена фильтрация по листам
    """
    client = get_qdrant_client()

    # Базовый фильтр по организации
    must_conditions = [
        models.FieldCondition(
            key="organization_id",
            match=models.MatchValue(value=organization_id)
        ),
        models.FieldCondition(
            key="is_deleted",
            match=models.MatchValue(value=False)
        )
    ]

    # Добавить фильтр по листам (если указан)
    if sheet_filter:
        must_conditions.append(
            models.FieldCondition(
                key="source_sheet_name",
                match=models.MatchAny(any=sheet_filter)
            )
        )

    # Выполнить поиск
    results = client.search(
        collection_name=CONTRACT_CHUNKS_COLLECTION,
        query_vector=query_vector,
        query_filter=models.Filter(must=must_conditions),
        limit=top_k,
        score_threshold=score_threshold
    )

    # ... rest of the function ...
```

**Риски**:
- 🟢 НИЗКИЙ: Деградация качества RAG из-за смешивания источников

**Минимизация**:
- ✅ Приоритизация источников (priority field)
- ✅ Указание листа-источника в ответе
- ✅ Возможность фильтрации по листам через sheet_filter

---

### ФАЗА 8: Admin Commands (1-2 дня)

#### 8.1 Новые admin команды

**Добавить в** `src/bot/handlers/admin.py`:

```python
async def cmd_list_sheets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    List all sheets with their status

    Command: /list_sheets
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды")
        return

    # Получить конфигурацию всех листов
    sheets_config = settings.GOOGLE_SHEETS_CONFIG

    if not sheets_config:
        await update.message.reply_text("Нет настроенных листов")
        return

    # Сформировать список
    text = "📋 **СПИСОК ЛИСТОВ**\n\n"

    enabled_count = 0
    disabled_count = 0

    for sheet_name, config in sheets_config.items():
        is_enabled = config.get("enabled", False)
        sheet_type = config.get("sheet_type", "unknown")
        priority = config.get("priority", 0)

        status_emoji = "✅" if is_enabled else "❌"

        text += f"{status_emoji} **{sheet_name}**\n"
        text += f"   Тип: {sheet_type}\n"
        text += f"   Приоритет: {priority}\n\n"

        if is_enabled:
            enabled_count += 1
        else:
            disabled_count += 1

    text += f"\n**Итого**: {enabled_count} включено, {disabled_count} выключено"

    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_enable_sheet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Enable indexing for a sheet

    Command: /enable_sheet <sheet_name>
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды")
        return

    # Получить название листа из аргументов
    if not context.args or len(context.args) == 0:
        await update.message.reply_text(
            "Использование: /enable_sheet <название листа>\n"
            "Пример: /enable_sheet \"Internal Registry 2024\""
        )
        return

    sheet_name = " ".join(context.args)

    # Проверить существование листа
    if sheet_name not in settings.GOOGLE_SHEETS_CONFIG:
        await update.message.reply_text(
            f"Лист '{sheet_name}' не найден в конфигурации.\n"
            "Используйте /list_sheets для просмотра доступных листов."
        )
        return

    # Включить лист
    settings.GOOGLE_SHEETS_CONFIG[sheet_name]["enabled"] = True

    await update.message.reply_text(
        f"✅ Лист '{sheet_name}' включён для индексации.\n\n"
        f"Для применения изменений запустите:\n"
        f"/reindex"
    )


async def cmd_disable_sheet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Disable indexing for a sheet

    Command: /disable_sheet <sheet_name>
    """
    # ... аналогично enable_sheet ...


async def cmd_sheet_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Show statistics for all sheets

    Command: /sheet_stats
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды")
        return

    from src.database.repository import SheetMetadataRepository

    async for session in get_session():
        sheet_metadata_list = await SheetMetadataRepository.get_all(session)

    if not sheet_metadata_list:
        await update.message.reply_text("Нет данных о листах")
        return

    text = "📊 **СТАТИСТИКА ЛИСТОВ**\n\n"

    for sheet_meta in sheet_metadata_list:
        text += f"**{sheet_meta.sheet_name}**\n"
        text += f"   Тип: {sheet_meta.sheet_type}\n"
        text += f"   Строк: {sheet_meta.indexed_rows}/{sheet_meta.total_rows}\n"

        if sheet_meta.last_indexed_at:
            text += f"   Последняя индексация: {sheet_meta.last_indexed_at.strftime('%Y-%m-%d %H:%M')}\n"

        text += "\n"

    await update.message.reply_text(text, parse_mode="Markdown")
```

**Регистрация команд в** `src/main.py`:

```python
# Добавить в main():
application.add_handler(CommandHandler("list_sheets", admin.cmd_list_sheets))
application.add_handler(CommandHandler("enable_sheet", admin.cmd_enable_sheet))
application.add_handler(CommandHandler("disable_sheet", admin.cmd_disable_sheet))
application.add_handler(CommandHandler("sheet_stats", admin.cmd_sheet_stats))
```

---

### ФАЗА 9: Testing & Validation (3-5 дней)

#### 9.1 Создание comprehensive test suite

**Файлы**:
```
tests/multi_sheet/
├── __init__.py
├── test_schema_registry.py
├── test_processors.py
├── test_multi_sheet_indexing.py
├── test_incremental_multi_sheet.py
├── test_rag_multi_source.py
└── fixtures/
    └── sample_sheets.json
```

**Пример** `tests/multi_sheet/test_multi_sheet_indexing.py`:

```python
"""
Test multi-sheet indexing pipeline
"""
import pytest
import asyncio
from src.indexing.pipeline import run_full_indexing
from src.google_api.sheets import get_all_contracts_multi_sheet
from src.config import settings

@pytest.mark.asyncio
async def test_multi_sheet_indexing_basic():
    """Test basic multi-sheet indexing"""

    # Enable только 2 листа для теста
    test_sheets = ["Contract Registry 2025", "Contract Registry 2024"]

    # Получить контракты
    sheets_contracts = await get_all_contracts_multi_sheet(test_sheets)

    assert len(sheets_contracts) == 2
    assert "Contract Registry 2025" in sheets_contracts
    assert "Contract Registry 2024" in sheets_contracts

    # Проверить что контракты имеют source_sheet_name
    for sheet_name, contracts in sheets_contracts.items():
        for contract in contracts:
            assert contract.get("source_sheet_name") == sheet_name


@pytest.mark.asyncio
async def test_full_reindexing_with_multiple_sheets():
    """Test full reindexing with multiple sheets enabled"""

    result = await run_full_indexing(trigger="test")

    assert result["status"] == "completed"
    assert result["successful_sheets"] > 0
    assert result["total_contracts"] > 0


@pytest.mark.asyncio
async def test_sheet_isolation():
    """Test that error in one sheet doesn't break others"""

    # TODO: Mock one sheet to fail
    # Verify other sheets still index successfully
    pass


@pytest.mark.asyncio
async def test_dynamic_schema_detection():
    """Test automatic schema detection for unknown sheets"""

    from src.schema_registry.schema_detector import SchemaDetector

    detector = SchemaDetector()

    # Test standard contract detection
    standard_headers = [
        "Название организации", "Ответственный", "Тип документа",
        "Номер", "Дата", "Ссылка на документ"
    ]

    sheet_type = detector.detect_sheet_type(standard_headers)

    assert sheet_type == "standard_contract"

    # Test NDA detection
    nda_headers = [
        "Контрагент", "юр.лицо", "дата соглашения",
        "место подписания", "Исходный файл"
    ]

    sheet_type = detector.detect_sheet_type(nda_headers)

    assert sheet_type == "nda"
```

#### 9.2 Test Plan (этапы тестирования)

**ЭТАП 1: Unit Tests** (1 день)
- Schema Registry
- Field Mapper
- Sheet Processors
- Database migrations

**ЭТАП 2: Integration Tests** (1-2 дня)
- Multi-sheet indexing
- Incremental indexing per sheet
- Webhook handling per sheet
- RAG с multi-source

**ЭТАП 3: Manual Testing** (1 день)
- Индексация 2 листов (ДП 2025 + ДП 2024)
- Проверка RAG-ответов из разных листов
- Тестирование admin команд
- Проверка webhook для разных листов

**ЭТАП 4: Performance Testing** (1 день)
- Индексация 8 листов (все ДП и ИР)
- Memory usage
- Indexing time
- RAG latency

**Риски**:
- 🟡 СРЕДНИЙ: Недостаточное покрытие тестами
- 🟡 СРЕДНИЙ: Пропуск edge cases

**Минимизация**:
- ✅ Минимум 70% code coverage
- ✅ Тестирование на production данных (копия)
- ✅ Automated test suite в CI/CD

---

### ФАЗА 10: Deployment & Rollout (2-3 дня)

#### 10.1 Staged Rollout Plan

**ДЕНЬ 1: Базовая инфраструктура**
1. Запустить миграцию БД на production
2. Развернуть новый код (но пока только с 1 листом enabled)
3. Проверить работоспособность legacy функциональности
4. Мониторинг ошибок

**ДЕНЬ 2: Постепенное включение листов**
1. Включить 2 листа: ДП 2025 + ДП 2024
2. Запустить /reindex
3. Проверить RAG-ответы из обоих листов
4. Мониторинг производительности

**ДЕНЬ 3: Расширение**
1. Включить все ДП (4 листа)
2. Запустить /reindex
3. Проверить работу
4. Включить ИР (8 листов total)

**ДЕНЬ 4-5: Полный rollout**
1. Включить специальные листы (NDA, Агентские)
2. Настроить webhooks для всех листов
3. Документация для пользователей

#### 10.2 Rollback Plan

**Если что-то пошло не так**:

1. **Быстрый откат (< 5 минут)**:
   ```bash
   # Откатить код к предыдущей версии
   git checkout <previous_commit>

   # Перезапустить бота
   sudo systemctl restart contract-rag-bot
   ```

2. **Откат БД (< 10 минут)**:
   ```bash
   # Остановить бота
   sudo systemctl stop contract-rag-bot

   # Восстановить backup
   cp data/contracts.db.backup_YYYYMMDD data/contracts.db
   cp -r data/qdrant_storage.backup_YYYYMMDD data/qdrant_storage

   # Запустить бота
   sudo systemctl start contract-rag-bot
   ```

3. **Частичный откат (только конфигурация)**:
   ```python
   # В .env отключить все листы кроме основного:
   # Через admin команду:
   /disable_sheet "Все кроме ДП 2025"
   ```

---

## ⚠️ RISKS & MITIGATION

### КРИТИЧНЫЕ РИСКИ (🔴)

#### РИСК 1: Потеря данных при миграции БД

**Вероятность**: СРЕДНЯЯ
**Влияние**: КРИТИЧНОЕ

**Минимизация**:
- ✅ Автоматический backup перед миграцией
- ✅ Тестирование миграции на копии БД
- ✅ Rollback скрипт готов заранее
- ✅ Проверка целостности после миграции

**Действия в плане**:
- Фаза 0: Создание backup стратегии
- Фаза 4.1: Скрипт миграции с встроенным backup
- Фаза 10.2: Rollback plan

---

#### РИСК 2: Превышение rate limits Gemini API

**Вероятность**: ВЫСОКАЯ (при индексации всех листов)
**Влияние**: КРИТИЧНОЕ (блокировка индексации)

**Причина**: Индексация 3,318 договоров вместо 228 = 14.5x нагрузка

**Rate Limits**:
- gemini-embedding-001: 3,000 req/min, 1,000,000 tokens/min
- При ~10 chunks/contract: 33,180 embedding requests

**Минимизация**:
- ✅ Batch processing с паузами:
  ```python
  # После каждых 100 embeddings - пауза 2 сек
  if processed_count % 100 == 0:
      await asyncio.sleep(2)
  ```
- ✅ Exponential backoff уже реализован в `rate_limiter.py`
- ✅ Мониторинг rate limit headers от API
- ✅ Staged rollout (не все листы сразу)

**Действия в плане**:
- Фаза 5.1: Добавить batch processing с паузами
- Фаза 10.1: Постепенное включение листов

**Расчёт времени индексации**:
```
3,318 contracts × 10 chunks = 33,180 embeddings
Rate: 3,000 req/min = 50 req/sec

Без throttling: 33,180 / 50 = 663 секунд (~11 минут) ✅ OK

С учетом паузы каждые 100 req (2 сек):
332 паузы × 2 сек = 664 сек
Итого: ~22 минуты ✅ ПРИЕМЛЕМО
```

---

#### РИСК 3: Out of Memory (OOM) при индексации

**Вероятность**: СРЕДНЯЯ
**Влияние**: КРИТИЧНОЕ

**Причина**: Одновременная загрузка данных из 22 листов

**Минимизация**:
- ✅ Sequential processing (по одному листу):
  ```python
  for sheet_name in enabled_sheets:  # НЕ параллельно!
      contracts = await process_sheet(sheet_name)
      await index_contracts(contracts)
      del contracts  # Освободить память
      gc.collect()
  ```
- ✅ Memory monitoring:
  ```python
  import psutil

  if psutil.virtual_memory().percent > 80:
      logger.warning("High memory usage, pausing...")
      await asyncio.sleep(5)
  ```
- ✅ Chunking: не более 100 контрактов в памяти одновременно

**Действия в плане**:
- Фаза 5.1: Реализовать sequential processing
- Фаза 5.1: Добавить memory monitoring
- Фаза 9.4: Performance testing для выявления утечек

---

### ВЫСОКИЕ РИСКИ (🟠)

#### РИСК 4: Деградация качества RAG

**Вероятность**: СРЕДНЯЯ
**Влияние**: ВЫСОКОЕ

**Причина**: Смешивание разных типов данных (NDA, внутренние договоры, справочники)

**Минимизация**:
- ✅ Приоритизация источников:
  ```python
  # В vector search добавить score boost для priority=1 листов
  if chunk.source_sheet_priority == 1:
      chunk.score *= 1.2
  ```
- ✅ Фильтрация по типу листа:
  ```python
  # По умолчанию искать только в standard_contract
  sheet_filter = ["standard_contract"]
  ```
- ✅ Указание источника в ответе:
  ```
  "Согласно договору №123 (Лист: Contract Registry 2024)..."
  ```

**Действия в плане**:
- Фаза 7.1: Реализовать sheet_filter в RAG
- Фаза 7.2: Добавить приоритизацию источников
- Фаза 9.3: A/B testing качества ответов

---

#### РИСК 5: Ошибка в одном листе блокирует индексацию всех

**Вероятность**: ВЫСОКАЯ
**Влияние**: ВЫСОКОЕ

**Причина**: Exception в процессоре одного листа

**Минимизация**:
- ✅ Try-catch для каждого листа:
  ```python
  for sheet_name in sheets:
      try:
          await process_sheet(sheet_name)
      except Exception as e:
          logger.error(f"Sheet {sheet_name} failed: {e}")
          continue  # Продолжить обработку других
  ```
- ✅ Partial success results:
  ```python
  return {
      "status": "partial_success",
      "successful_sheets": 7,
      "failed_sheets": 1,
      "details": {...}
  }
  ```

**Действия в плане**:
- Фаза 5.1: Обернуть обработку каждого листа в try-catch
- Фаза 9.2: Integration test для partial failures

---

### СРЕДНИЕ РИСКИ (🟡)

#### РИСК 6: Webhook не передаёт sheet_name

**Вероятность**: СРЕДНЯЯ
**Влияние**: СРЕДНЕЕ

**Причина**: Google Apps Script неправильно настроен

**Минимизация**:
- ✅ Fallback на full reindex:
  ```python
  if not sheet_name:
      logger.warning("No sheet_name, falling back to full reindex")
      await run_full_indexing()
  ```
- ✅ Детальное логирование webhook payload
- ✅ Тестирование Apps Script перед production

**Действия в плане**:
- Фаза 6.1: Реализовать fallback
- Фаза 6.2: Детальная инструкция по настройке Apps Script

---

#### РИСК 7: Сложность конфигурации для пользователей

**Вероятность**: ВЫСОКАЯ
**Влияние**: НИЗКОЕ

**Причина**: 22 листа с разными настройками

**Минимизация**:
- ✅ Разумные defaults (только основные листы enabled)
- ✅ Admin команды для управления (/enable_sheet, /list_sheets)
- ✅ Подробная документация
- ✅ Примеры конфигураций

**Действия в плане**:
- Фаза 2.1: Реализовать smart defaults
- Фаза 8.1: Создать user-friendly admin команды
- Фаза 10.1: Документация для пользователей

---

## 📊 TIMELINE & ESTIMATION

### Общая оценка: **14-21 рабочий день**

| Фаза | Описание | Дни | Риски | Приоритет |
|------|----------|-----|-------|-----------|
| 0 | Подготовка и backup | 2-3 | 🔴 КРИТИЧНЫЕ | ОБЯЗАТЕЛЬНО |
| 1 | Schema Registry | 3-4 | 🟡 СРЕДНИЕ | ВЫСОКИЙ |
| 2 | Multi-Sheet Config | 2 | 🟢 НИЗКИЕ | ВЫСОКИЙ |
| 3 | Dynamic Processors | 4-5 | 🟠 ВЫСОКИЕ | ВЫСОКИЙ |
| 4 | DB Migration | 2-3 | 🔴 КРИТИЧНЫЕ | ОБЯЗАТЕЛЬНО |
| 5 | Indexing Pipeline | 3-4 | 🟠 ВЫСОКИЕ | ВЫСОКИЙ |
| 6 | Enhanced Webhooks | 2-3 | 🟡 СРЕДНИЕ | СРЕДНИЙ |
| 7 | RAG Enhancement | 2 | 🟢 НИЗКИЕ | СРЕДНИЙ |
| 8 | Admin Commands | 1-2 | 🟢 НИЗКИЕ | НИЗКИЙ |
| 9 | Testing | 3-5 | 🟠 ВЫСОКИЕ | ОБЯЗАТЕЛЬНО |
| 10 | Deployment | 2-3 | 🔴 КРИТИЧНЫЕ | ОБЯЗАТЕЛЬНО |

**МИНИМАЛЬНЫЙ MVP** (10 дней):
- Фазы 0, 1, 2, 3, 4, 5, 9, 10
- Результат: Индексация всех 8 основных реестров (ДП + ИР)

**ПОЛНАЯ ВЕРСИЯ** (21 день):
- Все фазы
- Результат: Полная поддержка всех 22 листов + новых

---

## ✅ SUCCESS CRITERIA

### Must Have (обязательно):
1. ✅ Индексация минимум 8 листов (ДП + ИР 2022-2025)
2. ✅ RAG работает с данными из всех включённых листов
3. ✅ Webhooks работают для каждого листа отдельно
4. ✅ Миграция БД прошла без потери данных
5. ✅ Rollback работает и протестирован

### Should Have (желательно):
1. ✅ Индексация всех 22 листов
2. ✅ Автоматическое определение типа новых листов
3. ✅ Admin команды для управления листами
4. ✅ Приоритизация источников в RAG

### Nice to Have (опционально):
1. ✅ Параллельная индексация листов
2. ✅ Real-time мониторинг индексации
3. ✅ A/B testing качества RAG

---

## 📚 DOCUMENTATION DELIVERABLES

### Для разработчиков:
1. `docs/ARCHITECTURE_MULTI_SHEET.md` - Архитектура multi-sheet системы
2. `docs/SCHEMA_REGISTRY_GUIDE.md` - Гайд по Schema Registry
3. `docs/ADDING_NEW_SHEETS.md` - Как добавить новый лист
4. `docs/MIGRATION_GUIDE.md` - Миграция с single на multi-sheet

### Для пользователей:
1. `docs/USER_GUIDE_MULTI_SHEET.md` - Руководство пользователя
2. `docs/ADMIN_COMMANDS.md` - Справка по admin командам
3. `docs/WEBHOOK_SETUP_MULTI_SHEET.md` - Настройка webhooks

### Для DevOps:
1. `docs/DEPLOYMENT_MULTI_SHEET.md` - Инструкции по деплою
2. `docs/MONITORING.md` - Мониторинг multi-sheet системы
3. `docs/TROUBLESHOOTING_MULTI_SHEET.md` - Решение проблем

---

## 🎯 NEXT STEPS

1. **Получить утверждение плана** от stakeholders
2. **Создать backup** текущей production системы
3. **Создать dev/test окружение** для безопасной разработки
4. **Начать Фазу 0**: Подготовка и анализ рисков
5. **Setup CI/CD pipeline** для автоматического тестирования

---

**ВАЖНО**: Этот план является живым документом и будет обновляться по мере выполнения фаз. Все изменения должны проходить code review и тестирование.

**Подготовил**: Claude Code (Sonnet 4.5)
**Дата**: 2026-01-28
**Версия плана**: 1.0 FINAL
