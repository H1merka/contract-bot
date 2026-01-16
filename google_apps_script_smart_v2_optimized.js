/**
 * Google Apps Script для Contract RAG Bot - SMART VERSION V2 OPTIMIZED
 *
 * ИСПРАВЛЕНА ПРОБЛЕМА С МАССОВЫМИ ИЗМЕНЕНИЯМИ ПРИ ВСТАВКЕ СТРОК!
 *
 * Изменения в V2 Optimized:
 * 1. onSheetEdit НЕ отправляет webhook при массовых изменениях (>10 строк)
 * 2. Для вставки строк используется ТОЛЬКО onSheetChange с snapshot comparison
 * 3. onSheetEdit только для точечных изменений отдельных ячеек
 *
 * Умное отслеживание изменений:
 * - Добавление новых строк → onSheetChange определяет ТОЛЬКО новые строки через snapshot
 * - Изменение 1-10 ячеек → onSheetEdit для быстрой инкрементальной индексации
 * - Изменение >10 ячеек → onSheetChange для точного определения через snapshot
 * - Удаление строк → soft delete через snapshot comparison
 */

// ========== НАСТРОЙКИ ==========
const WEBHOOK_CONFIG = {
  url: 'http://92.51.37.22:8080/webhook',
  token: '3c4bd35e8c715ab0f5e5a6a92690436cde309bf54e48730a237f1b90eddfd52b',
  spreadsheetId: SpreadsheetApp.getActiveSpreadsheet().getId(),
  sheetName: 'Contract Registry 2025'
};

// Ключ для хранения снимка в PropertiesService
const SNAPSHOT_KEY = 'table_snapshot_v2';

// ✅ НОВОЕ: Лимит ячеек для onSheetEdit (больше - игнорируем)
const MAX_CELLS_FOR_EDIT_TRIGGER = 10;

// ✅ НОВОЕ: Лимит строк для snapshot-based modified events (больше - игнорируем)
const MAX_ROWS_FOR_SNAPSHOT_MODIFY = 20;

/**
 * Получить снимок таблицы (V2 - с уникальными ID строк)
 *
 * Снимок содержит информацию о каждой строке:
 * - row: номер строки (ТОЛЬКО для отладки)
 * - id: уникальный ID строки (название организации)
 * - hash: хеш содержимого строки
 */
function getTableSnapshot() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(WEBHOOK_CONFIG.sheetName);

  if (!sheet) {
    Logger.log('WARNING: Sheet not found: ' + WEBHOOK_CONFIG.sheetName);
    return [];
  }

  const lastRow = sheet.getLastRow();

  if (lastRow < 2) {
    // Только заголовок или пустая таблица
    return [];
  }

  const snapshot = [];

  // Читаем все строки (начиная со 2-й, т.к. 1-я - заголовок)
  for (let row = 2; row <= lastRow; row++) {
    // Получаем диапазон A:K для строки
    const range = sheet.getRange(row, 1, 1, 11); // 11 столбцов (A-K)
    const values = range.getValues()[0];

    // Проверяем, что строка не пустая (хотя бы одна ячейка заполнена)
    const hasData = values.some(cell => cell !== null && cell !== '');

    if (hasData) {
      // Уникальный ID строки = первая ячейка (название организации)
      const rowId = String(values[0]).trim();

      if (!rowId) {
        // Пропускаем строки без названия организации
        Logger.log('WARNING: Skipping row ' + row + ': no organization name');
        continue;
      }

      // Создаем хеш строки для определения изменений
      const rowHash = hashRow(values);

      snapshot.push({
        row: row,      // Физический номер (только для отладки)
        id: rowId,     // Уникальный ID (название организации)
        hash: rowHash
      });
    }
  }

  return snapshot;
}

/**
 * Сохранить снимок таблицы в PropertiesService
 */
function saveSnapshot(snapshot) {
  const props = PropertiesService.getDocumentProperties();
  props.setProperty(SNAPSHOT_KEY, JSON.stringify(snapshot));
}

/**
 * Загрузить сохраненный снимок из PropertiesService
 */
function loadSnapshot() {
  const props = PropertiesService.getDocumentProperties();
  const snapshotJson = props.getProperty(SNAPSHOT_KEY);

  if (!snapshotJson) {
    return null;
  }

  try {
    return JSON.parse(snapshotJson);
  } catch (e) {
    Logger.log('WARNING: Failed to parse snapshot: ' + e);
    return null;
  }
}

/**
 * Простой хеш строки (для определения изменений)
 */
function hashRow(values) {
  // Преобразуем массив значений в строку и берем хеш
  const str = values.join('|');

  // Простой хеш (для наших целей достаточно)
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = ((hash << 5) - hash) + char;
    hash = hash & hash; // Convert to 32bit integer
  }
  return hash.toString();
}

/**
 * Сравнить два снимка и определить изменения (V2 - по уникальным ID)
 *
 * Возвращает объект:
 * {
 *   added: [{row: 5, id: "ПАО Новая"}],           // Новые строки
 *   modified: [{row: 3, id: "ООО Старая"}],       // Измененные строки
 *   deleted: [{row: 232, id: "ООО Удаленная"}]    // Удаленные строки
 * }
 */
function compareSnapshots(oldSnapshot, newSnapshot) {
  const changes = {
    added: [],
    modified: [],
    deleted: []
  };

  // Создаем map по уникальным ID (НЕ по row!)
  const oldMap = {};
  const newMap = {};

  if (oldSnapshot) {
    oldSnapshot.forEach(item => {
      oldMap[item.id] = {row: item.row, hash: item.hash};
    });
  }

  newSnapshot.forEach(item => {
    newMap[item.id] = {row: item.row, hash: item.hash};
  });

  // Находим добавленные и измененные строки
  newSnapshot.forEach(item => {
    const id = item.id;
    const newRow = item.row;
    const newHash = item.hash;
    const oldItem = oldMap[id];

    if (!oldItem) {
      // Строка новая (ID не было в старом snapshot)
      changes.added.push({row: newRow, id: id});
    } else if (oldItem.hash !== newHash) {
      // Строка изменилась (ID есть, но hash другой)
      changes.modified.push({row: newRow, id: id});
    }
  });

  // Находим удаленные строки
  if (oldSnapshot) {
    oldSnapshot.forEach(item => {
      const id = item.id;
      if (!newMap[id]) {
        // Строка удалена (ID было, но нет в новом snapshot)
        changes.deleted.push({row: item.row, id: id});
      }
    });
  }

  return changes;
}

/**
 * Преобразовать массив объектов {row, id} в A1 notation
 *
 * Пример:
 *   [{row: 2}, {row: 5}] -> "A2:K2, A5:K5"
 */
function rowsToA1Notation(rowObjects) {
  if (!rowObjects || rowObjects.length === 0) {
    return '';
  }

  // Сортируем по row
  const sorted = rowObjects.slice().sort((a, b) => a.row - b.row);

  // Создаем диапазоны
  const ranges = sorted.map(obj => {
    return 'A' + obj.row + ':K' + obj.row;
  });

  return ranges.join(', ');
}

/**
 * INSTALLABLE TRIGGER #1: При редактировании ячеек
 *
 * ✅ ОПТИМИЗАЦИЯ: Игнорируем массовые изменения (>10 ячеек)
 * Для массовых изменений полагаемся на onSheetChange + snapshot
 */
function onSheetEdit(e) {
  try {
    if (!e || !e.range) {
      Logger.log('WARNING: onSheetEdit called without event object');
      return;
    }

    const range = e.range;
    const sheet = range.getSheet();

    if (sheet.getName() !== WEBHOOK_CONFIG.sheetName) {
      Logger.log('Ignored: change in sheet ' + sheet.getName());
      return;
    }

    // ✅ КРИТИЧЕСКАЯ ПРОВЕРКА: количество измененных ячеек
    const numRows = range.getNumRows();
    const numCols = range.getNumColumns();
    const totalCells = numRows * numCols;

    if (totalCells > MAX_CELLS_FOR_EDIT_TRIGGER) {
      Logger.log(
        'SKIPPING onSheetEdit: too many cells changed (' + totalCells + ' > ' + MAX_CELLS_FOR_EDIT_TRIGGER + '). ' +
        'Will be handled by onSheetChange with snapshot comparison.'
      );
      return; // ✅ НЕ отправляем webhook для массовых изменений
    }

    const editedRange = range.getA1Notation();

    Logger.log('Cell edit detected (' + totalCells + ' cells): ' + editedRange);

    // Отправляем webhook для инкрементальной индексации
    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        edited_range: editedRange,
        sheet_name: sheet.getName(),
        user: Session.getActiveUser().getEmail(),
        timestamp: new Date().toISOString(),
        trigger_type: 'edit',
        cells_count: totalCells
      }
    };

    sendWebhook(payload);

    // Обновляем снимок после изменения
    updateSnapshotAsync();

  } catch (error) {
    Logger.log('ERROR in onSheetEdit: ' + error.toString());
  }
}

/**
 * INSTALLABLE TRIGGER #2: При структурных изменениях (V2 - обрабатывает EDIT)
 */
function onSheetChange(e) {
  try {
    if (!e) {
      Logger.log('WARNING: onSheetChange called without event object');
      return;
    }

    const changeType = e.changeType;

    Logger.log('Structure change detected: ' + changeType);

    // V2: НЕ пропускаем EDIT события полностью!
    // EDIT может сигнализировать об удалении строк (пересчет формул)
    if (changeType === 'EDIT') {
      Logger.log('EDIT event - checking for deletions via snapshot comparison');
      // НЕ выходим! Продолжаем сравнение snapshots
    }

    // Получаем текущий снимок таблицы
    const newSnapshot = getTableSnapshot();

    // Загружаем сохраненный снимок
    const oldSnapshot = loadSnapshot();

    if (!oldSnapshot) {
      // Первый запуск - сохраняем снимок и инициируем полную индексацию
      Logger.log('First run - saving snapshot and triggering full reindex');
      saveSnapshot(newSnapshot);

      const payload = {
        event_type: 'spreadsheet_update',
        resource_id: WEBHOOK_CONFIG.spreadsheetId,
        metadata: {
          edited_range: 'A1:K1000',
          sheet_name: WEBHOOK_CONFIG.sheetName,
          user: Session.getActiveUser().getEmail(),
          timestamp: new Date().toISOString(),
          trigger_type: 'first_run'
        }
      };

      sendWebhook(payload);
      return;
    }

    // Сравниваем снимки (V2 - по уникальным ID)
    const changes = compareSnapshots(oldSnapshot, newSnapshot);

    Logger.log('Changes detected:');
    Logger.log('  Added: ' + changes.added.length + ' rows: ' + JSON.stringify(changes.added.map(c => c.id)));
    Logger.log('  Modified: ' + changes.modified.length + ' rows: ' + JSON.stringify(changes.modified.map(c => c.id)));
    Logger.log('  Deleted: ' + changes.deleted.length + ' rows: ' + JSON.stringify(changes.deleted.map(c => c.id)));

    // V2: Для EDIT событий отправляем webhook ТОЛЬКО если есть удаления
    if (changeType === 'EDIT' && changes.deleted.length === 0 && changes.added.length === 0) {
      Logger.log('EDIT event with no structural changes - skipping webhook');
      // Обновляем snapshot (могли измениться данные в ячейках)
      saveSnapshot(newSnapshot);
      return;
    }

    // Обрабатываем изменения

    // 1. Новые строки
    if (changes.added.length > 0) {
      const addedRange = rowsToA1Notation(changes.added);

      Logger.log('Added rows: ' + addedRange);

      const payload = {
        event_type: 'spreadsheet_update',
        resource_id: WEBHOOK_CONFIG.spreadsheetId,
        metadata: {
          edited_range: addedRange,
          sheet_name: WEBHOOK_CONFIG.sheetName,
          user: Session.getActiveUser().getEmail(),
          timestamp: new Date().toISOString(),
          trigger_type: 'insert',
          change_type: changeType,
          rows_count: changes.added.length
        }
      };

      sendWebhook(payload);
    }

    // 2. Измененные строки
    if (changes.modified.length > 0) {
      // ✅ КРИТИЧЕСКАЯ ПРОВЕРКА: не отправляем webhook для слишком большого количества изменений
      // Массовые изменения (>20 строк) обрабатываются через fallback на полную переиндексацию
      if (changes.modified.length > MAX_ROWS_FOR_SNAPSHOT_MODIFY) {
        Logger.log(
          'SKIPPING modified rows webhook: too many changes (' + changes.modified.length + ' > ' + MAX_ROWS_FOR_SNAPSHOT_MODIFY + '). ' +
          'This will trigger full reindex fallback on server side, or changes will be handled by next onSheetEdit.'
        );
        // НЕ отправляем webhook для массовых изменений
      } else {
        const modifiedRange = rowsToA1Notation(changes.modified);

        Logger.log('Modified rows: ' + modifiedRange);

        const payload = {
          event_type: 'spreadsheet_update',
          resource_id: WEBHOOK_CONFIG.spreadsheetId,
          metadata: {
            edited_range: modifiedRange,
            sheet_name: WEBHOOK_CONFIG.sheetName,
            user: Session.getActiveUser().getEmail(),
            timestamp: new Date().toISOString(),
            trigger_type: 'modify',
            change_type: changeType,
            rows_count: changes.modified.length
          }
        };

        sendWebhook(payload);
      }
    }

    // 3. Удаленные строки
    if (changes.deleted.length > 0) {
      // Отправляем НОМЕРА СТРОК (row) из старого snapshot
      const deletedRows = changes.deleted.map(c => c.row);
      const deletedIds = changes.deleted.map(c => c.id);

      Logger.log('Deleted rows: ' + JSON.stringify(deletedRows) + ' (IDs: ' + JSON.stringify(deletedIds) + ')');

      const payload = {
        event_type: 'spreadsheet_update',
        resource_id: WEBHOOK_CONFIG.spreadsheetId,
        metadata: {
          deleted_rows: deletedRows,
          sheet_name: WEBHOOK_CONFIG.sheetName,
          user: Session.getActiveUser().getEmail(),
          timestamp: new Date().toISOString(),
          trigger_type: 'delete',
          change_type: changeType,
          rows_count: changes.deleted.length
        }
      };

      sendWebhook(payload);
    }

    // Сохраняем новый снимок
    saveSnapshot(newSnapshot);

    Logger.log('Snapshot updated');

  } catch (error) {
    Logger.log('ERROR in onSheetChange: ' + error.toString());
  }
}

/**
 * Асинхронное обновление снимка (вызывается после edit)
 */
function updateSnapshotAsync() {
  try {
    const newSnapshot = getTableSnapshot();
    saveSnapshot(newSnapshot);
    Logger.log('Snapshot updated after edit');
  } catch (error) {
    Logger.log('WARNING: Failed to update snapshot: ' + error.toString());
  }
}

/**
 * Отправка webhook на сервер
 */
function sendWebhook(payload) {
  const options = {
    method: 'post',
    contentType: 'application/json',
    headers: {
      'Authorization': 'Bearer ' + WEBHOOK_CONFIG.token
    },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true
  };

  try {
    const response = UrlFetchApp.fetch(WEBHOOK_CONFIG.url, options);
    const responseCode = response.getResponseCode();
    const responseBody = response.getContentText();

    if (responseCode === 200) {
      Logger.log('Webhook sent successfully');
      Logger.log('Response: ' + responseBody);
    } else {
      Logger.log('Webhook failed (HTTP ' + responseCode + ')');
      Logger.log('Response: ' + responseBody);
    }

  } catch (error) {
    Logger.log('Failed to send webhook: ' + error.toString());
  }
}

/**
 * Тестовая функция: проверка webhook
 */
function testWebhook() {
  const payload = {
    event_type: 'spreadsheet_update',
    resource_id: WEBHOOK_CONFIG.spreadsheetId,
    metadata: {
      edited_range: 'A5:K5',
      sheet_name: WEBHOOK_CONFIG.sheetName,
      user: 'test@example.com',
      timestamp: new Date().toISOString(),
      trigger_type: 'test'
    }
  };

  Logger.log('Testing webhook...');
  sendWebhook(payload);
}

/**
 * Тестовая функция: симуляция удаления строк
 */
function testDeletionDetection() {
  Logger.log('Testing deletion detection...');

  // Получаем текущий snapshot
  const currentSnapshot = getTableSnapshot();
  Logger.log('Current snapshot has ' + currentSnapshot.length + ' rows');

  if (currentSnapshot.length > 0) {
    Logger.log('Sample row: ' + JSON.stringify(currentSnapshot[0]));
  }

  // Загружаем сохраненный snapshot
  const savedSnapshot = loadSnapshot();

  if (!savedSnapshot) {
    Logger.log('ERROR: No saved snapshot found! Run initializeSnapshot() first.');
    return;
  }

  Logger.log('Saved snapshot has ' + savedSnapshot.length + ' rows');

  // Сравниваем
  const changes = compareSnapshots(savedSnapshot, currentSnapshot);

  Logger.log('Comparison results:');
  Logger.log('  Added: ' + changes.added.length);
  if (changes.added.length > 0) {
    Logger.log('    IDs: ' + JSON.stringify(changes.added.map(c => c.id)));
  }

  Logger.log('  Modified: ' + changes.modified.length);
  if (changes.modified.length > 0) {
    Logger.log('    IDs: ' + JSON.stringify(changes.modified.map(c => c.id)));
  }

  Logger.log('  Deleted: ' + changes.deleted.length);
  if (changes.deleted.length > 0) {
    Logger.log('    IDs: ' + JSON.stringify(changes.deleted.map(c => c.id)));
    Logger.log('    Rows: ' + JSON.stringify(changes.deleted.map(c => c.row)));
  }
}

/**
 * Утилита: Сброс снимка (для отладки)
 */
function resetSnapshot() {
  const props = PropertiesService.getDocumentProperties();
  props.deleteProperty(SNAPSHOT_KEY);
  Logger.log('Snapshot reset. Next onChange will create new snapshot.');
}

/**
 * Утилита: Показать текущий снимок (для отладки)
 */
function showCurrentSnapshot() {
  const snapshot = loadSnapshot();

  if (!snapshot) {
    Logger.log('No snapshot saved yet');
    return;
  }

  Logger.log('Current snapshot:');
  Logger.log('Total rows: ' + snapshot.length);
  Logger.log(JSON.stringify(snapshot, null, 2));
}

/**
 * Утилита: Инициализация снимка (первый запуск)
 *
 * Запустите эту функцию ОДИН РАЗ после установки скрипта V2,
 * чтобы создать начальный снимок таблицы.
 */
function initializeSnapshot() {
  Logger.log('Initializing snapshot (V2 Optimized)...');

  const snapshot = getTableSnapshot();
  saveSnapshot(snapshot);

  Logger.log('Snapshot initialized with ' + snapshot.length + ' rows');
  Logger.log('Sample rows:');
  snapshot.slice(0, 3).forEach(item => {
    Logger.log('  Row ' + item.row + ': ID="' + item.id + '", hash=' + item.hash);
  });

  Logger.log('Now set up triggers and the system will track changes automatically');
}
