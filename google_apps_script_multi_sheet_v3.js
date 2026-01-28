/**
 * Google Apps Script для Contract RAG Bot - MULTI-SHEET VERSION V3
 *
 * ПОДДЕРЖКА МНОЖЕСТВЕННЫХ ЛИСТОВ (22+ sheets)
 *
 * Изменения в V3 (Multi-Sheet):
 * 1. ✅ Работа с НЕСКОЛЬКИМИ листами одновременно
 * 2. ✅ Конфигурация enabled sheets (только активные листы отслеживаются)
 * 3. ✅ Отправка sheet_name в metadata для роутинга
 * 4. ✅ Per-sheet snapshot для точного отслеживания изменений
 * 5. ✅ Централизованная конфигурация (синхронизирована с backend)
 *
 * Умное отслеживание изменений:
 * - Точечные изменения (1-10 ячеек) → onSheetEdit (быстрая инкрементальная индексация)
 * - Массовые изменения (>10 ячеек) → onSheetChange (snapshot-based detection)
 * - Добавление строк → onSheetChange (автоопределение новых строк)
 * - Удаление строк → onSheetChange (soft delete через snapshot comparison)
 */

// ==========================================================================
// ⚙️ КРИТИЧЕСКАЯ КОНФИГУРАЦИЯ - ОБНОВИТЕ ПЕРЕД ИСПОЛЬЗОВАНИЕМ!
// ==========================================================================

const WEBHOOK_CONFIG = {
  // 🔴 ОБНОВИТЕ на ваш IP-адрес сервера!
  url: 'http://YOUR_SERVER_IP:8080/webhook',

  // 🔴 ОБНОВИТЕ токен! Должен совпадать с WEBHOOK_SECRET_TOKEN в .env
  // Сгенерировать новый: openssl rand -hex 32
  token: 'YOUR_WEBHOOK_SECRET_TOKEN_HERE',

  // ✅ Автоматически определяется (НЕ МЕНЯТЬ)
  spreadsheetId: SpreadsheetApp.getActiveSpreadsheet().getId()
};

// ==========================================================================
// 📋 КОНФИГУРАЦИЯ ОТСЛЕЖИВАЕМЫХ ЛИСТОВ
//
// ВАЖНО: Эта конфигурация должна быть синхронизирована с backend!
// Только листы с enabled: true будут отслеживаться триггерами.
// Совпадает с GOOGLE_SHEETS_CONFIG в src/config.py
// ==========================================================================

const SHEETS_CONFIG = {
  // ========== ОСНОВНЫЕ РЕЕСТРЫ (ENABLED) ==========
  // Приоритет 1 - индексируются в первую очередь

  "Contract Registry 2025": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Договоры подряда 2025"
  },
  "Contract Registry 2024": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Договоры подряда 2024"
  },
  "Contract Registry 2023": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Договоры подряда 2023"
  },
  "Contract Registry 2022": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Договоры подряда 2022"
  },

  "Internal Registry 2025": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Исполнительские работы 2025"
  },
  "Internal Registry 2024": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Исполнительские работы 2024"
  },
  "Internal Registry 2023": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Исполнительские работы 2023"
  },
  "Internal Registry 2022": {
    enabled: true,
    priority: 1,
    incremental_indexing: true,
    description: "Исполнительские работы 2022"
  },

  // ========== ДОПОЛНИТЕЛЬНЫЕ РЕЕСТРЫ (DISABLED BY DEFAULT) ==========
  // Включаются вручную через /enable_sheet команду или изменением enabled: true

  "NDA": {
    enabled: false,
    priority: 2,
    incremental_indexing: false,
    description: "NDA соглашения"
  },
  "Service Memos": {
    enabled: false,
    priority: 2,
    incremental_indexing: false,
    description: "Служебные записки"
  },
  "Internal Contracts Registry": {
    enabled: false,
    priority: 2,
    incremental_indexing: false,
    description: "Внутренние контракты"
  },
  "Agency Contracts Registry": {
    enabled: false,
    priority: 2,
    incremental_indexing: false,
    description: "Agency Contracts"
  },
  "Supplier Contracts Registry": {
    enabled: false,
    priority: 3,
    incremental_indexing: false,
    description: "Supplier Contracts"
  },

  // Клиент-специфичные листы
  "Client A 2023": {
    enabled: false,
    priority: 2,
    incremental_indexing: false,
    description: "Client A 2023"
  },
  "Client A 2024": {
    enabled: false,
    priority: 2,
    incremental_indexing: false,
    description: "Client A 2024"
  },
  "Client A 2022": {
    enabled: false,
    priority: 3,
    incremental_indexing: false,
    description: "Client A 2022"
  },
  "Client B": {
    enabled: false,
    priority: 3,
    incremental_indexing: false,
    description: "Client B контракты"
  },
  "Client C": {
    enabled: false,
    priority: 3,
    incremental_indexing: false,
    description: "Client C контракты"
  },
  "Client D": {
    enabled: false,
    priority: 3,
    incremental_indexing: false,
    description: "Client D контракты"
  },

  // Архив
  "Реестр 2019-2021": {
    enabled: false,
    priority: 4,
    incremental_indexing: false,
    description: "Архивные контракты"
  },

  // Справочные листы (НЕ ИНДЕКСИРУЮТСЯ)
  "Projects & Legal Entities": {
    enabled: false,
    priority: 4,
    incremental_indexing: false,
    description: "Справочник - игнорировать"
  },
  "Email Contacts": {
    enabled: false,
    priority: 4,
    incremental_indexing: false,
    description: "Справочник - игнорировать"
  }
};

// ==========================================================================
// 🔧 НАСТРОЙКИ ОПТИМИЗАЦИИ
// ==========================================================================

// Лимит ячеек для onSheetEdit (больше - игнорируем и ждем onSheetChange)
const MAX_CELLS_FOR_EDIT_TRIGGER = 10;

// Лимит строк для snapshot-based modified events
const MAX_ROWS_FOR_SNAPSHOT_MODIFY = 20;

// Ключ для хранения snapshot в PropertiesService (per-sheet)
const SNAPSHOT_KEY_PREFIX = 'table_snapshot_v3_';

// ==========================================================================
// 📚 HELPER FUNCTIONS
// ==========================================================================

/**
 * Проверить, отслеживается ли данный лист
 */
function isSheetEnabled(sheetName) {
  const config = SHEETS_CONFIG[sheetName];
  return config && config.enabled === true;
}

/**
 * Получить конфигурацию листа
 */
function getSheetConfig(sheetName) {
  return SHEETS_CONFIG[sheetName] || null;
}

/**
 * Получить список всех enabled листов
 */
function getEnabledSheets() {
  return Object.keys(SHEETS_CONFIG).filter(name => SHEETS_CONFIG[name].enabled);
}

/**
 * Получить ключ для snapshot конкретного листа
 */
function getSnapshotKey(sheetName) {
  return SNAPSHOT_KEY_PREFIX + sheetName;
}

/**
 * Простой хеш строки (для определения изменений)
 */
function hashRow(values) {
  const str = values.join('|');
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = ((hash << 5) - hash) + char;
    hash = hash & hash; // Convert to 32bit integer
  }
  return hash.toString();
}

// ==========================================================================
// 📸 SNAPSHOT MANAGEMENT (PER-SHEET)
// ==========================================================================

/**
 * Получить снимок таблицы для конкретного листа
 *
 * Снимок содержит:
 * - row: номер строки (для отладки)
 * - id: уникальный ID (название организации - первая ячейка)
 * - hash: хеш содержимого строки
 */
function getTableSnapshot(sheetName) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = ss.getSheetByName(sheetName);

  if (!sheet) {
    Logger.log('WARNING: Sheet not found: ' + sheetName);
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
    // Получаем диапазон A:K для строки (11 столбцов)
    const range = sheet.getRange(row, 1, 1, 11);
    const values = range.getValues()[0];

    // Проверяем, что строка не пустая
    const hasData = values.some(cell => cell !== null && cell !== '');

    if (hasData) {
      // Уникальный ID строки = первая ячейка (название организации)
      const rowId = String(values[0]).trim();

      if (!rowId) {
        // Пропускаем строки без названия организации
        continue;
      }

      const rowHash = hashRow(values);

      snapshot.push({
        row: row,
        id: rowId,
        hash: rowHash
      });
    }
  }

  return snapshot;
}

/**
 * Сохранить снимок конкретного листа
 */
function saveSnapshot(sheetName, snapshot) {
  const props = PropertiesService.getDocumentProperties();
  const key = getSnapshotKey(sheetName);
  props.setProperty(key, JSON.stringify(snapshot));
}

/**
 * Загрузить сохраненный снимок листа
 */
function loadSnapshot(sheetName) {
  const props = PropertiesService.getDocumentProperties();
  const key = getSnapshotKey(sheetName);
  const snapshotJson = props.getProperty(key);

  if (!snapshotJson) {
    return null;
  }

  try {
    return JSON.parse(snapshotJson);
  } catch (e) {
    Logger.log('WARNING: Failed to parse snapshot for ' + sheetName + ': ' + e);
    return null;
  }
}

/**
 * Сравнить два снимка и определить изменения
 *
 * Возвращает: {added: [], modified: [], deleted: []}
 */
function compareSnapshots(oldSnapshot, newSnapshot) {
  const changes = {
    added: [],
    modified: [],
    deleted: []
  };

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

  // Новые и измененные строки
  newSnapshot.forEach(item => {
    const oldItem = oldMap[item.id];
    if (!oldItem) {
      changes.added.push({row: item.row, id: item.id});
    } else if (oldItem.hash !== item.hash) {
      changes.modified.push({row: item.row, id: item.id});
    }
  });

  // Удаленные строки
  if (oldSnapshot) {
    oldSnapshot.forEach(item => {
      if (!newMap[item.id]) {
        changes.deleted.push({row: item.row, id: item.id});
      }
    });
  }

  return changes;
}

/**
 * Преобразовать массив {row, id} в A1 notation
 */
function rowsToA1Notation(rowObjects) {
  if (!rowObjects || rowObjects.length === 0) {
    return '';
  }

  const sorted = rowObjects.slice().sort((a, b) => a.row - b.row);
  const ranges = sorted.map(obj => 'A' + obj.row + ':K' + obj.row);
  return ranges.join(', ');
}

// ==========================================================================
// 🔔 INSTALLABLE TRIGGERS
// ==========================================================================

/**
 * INSTALLABLE TRIGGER #1: При редактировании ячеек
 *
 * Обрабатывает точечные изменения (1-10 ячеек).
 * Массовые изменения игнорируются и обрабатываются через onSheetChange.
 */
function onSheetEdit(e) {
  try {
    if (!e || !e.range) {
      Logger.log('WARNING: onSheetEdit called without event object');
      return;
    }

    const range = e.range;
    const sheet = range.getSheet();
    const sheetName = sheet.getName();

    // ✅ КРИТИЧЕСКАЯ ПРОВЕРКА: лист включен?
    if (!isSheetEnabled(sheetName)) {
      Logger.log('Ignored: sheet "' + sheetName + '" is not enabled in SHEETS_CONFIG');
      return;
    }

    // Проверка количества измененных ячеек
    const numRows = range.getNumRows();
    const numCols = range.getNumColumns();
    const totalCells = numRows * numCols;

    if (totalCells > MAX_CELLS_FOR_EDIT_TRIGGER) {
      Logger.log(
        'SKIPPING onSheetEdit for "' + sheetName + '": too many cells (' + totalCells + ' > ' +
        MAX_CELLS_FOR_EDIT_TRIGGER + '). Will be handled by onSheetChange.'
      );
      return;
    }

    const editedRange = range.getA1Notation();
    Logger.log('Cell edit in "' + sheetName + '" (' + totalCells + ' cells): ' + editedRange);

    // Отправляем webhook
    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        edited_range: editedRange,
        sheet_name: sheetName,  // ✅ КРИТИЧНО для multi-sheet routing
        user: Session.getActiveUser().getEmail(),
        timestamp: new Date().toISOString(),
        trigger_type: 'edit',
        cells_count: totalCells
      }
    };

    sendWebhook(payload);

    // Обновляем snapshot
    updateSnapshotAsync(sheetName);

  } catch (error) {
    Logger.log('ERROR in onSheetEdit: ' + error.toString());
  }
}

/**
 * INSTALLABLE TRIGGER #2: При структурных изменениях
 *
 * Обрабатывает:
 * - Вставку строк (INSERT_ROW)
 * - Удаление строк (REMOVE_ROW)
 * - Массовые изменения (EDIT)
 */
function onSheetChange(e) {
  try {
    if (!e) {
      Logger.log('WARNING: onSheetChange called without event object');
      return;
    }

    const changeType = e.changeType;
    Logger.log('Structure change detected: ' + changeType);

    // Обрабатываем все enabled листы
    const enabledSheets = getEnabledSheets();

    if (enabledSheets.length === 0) {
      Logger.log('WARNING: No enabled sheets in SHEETS_CONFIG');
      return;
    }

    Logger.log('Processing ' + enabledSheets.length + ' enabled sheets');

    // Для каждого enabled листа проверяем изменения
    enabledSheets.forEach(function(sheetName) {
      try {
        processSheetChanges(sheetName, changeType);
      } catch (error) {
        Logger.log('ERROR processing sheet "' + sheetName + '": ' + error.toString());
      }
    });

  } catch (error) {
    Logger.log('ERROR in onSheetChange: ' + error.toString());
  }
}

/**
 * Обработать изменения в конкретном листе
 */
function processSheetChanges(sheetName, changeType) {
  Logger.log('Processing changes for sheet: ' + sheetName);

  // Получаем текущий и сохраненный snapshots
  const newSnapshot = getTableSnapshot(sheetName);
  const oldSnapshot = loadSnapshot(sheetName);

  if (!oldSnapshot) {
    // Первый запуск для этого листа
    Logger.log('First run for "' + sheetName + '" - initializing snapshot');
    saveSnapshot(sheetName, newSnapshot);

    // Отправляем webhook для полной индексации листа
    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        edited_range: 'A1:K1000',  // Сигнал для полной индексации
        sheet_name: sheetName,
        user: Session.getActiveUser().getEmail(),
        timestamp: new Date().toISOString(),
        trigger_type: 'first_run_sheet',
        change_type: changeType
      }
    };
    sendWebhook(payload);
    return;
  }

  // Сравниваем snapshots
  const changes = compareSnapshots(oldSnapshot, newSnapshot);

  Logger.log('Changes in "' + sheetName + '":');
  Logger.log('  Added: ' + changes.added.length);
  Logger.log('  Modified: ' + changes.modified.length);
  Logger.log('  Deleted: ' + changes.deleted.length);

  // Для EDIT событий отправляем webhook только если есть структурные изменения
  if (changeType === 'EDIT' &&
      changes.deleted.length === 0 &&
      changes.added.length === 0) {
    Logger.log('EDIT event with no structural changes - skipping webhook');
    saveSnapshot(sheetName, newSnapshot);
    return;
  }

  // 1. Новые строки
  if (changes.added.length > 0) {
    const addedRange = rowsToA1Notation(changes.added);
    Logger.log('Added rows in "' + sheetName + '": ' + addedRange);

    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        edited_range: addedRange,
        sheet_name: sheetName,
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
    if (changes.modified.length > MAX_ROWS_FOR_SNAPSHOT_MODIFY) {
      Logger.log(
        'SKIPPING modified rows webhook for "' + sheetName + '": too many changes (' +
        changes.modified.length + ' > ' + MAX_ROWS_FOR_SNAPSHOT_MODIFY + ')'
      );
    } else {
      const modifiedRange = rowsToA1Notation(changes.modified);
      Logger.log('Modified rows in "' + sheetName + '": ' + modifiedRange);

      const payload = {
        event_type: 'spreadsheet_update',
        resource_id: WEBHOOK_CONFIG.spreadsheetId,
        metadata: {
          edited_range: modifiedRange,
          sheet_name: sheetName,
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
    const deletedRows = changes.deleted.map(c => c.row);
    const deletedIds = changes.deleted.map(c => c.id);

    Logger.log('Deleted rows in "' + sheetName + '": ' + JSON.stringify(deletedRows));

    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        deleted_rows: deletedRows,
        sheet_name: sheetName,
        user: Session.getActiveUser().getEmail(),
        timestamp: new Date().toISOString(),
        trigger_type: 'delete',
        change_type: changeType,
        rows_count: changes.deleted.length
      }
    };
    sendWebhook(payload);
  }

  // Сохраняем новый snapshot
  saveSnapshot(sheetName, newSnapshot);
  Logger.log('Snapshot updated for "' + sheetName + '"');
}

/**
 * Асинхронное обновление snapshot после edit
 */
function updateSnapshotAsync(sheetName) {
  try {
    const newSnapshot = getTableSnapshot(sheetName);
    saveSnapshot(sheetName, newSnapshot);
    Logger.log('Snapshot updated for "' + sheetName + '" after edit');
  } catch (error) {
    Logger.log('WARNING: Failed to update snapshot for "' + sheetName + '": ' + error.toString());
  }
}

// ==========================================================================
// 🌐 WEBHOOK SENDER
// ==========================================================================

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

// ==========================================================================
// 🧪 TESTING & UTILITY FUNCTIONS
// ==========================================================================

/**
 * Тест webhook отправки
 */
function testWebhook() {
  const payload = {
    event_type: 'spreadsheet_update',
    resource_id: WEBHOOK_CONFIG.spreadsheetId,
    metadata: {
      edited_range: 'A5:K5',
      sheet_name: 'Contract Registry 2025',  // Измените на любой enabled лист
      user: 'test@example.com',
      timestamp: new Date().toISOString(),
      trigger_type: 'test'
    }
  };

  Logger.log('Testing webhook...');
  Logger.log('Payload: ' + JSON.stringify(payload, null, 2));
  sendWebhook(payload);
}

/**
 * Инициализировать snapshots для ВСЕХ enabled листов
 *
 * ⚠️ ЗАПУСТИТЬ ОДИН РАЗ после установки скрипта!
 */
function initializeAllSnapshots() {
  Logger.log('Initializing snapshots for all enabled sheets...');

  const enabledSheets = getEnabledSheets();

  if (enabledSheets.length === 0) {
    Logger.log('ERROR: No enabled sheets in SHEETS_CONFIG!');
    return;
  }

  Logger.log('Found ' + enabledSheets.length + ' enabled sheets');

  enabledSheets.forEach(function(sheetName) {
    try {
      Logger.log('Processing: ' + sheetName);
      const snapshot = getTableSnapshot(sheetName);
      saveSnapshot(sheetName, snapshot);
      Logger.log('  ✅ Initialized with ' + snapshot.length + ' rows');
    } catch (error) {
      Logger.log('  ❌ ERROR: ' + error.toString());
    }
  });

  Logger.log('Snapshot initialization complete!');
  Logger.log('Now set up triggers and the system will track changes automatically');
}

/**
 * Показать статус всех enabled листов
 */
function showSheetsStatus() {
  Logger.log('========== SHEETS STATUS ==========');

  const enabledSheets = getEnabledSheets();
  Logger.log('Total enabled sheets: ' + enabledSheets.length);
  Logger.log('');

  enabledSheets.forEach(function(sheetName) {
    const config = getSheetConfig(sheetName);
    const snapshot = loadSnapshot(sheetName);

    Logger.log('Sheet: ' + sheetName);
    Logger.log('  Priority: ' + config.priority);
    Logger.log('  Incremental: ' + config.incremental_indexing);
    Logger.log('  Snapshot: ' + (snapshot ? snapshot.length + ' rows' : 'NOT INITIALIZED'));
    Logger.log('');
  });
}

/**
 * Сброс snapshot для конкретного листа
 */
function resetSheetSnapshot(sheetName) {
  const props = PropertiesService.getDocumentProperties();
  const key = getSnapshotKey(sheetName);
  props.deleteProperty(key);
  Logger.log('Snapshot reset for: ' + sheetName);
}

/**
 * Сброс ВСЕХ snapshots
 */
function resetAllSnapshots() {
  Logger.log('Resetting ALL snapshots...');

  const enabledSheets = getEnabledSheets();
  enabledSheets.forEach(function(sheetName) {
    resetSheetSnapshot(sheetName);
  });

  Logger.log('All snapshots reset. Run initializeAllSnapshots() to reinitialize.');
}

/**
 * Показать список всех листов в workbook и их статус
 */
function showAllSheetsInWorkbook() {
  Logger.log('========== ALL SHEETS IN WORKBOOK ==========');

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheets = ss.getSheets();

  Logger.log('Total sheets in workbook: ' + sheets.length);
  Logger.log('');

  sheets.forEach(function(sheet) {
    const name = sheet.getName();
    const config = getSheetConfig(name);
    const enabled = isSheetEnabled(name);

    Logger.log('Sheet: ' + name);
    Logger.log('  Configured: ' + (config ? 'YES' : 'NO'));
    Logger.log('  Enabled: ' + enabled);
    if (config) {
      Logger.log('  Priority: ' + config.priority);
      Logger.log('  Description: ' + config.description);
    }
    Logger.log('');
  });
}
