/**
 * Google Apps Script для Contract RAG Bot - UNIVERSAL VERSION V4
 *
 * 🚀 UNIVERSAL MULTI-SHEET SUPPORT - АВТОМАТИЧЕСКОЕ ОБНАРУЖЕНИЕ
 *
 * Ключевые улучшения V4:
 * ✅ Работает с ЛЮБЫМИ листами автоматически (не нужно настраивать список)
 * ✅ Backend сам решает, какие листы индексировать (enabled/disabled)
 * ✅ Минимальная конфигурация - только URL и токен
 * ✅ Автоматическое обнаружение новых листов
 * ✅ Per-sheet snapshot для точного отслеживания изменений
 * ✅ Умная фильтрация системных листов
 *
 * Принцип работы:
 * 1. Apps Script отправляет webhook для ВСЕХ листов (кроме системных)
 * 2. Backend проверяет, enabled ли лист в конфигурации
 * 3. Если лист новый → auto-discovery → админ может включить через /enable_sheet
 * 4. Если лист disabled → webhook игнорируется
 * 5. Если лист enabled → инкрементальная индексация
 */

// ==========================================================================
// ⚙️ КОНФИГУРАЦИЯ - ОБНОВИТЕ ПЕРЕД ИСПОЛЬЗОВАНИЕМ!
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
// 🔧 НАСТРОЙКИ ОПТИМИЗАЦИИ
// ==========================================================================

// Лимит ячеек для onSheetEdit (больше - игнорируем и ждем onSheetChange)
const MAX_CELLS_FOR_EDIT_TRIGGER = 10;

// Лимит строк для snapshot-based modified events
const MAX_ROWS_FOR_SNAPSHOT_MODIFY = 20;

// Ключ для хранения snapshot в PropertiesService (per-sheet)
const SNAPSHOT_KEY_PREFIX = 'table_snapshot_v4_';

// ==========================================================================
// 📋 ФИЛЬТРАЦИЯ СИСТЕМНЫХ ЛИСТОВ
// ==========================================================================

/**
 * Системные листы, которые НЕ нужно отслеживать
 * (можно расширить этот список по необходимости)
 */
const SYSTEM_SHEET_PATTERNS = [
  /^_.*$/,              // Листы начинающиеся с "_" (например, _archive)
  /^temp.*$/i,          // Листы "temp", "Temp", "TEMP"
  /^test.*$/i,          // Листы "test", "Test", "TEST"
  /^backup.*$/i,        // Листы "backup", "Backup"
  /^черновик.*$/i,      // Листы "Черновик", "черновик"
  /^draft.*$/i          // Листы "draft", "Draft"
];

/**
 * Проверить, является ли лист системным (не нужно отслеживать)
 */
function isSystemSheet(sheetName) {
  // Проверяем по паттернам
  for (let i = 0; i < SYSTEM_SHEET_PATTERNS.length; i++) {
    if (SYSTEM_SHEET_PATTERNS[i].test(sheetName)) {
      return true;
    }
  }
  return false;
}

// ==========================================================================
// 📚 HELPER FUNCTIONS
// ==========================================================================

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

/**
 * Получить все листы в workbook (кроме системных)
 */
function getAllWorksheets() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheets = ss.getSheets();

  // Фильтруем системные листы
  return sheets.filter(function(sheet) {
    const name = sheet.getName();
    return !isSystemSheet(name);
  });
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
    // Получаем первые 20 столбцов (достаточно для большинства листов)
    const range = sheet.getRange(row, 1, 1, 20);
    const values = range.getValues()[0];

    // Проверяем, что строка не пустая
    const hasData = values.some(function(cell) {
      return cell !== null && cell !== '';
    });

    if (hasData) {
      // Уникальный ID строки = первая ячейка (обычно название организации)
      const rowId = String(values[0]).trim();

      if (!rowId) {
        // Пропускаем строки без ID в первой ячейке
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
  try {
    const props = PropertiesService.getDocumentProperties();
    const key = getSnapshotKey(sheetName);
    props.setProperty(key, JSON.stringify(snapshot));
  } catch (e) {
    Logger.log('WARNING: Failed to save snapshot for ' + sheetName + ': ' + e);
  }
}

/**
 * Загрузить сохраненный снимок листа
 */
function loadSnapshot(sheetName) {
  try {
    const props = PropertiesService.getDocumentProperties();
    const key = getSnapshotKey(sheetName);
    const snapshotJson = props.getProperty(key);

    if (!snapshotJson) {
      return null;
    }

    return JSON.parse(snapshotJson);
  } catch (e) {
    Logger.log('WARNING: Failed to load snapshot for ' + sheetName + ': ' + e);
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
    oldSnapshot.forEach(function(item) {
      oldMap[item.id] = {row: item.row, hash: item.hash};
    });
  }

  newSnapshot.forEach(function(item) {
    newMap[item.id] = {row: item.row, hash: item.hash};
  });

  // Новые и измененные строки
  newSnapshot.forEach(function(item) {
    const oldItem = oldMap[item.id];
    if (!oldItem) {
      changes.added.push({row: item.row, id: item.id});
    } else if (oldItem.hash !== item.hash) {
      changes.modified.push({row: item.row, id: item.id});
    }
  });

  // Удаленные строки
  if (oldSnapshot) {
    oldSnapshot.forEach(function(item) {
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

  const sorted = rowObjects.slice().sort(function(a, b) {
    return a.row - b.row;
  });

  const ranges = sorted.map(function(obj) {
    return 'A' + obj.row + ':Z' + obj.row;  // A:Z для поддержки до 26 столбцов
  });

  return ranges.join(', ');
}

// ==========================================================================
// 📋 UI MENU (для удобного управления)
// ==========================================================================

/**
 * INSTALLABLE TRIGGER: Создание меню при открытии таблицы
 *
 * Имя функции НЕ должно быть "onOpen" (зарезервировано для Simple Trigger)
 * Используйте это имя при создании Installable Trigger "On open"
 */
function createSnapshotMenu() {
  const ui = SpreadsheetApp.getUi();

  ui.createMenu('📊 Snapshot Management')
    .addItem('📸 Capture All Snapshots', 'initializeAllSnapshots')
    .addItem('🔄 Reset All Snapshots', 'resetAllSnapshots')
    .addItem('📋 View Snapshots', 'showSnapshotsSidebar')
    .addItem('🗑️ Clear All Snapshots', 'clearAllSnapshotsConfirm')
    .addToUi();
}

/**
 * Показать боковую панель со статусом snapshots
 */
function showSnapshotsSidebar() {
  const html = createSnapshotStatusHTML();
  const htmlOutput = HtmlService.createHtmlOutput(html)
    .setTitle('Snapshot Status')
    .setWidth(300);

  SpreadsheetApp.getUi().showSidebar(htmlOutput);
}

/**
 * Создать HTML со статусом всех snapshots
 */
function createSnapshotStatusHTML() {
  const allSheets = getAllWorksheets();

  let html = '<style>' +
    'body { font-family: Arial, sans-serif; padding: 10px; }' +
    '.sheet-item { margin-bottom: 15px; padding: 10px; border-left: 3px solid #4285f4; background: #f8f9fa; }' +
    '.sheet-name { font-weight: bold; margin-bottom: 5px; }' +
    '.sheet-info { font-size: 12px; color: #666; }' +
    '.no-snapshot { color: #ea4335; }' +
    '</style>';

  html += '<h3>📊 SNAPSHOT STATUS</h3>';

  if (allSheets.length === 0) {
    html += '<p>No sheets found</p>';
    return html;
  }

  allSheets.forEach(function(sheet) {
    const sheetName = sheet.getName();
    const snapshot = loadSnapshot(sheetName);

    html += '<div class="sheet-item">';
    html += '<div class="sheet-name">' + sheetName + '</div>';

    if (snapshot) {
      html += '<div class="sheet-info">';
      html += 'Last Snapshot: ' + new Date().toLocaleString() + '<br>';
      html += 'Rows: ' + snapshot.length;
      html += '</div>';
    } else {
      html += '<div class="sheet-info no-snapshot">No snapshot</div>';
    }

    html += '</div>';
  });

  return html;
}

/**
 * Подтверждение перед очисткой всех snapshots
 */
function clearAllSnapshotsConfirm() {
  const ui = SpreadsheetApp.getUi();
  const response = ui.alert(
    'Clear All Snapshots?',
    'This will delete all saved snapshots. Are you sure?',
    ui.ButtonSet.YES_NO
  );

  if (response == ui.Button.YES) {
    resetAllSnapshots();
    ui.alert('All snapshots cleared successfully!');
  }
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

    // ✅ Проверка: не системный ли лист?
    if (isSystemSheet(sheetName)) {
      Logger.log('Ignored: system sheet "' + sheetName + '"');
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

    // ✅ Отправляем webhook для ЛЮБОГО листа
    // Backend сам решит, обрабатывать или нет
    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        edited_range: editedRange,
        sheet_name: sheetName,  // ✅ КРИТИЧНО для routing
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

    // ✅ Обрабатываем ВСЕ листы (кроме системных)
    const allSheets = getAllWorksheets();

    if (allSheets.length === 0) {
      Logger.log('WARNING: No sheets to process');
      return;
    }

    Logger.log('Processing ' + allSheets.length + ' sheets');

    // Для каждого листа проверяем изменения
    allSheets.forEach(function(sheet) {
      try {
        const sheetName = sheet.getName();
        processSheetChanges(sheetName, changeType);
      } catch (error) {
        Logger.log('ERROR processing sheet "' + sheet.getName() + '": ' + error.toString());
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

    // Отправляем webhook для авто-обнаружения листа
    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: WEBHOOK_CONFIG.spreadsheetId,
      metadata: {
        edited_range: 'A1:Z1000',  // Сигнал для полной индексации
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
    const deletedRows = changes.deleted.map(function(c) { return c.row; });
    const deletedIds = changes.deleted.map(function(c) { return c.id; });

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
      sheet_name: 'Contract Registry 2025',  // Измените на любой существующий лист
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
 * Инициализировать snapshots для ВСЕХ листов (кроме системных)
 *
 * ⚠️ ЗАПУСТИТЬ ОДИН РАЗ после установки скрипта!
 */
function initializeAllSnapshots() {
  Logger.log('========================================');
  Logger.log('Initializing snapshots for ALL sheets...');
  Logger.log('========================================');

  const allSheets = getAllWorksheets();

  if (allSheets.length === 0) {
    Logger.log('ERROR: No sheets found in workbook!');
    return;
  }

  Logger.log('Found ' + allSheets.length + ' sheets (excluding system sheets)');
  Logger.log('');

  allSheets.forEach(function(sheet) {
    try {
      const sheetName = sheet.getName();
      Logger.log('Processing: ' + sheetName);

      const snapshot = getTableSnapshot(sheetName);
      saveSnapshot(sheetName, snapshot);

      Logger.log('  ✅ Initialized with ' + snapshot.length + ' rows');
    } catch (error) {
      Logger.log('  ❌ ERROR: ' + error.toString());
    }
  });

  Logger.log('');
  Logger.log('========================================');
  Logger.log('Snapshot initialization complete!');
  Logger.log('Now set up triggers and the system will track changes automatically');
  Logger.log('========================================');
}

/**
 * Показать все листы в workbook и их статус
 */
function showAllSheets() {
  Logger.log('========================================');
  Logger.log('ALL SHEETS IN WORKBOOK');
  Logger.log('========================================');

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const allSheets = ss.getSheets();

  Logger.log('Total sheets: ' + allSheets.length);
  Logger.log('');

  const tracked = [];
  const system = [];

  allSheets.forEach(function(sheet) {
    const name = sheet.getName();
    const snapshot = loadSnapshot(name);

    if (isSystemSheet(name)) {
      system.push({
        name: name,
        status: 'SYSTEM (ignored)'
      });
    } else {
      tracked.push({
        name: name,
        snapshot: snapshot ? snapshot.length + ' rows' : 'NOT INITIALIZED',
        status: 'TRACKED'
      });
    }
  });

  Logger.log('📊 TRACKED SHEETS (' + tracked.length + '):');
  Logger.log('');
  tracked.forEach(function(item) {
    Logger.log('  • ' + item.name);
    Logger.log('    Snapshot: ' + item.snapshot);
  });

  if (system.length > 0) {
    Logger.log('');
    Logger.log('🔒 SYSTEM SHEETS (ignored, ' + system.length + '):');
    Logger.log('');
    system.forEach(function(item) {
      Logger.log('  • ' + item.name + ' - ' + item.status);
    });
  }

  Logger.log('');
  Logger.log('========================================');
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

  const allSheets = getAllWorksheets();
  allSheets.forEach(function(sheet) {
    const sheetName = sheet.getName();
    resetSheetSnapshot(sheetName);
  });

  Logger.log('All snapshots reset. Run initializeAllSnapshots() to reinitialize.');
}

/**
 * Тест фильтрации системных листов
 */
function testSystemSheetFilter() {
  Logger.log('Testing system sheet filter...');
  Logger.log('');

  const testNames = [
    'Contract Registry 2025',      // ✅ должен tracked
    'NDA',                 // ✅ должен tracked
    '_archive',            // ❌ должен ignored
    'temp_backup',         // ❌ должен ignored
    'Test sheet',          // ❌ должен ignored
    'черновик 2025',       // ❌ должен ignored
    'Draft contracts',     // ❌ должен ignored
    'Проекты'              // ✅ должен tracked
  ];

  testNames.forEach(function(name) {
    const isSystem = isSystemSheet(name);
    const status = isSystem ? '❌ IGNORED (system)' : '✅ TRACKED';
    Logger.log(name + ' → ' + status);
  });
}
