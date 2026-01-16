# Исправление обнаружения удалений в Webhook (V2)

**Дата:** 2026-01-16 07:35 MSK
**Файл:** `/opt/contract-rag-bot/google_apps_script_smart_v2.js`

---

## 🔴 Обнаруженные проблемы в V1

### Проблема #1: Snapshot основан на физических номерах строк

**Как работала V1:**
```javascript
snapshot.push({
    row: row,      // ❌ Физический номер строки
    hash: rowHash
});
```

**Что происходит при удалении строки:**

```
До удаления (старый snapshot):
  {row: 230, hash: "AAA"}
  {row: 231, hash: "BBB"}
  {row: 232, hash: "CCC"} ← Удаляем эту строку
  {row: 233, hash: "DDD"}
  {row: 234, hash: "EEE"}

После удаления (новый snapshot):
  {row: 230, hash: "AAA"}
  {row: 231, hash: "BBB"}
  {row: 232, hash: "DDD"} ← Эта строка СДВИНУЛАСЬ вверх!
  {row: 233, hash: "EEE"}

Результат compareSnapshots():
  row 230: не изменена ✅
  row 231: не изменена ✅
  row 232: hash "CCC" → "DDD" → MODIFIED ❌ (ложное срабатывание!)
  row 233: hash "DDD" → "EEE" → MODIFIED ❌ (ложное срабатывание!)
  row 234: удалена ✅

Проблема: Удаление обнаруживается, НО строка 234 помечается как удаленная,
хотя на самом деле была удалена строка 232!
```

### Проблема #2: EDIT события полностью пропускались

**Код V1:**
```javascript
if (changeType === 'EDIT') {
    Logger.log('⏭️ Skipping EDIT event');
    return;  // ❌ Выход БЕЗ сравнения snapshots!
}
```

**Проблема:**
- Google Sheets отправляет EDIT события при удалении строк (пересчет формул, обновление ссылок)
- V1 полностью игнорировала эти события
- Snapshot НЕ обновлялся → удаления НЕ обнаруживались

---

## ✅ Решение в V2

### Исправление #1: Snapshot с уникальными ID

**V2 код:**
```javascript
snapshot.push({
    row: row,      // Физический номер (только для отладки)
    id: rowId,     // ✅ Уникальный ID (название организации)
    hash: rowHash
});
```

**Как работает V2:**

```
До удаления (старый snapshot):
  {row: 230, id: "ООО Альфа", hash: "AAA"}
  {row: 231, id: "ООО Бета", hash: "BBB"}
  {row: 232, id: "ООО Гамма", hash: "CCC"} ← Удаляем
  {row: 233, id: "ООО Дельта", hash: "DDD"}
  {row: 234, id: "ООО Эпсилон", hash: "EEE"}

После удаления (новый snapshot):
  {row: 230, id: "ООО Альфа", hash: "AAA"}
  {row: 231, id: "ООО Бета", hash: "BBB"}
  {row: 232, id: "ООО Дельта", hash: "DDD"} ← Сдвинулась
  {row: 233, id: "ООО Эпсилон", hash: "EEE"}

Результат compareSnapshots() V2:
  id "ООО Альфа": не изменена ✅
  id "ООО Бета": не изменена ✅
  id "ООО Гамма": DELETED ✅ (правильно!)
  id "ООО Дельта": не изменена ✅
  id "ООО Эпсилон": не изменена ✅

Удаленная строка: {row: 232, id: "ООО Гамма"}
```

**Преимущества:**
- ✅ Правильное обнаружение удалений по ID
- ✅ Нет ложных срабатываний для сдвинутых строк
- ✅ Точное указание номера удаленной строки

### Исправление #2: EDIT события обрабатываются

**V2 код:**
```javascript
if (changeType === 'EDIT') {
    Logger.log('📝 EDIT event - checking for deletions via snapshot comparison');
    // ✅ НЕ выходим! Продолжаем сравнение snapshots
}

// Сравниваем snapshots...
const changes = compareSnapshots(oldSnapshot, newSnapshot);

// ✅ Для EDIT без структурных изменений - пропускаем webhook
if (changeType === 'EDIT' && changes.deleted.length === 0 && changes.added.length === 0) {
    Logger.log('⏭️ EDIT event with no structural changes - skipping webhook');
    saveSnapshot(newSnapshot);
    return;
}

// Если есть удаления - отправляем webhook
if (changes.deleted.length > 0) {
    // ...
}
```

**Преимущества:**
- ✅ EDIT события сравниваются со snapshot
- ✅ Удаления обнаруживаются даже в EDIT событиях
- ✅ Snapshot всегда актуален

### Исправление #3: Тестовая функция для отладки

**Добавлена функция `testDeletionDetection()`:**
```javascript
function testDeletionDetection() {
    // Сравнивает текущую таблицу с сохраненным snapshot
    // Показывает, какие изменения будут обнаружены
    // Полезно для отладки
}
```

---

## 📋 Инструкция по обновлению до V2

### Шаг 1: Обновите код в Apps Script

1. **Откройте Google Sheets → Расширения → Apps Script**
2. **Скопируйте весь код** из файла `/opt/contract-rag-bot/google_apps_script_smart_v2.js`
3. **Замените весь старый код** новым
4. **Сохраните** (Ctrl+S)

### Шаг 2: Инициализируйте новый snapshot

**ВАЖНО:** V2 использует другой ключ snapshot (`table_snapshot_v2`), поэтому нужно создать новый snapshot.

1. В Apps Script выберите функцию **`initializeSnapshot`**
2. Нажмите **Run**
3. Посмотрите логи (Execution log)

**Должно быть:**
```
🚀 Initializing snapshot (V2)...
✅ Snapshot initialized with 228 rows
Sample rows:
  Row 2: ID="ООО Альфа", hash=123456789
  Row 3: ID="ООО Бета", hash=987654321
  ...
```

### Шаг 3: Триггеры остаются прежними

Триггеры НЕ нужно пересоздавать! Используйте те же триггеры:

| Функция | Тип события |
|---------|-------------|
| `onSheetEdit` | **При редактировании** (On edit) |
| `onSheetChange` | **При изменении** (On change) |

### Шаг 4: Тест удаления

1. **Добавьте тестовую строку** в конец таблицы (например, "ООО ТЕСТ УДАЛЕНИЯ")
2. **Подождите 5 секунд** (чтобы snapshot обновился после onSheetEdit)
3. **Удалите эту строку** (правой кнопкой → Удалить строку)
4. **Подождите 70 секунд** (60с debounce + 10с обработка)
5. **Проверьте логи Apps Script** (Выполнения)

**Должно быть в логах:**
```
📊 Structure change detected: REMOVE_ROW (или EDIT)
Changes detected:
  Added: 0 rows: []
  Modified: 0 rows: []
  Deleted: 1 rows: ["ООО ТЕСТ УДАЛЕНИЯ"]
🗑️ Deleted rows: [229] (IDs: ["ООО ТЕСТ УДАЛЕНИЯ"])
✅ Webhook sent successfully
```

6. **Проверьте логи сервера:**
```bash
journalctl -u contract-rag-bot --since "1 minute ago" | grep -i deleted
```

**Должно появиться:**
```
INFO | src.webhooks.handlers | 🗑️ Processing deletion of 1 rows: [229]
INFO | src.webhooks.handlers | ✅ Soft-deleted 1 contracts from rows: [229]
```

---

## 🧪 Дополнительные тестовые функции

### testDeletionDetection()

Проверяет, какие изменения будут обнаружены без отправки webhook:

```
Запустите: testDeletionDetection
Результат: Показывает added/modified/deleted между текущей таблицей и snapshot
```

### showCurrentSnapshot()

Показывает сохраненный snapshot:

```
Запустите: showCurrentSnapshot
Результат: Список всех строк в snapshot с ID и hash
```

### resetSnapshot()

Сбрасывает snapshot (для отладки):

```
Запустите: resetSnapshot
Результат: Следующий onChange создаст новый snapshot
```

---

## 📊 Сравнение V1 vs V2

| Функция | V1 | V2 |
|---------|----|----|
| **Обнаружение удалений** | ✅ Да, но неточно | ✅ Да, точно |
| **Сдвиг строк** | ❌ Ложные срабатывания | ✅ Правильная обработка |
| **EDIT события** | ❌ Пропускаются | ✅ Обрабатываются |
| **Удаленная строка** | ❌ Неправильный номер | ✅ Правильный номер |
| **Уникальный ID** | ❌ Нет | ✅ Название организации |
| **Отладка** | ⚠️ Базовая | ✅ testDeletionDetection() |

---

## ⚠️ Важные замечания

### 1. Уникальность названий организаций

V2 использует **название организации** (первая ячейка) как уникальный ID.

**Это означает:**
- ✅ Если организация "ООО Альфа" переименована в "ООО Альфа Плюс" → обнаружится как DELETED + ADDED
- ⚠️ Если в таблице **две строки с одинаковым названием**, они будут конфликтовать

**Рекомендация:** Убедитесь, что названия организаций уникальны.

### 2. Пустые строки

V2 пропускает строки **БЕЗ названия организации** (первая ячейка пустая).

**Логи покажут:**
```
⚠️ Skipping row 15: no organization name
```

### 3. Размер snapshot

PropertiesService имеет ограничение **512 КБ** на одно свойство.

Для таблицы с 1000 строк snapshot будет ~50 КБ → в пределах лимита ✅

---

## 🎯 Результат

После обновления до V2:

- ✅ Удаление строк обнаруживается **правильно и точно**
- ✅ EDIT события обрабатываются
- ✅ Webhook отправляется с **правильными номерами строк**
- ✅ Backend помечает контракты как `is_deleted=True`
- ✅ Поиск НЕ показывает удаленные организации (благодаря фильтрации в src/bot/handlers/organization.py)

---

**Файл:** `/opt/contract-rag-bot/WEBHOOK_DELETION_FIX.md`
**Скрипт V2:** `/opt/contract-rag-bot/google_apps_script_smart_v2.js`
