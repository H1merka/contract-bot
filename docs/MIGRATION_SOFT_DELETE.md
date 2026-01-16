# Миграция: Мягкое удаление (Soft Delete)

## Что изменилось?

Добавлена функциональность мягкого удаления договоров. Теперь при удалении строк из Google Sheets договоры помечаются как удаленные и немедленно исключаются из результатов поиска, не изменяя структуру таблицы.

## ⚠️ Требуется миграция БД

Добавлены новые поля в таблицу `contracts`:
- `is_deleted` (boolean, default=False) - флаг мягкого удаления
- `deleted_at` (datetime, nullable) - время удаления

## Быстрая миграция (Рекомендуется)

```bash
# 1. Остановить сервис
sudo systemctl stop contract-rag-bot

# 2. Создать резервную копию (опционально)
cp ./data/contracts.db ./data/contracts.db.backup
cp -r ./data/qdrant_storage ./data/qdrant_storage.backup

# 3. Удалить старую БД
rm -f ./data/contracts.db

# 4. Удалить векторную базу (для чистоты)
rm -rf ./data/qdrant_storage

# 5. Запустить сервис (БД создастся автоматически с новой структурой)
sudo systemctl start contract-rag-bot

# 6. В Telegram боте выполнить полную индексацию
/reindex
```

**Время выполнения**: 5-10 минут (в зависимости от размера таблицы)

## Альтернатива: SQL миграция (для сохранения данных)

Если важно сохранить текущую БД:

```bash
# 1. Создать бэкап
cp ./data/contracts.db ./data/contracts.db.backup

# 2. Подключиться к БД
sqlite3 ./data/contracts.db

# 3. Выполнить SQL:
ALTER TABLE contracts ADD COLUMN is_deleted BOOLEAN DEFAULT 0;
ALTER TABLE contracts ADD COLUMN deleted_at DATETIME DEFAULT NULL;
CREATE INDEX idx_contracts_is_deleted ON contracts(is_deleted);

# 4. Выйти
.exit

# 5. Перезапустить сервис
sudo systemctl restart contract-rag-bot

# 6. В боте выполнить сброс (для обновления векторов)
/reset
```

**Примечание**: Существующие векторы в Qdrant не будут иметь поле `is_deleted`. Требуется `/reset` для полной переиндексации.

## Проверка работы

После миграции:

### 1. Удалите тестовую строку из Google Sheets

### 2. Запустите `/reindex` в боте

### 3. Проверьте логи:
```bash
sudo journalctl -u contract-rag-bot -n 50
```

Должно быть:
```
INFO: Found 1 contracts to delete (rows no longer in sheet)
INFO: ✅ Soft-deleted contract from row 50: Договор №123 (ID: 45)
```

### 4. Спросите бота про удаленный договор

Он НЕ должен его найти.

### 5. При следующем `/reindex` увидите:

```
INFO: Found 1 soft-deleted contracts to physically remove
INFO: 🗑️  Physically deleted soft-deleted contract: Договор №123
```

## Что дает мягкое удаление?

✅ **Мгновенная фильтрация** - удаленные договоры сразу исключаются из ответов RAG
✅ **Безопасность** - можно восстановить данные до физического удаления
✅ **Не требует изменений в Google Sheets** - структура таблицы остается прежней
✅ **Автоматическая очистка** - физическое удаление при следующем `/reindex`

## Troubleshooting

### Ошибка: "no such column: is_deleted"

**Причина**: БД не мигрирована

**Решение**: Выполните миграцию (см. выше)

### Удаленные договоры все еще в результатах

**Причина**: Векторы не обновлены

**Решение**:
```bash
# В боте:
/reset
```

### База данных повреждена

**Решение**: Пересоздайте БД (см. "Быстрая миграция" выше)

## Откат изменений

Если нужно вернуться к старой версии без soft delete:

```bash
# 1. Восстановить бэкап БД
cp ./data/contracts.db.backup ./data/contracts.db

# 2. Откатить код на предыдущий коммит
git checkout <previous_commit>

# 3. Перезапустить
sudo systemctl restart contract-rag-bot
```

## Подробная документация

См. документацию для разработчиков:
- Архитектура soft delete
- API reference
- Примеры использования
