/**
 * Google Apps Script for Contract RAG Bot
 *
 * This script sends webhook events to the bot when:
 * - Rows are added, edited, or deleted
 * - Columns are added or deleted
 * - New sheets are added
 *
 * SETUP INSTRUCTIONS:
 * 1. Open Google Sheets -> Extensions -> Apps Script
 * 2. Replace the content with this script
 * 3. Update WEBHOOK_URL with your server URL
 * 4. Update WEBHOOK_SECRET with your secret token
 * 5. Save and run setupTriggers() once to install triggers
 * 6. Authorize the script when prompted
 */

// ============================================================================
// CONFIGURATION - UPDATE THESE VALUES
// ============================================================================

const WEBHOOK_URL = 'https://YOUR_SERVER_URL/webhook';  // Your webhook endpoint
const WEBHOOK_SECRET = 'your-secret-token';  // Must match WEBHOOK_SECRET_TOKEN in bot config
const DEBOUNCE_SECONDS = 5;  // Minimum seconds between webhook calls per sheet

// ============================================================================
// TRIGGER SETUP - Run once to install triggers
// ============================================================================

/**
 * Install all necessary triggers.
 * Run this function ONCE after setting up the script.
 */
function setupTriggers() {
  // Remove existing triggers first
  removeTriggers();

  const ss = SpreadsheetApp.getActiveSpreadsheet();

  // Trigger for cell edits
  ScriptApp.newTrigger('onEditTrigger')
    .forSpreadsheet(ss)
    .onEdit()
    .create();

  // Trigger for structural changes (rows/columns/sheets)
  ScriptApp.newTrigger('onChangeTrigger')
    .forSpreadsheet(ss)
    .onChange()
    .create();

  Logger.log('Triggers installed successfully!');
  Logger.log('Edit trigger: onEditTrigger');
  Logger.log('Change trigger: onChangeTrigger');
}

/**
 * Remove all existing triggers for this script.
 */
function removeTriggers() {
  const triggers = ScriptApp.getProjectTriggers();
  for (const trigger of triggers) {
    ScriptApp.deleteTrigger(trigger);
  }
  Logger.log(`Removed ${triggers.length} existing triggers`);
}

// ============================================================================
// DEBOUNCE CACHE - Prevent duplicate webhook calls
// ============================================================================

const CACHE_KEY_PREFIX = 'webhook_debounce_';

/**
 * Check if we should skip this event due to debouncing.
 */
function shouldDebounce(sheetName) {
  const cache = CacheService.getScriptCache();
  const key = CACHE_KEY_PREFIX + sheetName;
  const lastCall = cache.get(key);

  if (lastCall) {
    return true;  // Skip - recent call exists
  }

  // Set cache to debounce future calls
  cache.put(key, Date.now().toString(), DEBOUNCE_SECONDS);
  return false;
}

// ============================================================================
// EVENT HANDLERS
// ============================================================================

/**
 * Handle cell edit events.
 * Triggered when user edits cell content.
 */
function onEditTrigger(e) {
  try {
    if (!e || !e.range) {
      Logger.log('Edit event without range, skipping');
      return;
    }

    const sheet = e.range.getSheet();
    const sheetName = sheet.getName();

    // Skip if debounced
    if (shouldDebounce(sheetName)) {
      Logger.log(`Debounced edit event for sheet: ${sheetName}`);
      return;
    }

    const range = e.range;
    const editedRange = range.getA1Notation();

    // Get edited row numbers
    const startRow = range.getRow();
    const numRows = range.getNumRows();
    const editedRows = [];
    for (let i = 0; i < numRows; i++) {
      editedRows.push(startRow + i);
    }

    Logger.log(`Edit detected in ${sheetName}: ${editedRange} (rows: ${editedRows.join(', ')})`);

    sendWebhook({
      event_type: 'spreadsheet_update',
      resource_id: SpreadsheetApp.getActiveSpreadsheet().getId(),
      metadata: {
        sheet_name: sheetName,
        edited_range: editedRange,
        edited_rows: editedRows,
        change_type: 'row_edit',
        user: Session.getActiveUser().getEmail(),
        timestamp: new Date().toISOString()
      }
    });

  } catch (error) {
    Logger.log(`Error in onEditTrigger: ${error}`);
  }
}

/**
 * Handle structural change events.
 * Triggered when rows/columns/sheets are added or removed.
 */
function onChangeTrigger(e) {
  try {
    if (!e) {
      Logger.log('Change event without data, skipping');
      return;
    }

    const changeType = e.changeType;
    Logger.log(`Change event detected: ${changeType}`);

    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const activeSheet = ss.getActiveSheet();
    const sheetName = activeSheet ? activeSheet.getName() : null;

    let webhookChangeType = null;
    let metadata = {
      user: Session.getActiveUser().getEmail(),
      timestamp: new Date().toISOString()
    };

    switch (changeType) {
      case 'INSERT_ROW':
        webhookChangeType = 'row_added';
        metadata.sheet_name = sheetName;
        // Try to get the inserted row range
        const selection = ss.getSelection();
        if (selection) {
          const range = selection.getActiveRange();
          if (range) {
            metadata.edited_range = range.getA1Notation();
            metadata.edited_rows = [range.getRow()];
          }
        }
        break;

      case 'REMOVE_ROW':
        webhookChangeType = 'row_deleted';
        metadata.sheet_name = sheetName;
        // Note: We can't easily get which rows were deleted
        // The bot should trigger full reindex for this sheet
        break;

      case 'INSERT_COLUMN':
        webhookChangeType = 'column_added';
        metadata.sheet_name = sheetName;
        break;

      case 'REMOVE_COLUMN':
        webhookChangeType = 'column_deleted';
        metadata.sheet_name = sheetName;
        break;

      case 'INSERT_GRID':
        // New sheet added
        webhookChangeType = 'sheet_added';
        // Get the newly added sheet (usually the active one after insertion)
        metadata.sheet_name = sheetName;
        break;

      case 'REMOVE_GRID':
        // Sheet deleted
        webhookChangeType = 'sheet_deleted';
        metadata.sheet_name = sheetName;
        break;

      case 'FORMAT':
      case 'OTHER':
        // Ignore formatting changes
        Logger.log(`Ignoring change type: ${changeType}`);
        return;

      default:
        Logger.log(`Unknown change type: ${changeType}`);
        return;
    }

    if (!webhookChangeType) {
      return;
    }

    // Skip debounce for structural changes - they're important
    metadata.change_type = webhookChangeType;

    Logger.log(`Sending webhook for ${webhookChangeType} in sheet: ${sheetName}`);

    sendWebhook({
      event_type: 'spreadsheet_update',
      resource_id: ss.getId(),
      metadata: metadata
    });

  } catch (error) {
    Logger.log(`Error in onChangeTrigger: ${error}`);
  }
}

// ============================================================================
// ROW DELETION TRACKING (Enhanced)
// ============================================================================

/**
 * Track row deletions more precisely.
 * Call this BEFORE deleting rows to capture which rows will be deleted.
 *
 * Usage: Select rows to delete, run trackDeletion(), then delete rows.
 */
function trackDeletion() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = ss.getActiveSheet();
  const selection = ss.getSelection();

  if (!selection) {
    SpreadsheetApp.getUi().alert('Please select the rows you want to delete first.');
    return;
  }

  const range = selection.getActiveRange();
  if (!range) {
    SpreadsheetApp.getUi().alert('No range selected.');
    return;
  }

  const startRow = range.getRow();
  const numRows = range.getNumRows();
  const deletedRows = [];

  for (let i = 0; i < numRows; i++) {
    deletedRows.push(startRow + i);
  }

  Logger.log(`Tracking deletion of rows: ${deletedRows.join(', ')} in sheet: ${sheet.getName()}`);

  // Send webhook with deleted rows info
  sendWebhook({
    event_type: 'spreadsheet_update',
    resource_id: ss.getId(),
    metadata: {
      sheet_name: sheet.getName(),
      deleted_rows: deletedRows,
      change_type: 'row_deleted',
      user: Session.getActiveUser().getEmail(),
      timestamp: new Date().toISOString()
    }
  });

  SpreadsheetApp.getUi().alert(
    `Tracked deletion of ${deletedRows.length} rows.\n` +
    `Now you can delete the selected rows.\n` +
    `The bot will soft-delete these records.`
  );
}

/**
 * Add custom menu for manual operations.
 */
function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu('RAG Bot')
    .addItem('Track Row Deletion', 'trackDeletion')
    .addItem('Force Full Reindex', 'forceFullReindex')
    .addItem('Test Webhook Connection', 'testWebhook')
    .addSeparator()
    .addItem('Setup Triggers', 'setupTriggers')
    .addItem('Remove Triggers', 'removeTriggers')
    .addToUi();
}

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================

/**
 * Send webhook to the bot server.
 */
function sendWebhook(payload) {
  try {
    const options = {
      method: 'POST',
      contentType: 'application/json',
      headers: {
        'X-Webhook-Secret': WEBHOOK_SECRET
      },
      payload: JSON.stringify(payload),
      muteHttpExceptions: true
    };

    Logger.log(`Sending webhook: ${JSON.stringify(payload)}`);

    const response = UrlFetchApp.fetch(WEBHOOK_URL, options);
    const responseCode = response.getResponseCode();
    const responseText = response.getContentText();

    if (responseCode === 200) {
      Logger.log(`Webhook sent successfully: ${responseText}`);
    } else {
      Logger.log(`Webhook failed with code ${responseCode}: ${responseText}`);
    }

    return {
      success: responseCode === 200,
      code: responseCode,
      response: responseText
    };

  } catch (error) {
    Logger.log(`Error sending webhook: ${error}`);
    return {
      success: false,
      error: error.toString()
    };
  }
}

/**
 * Test webhook connection.
 */
function testWebhook() {
  const result = sendWebhook({
    event_type: 'test',
    resource_id: SpreadsheetApp.getActiveSpreadsheet().getId(),
    metadata: {
      test: true,
      timestamp: new Date().toISOString()
    }
  });

  if (result.success) {
    SpreadsheetApp.getUi().alert('Webhook connection successful!\n\nResponse: ' + result.response);
  } else {
    SpreadsheetApp.getUi().alert('Webhook connection FAILED!\n\nError: ' + (result.error || `HTTP ${result.code}: ${result.response}`));
  }
}

/**
 * Force full reindex of all sheets.
 */
function forceFullReindex() {
  const ui = SpreadsheetApp.getUi();
  const response = ui.alert(
    'Force Full Reindex',
    'This will trigger a full reindex of all enabled sheets. Continue?',
    ui.ButtonSet.YES_NO
  );

  if (response !== ui.Button.YES) {
    return;
  }

  const result = sendWebhook({
    event_type: 'spreadsheet_update',
    resource_id: SpreadsheetApp.getActiveSpreadsheet().getId(),
    metadata: {
      force_full_reindex: true,
      change_type: 'manual_reindex',
      user: Session.getActiveUser().getEmail(),
      timestamp: new Date().toISOString()
    }
  });

  if (result.success) {
    ui.alert('Full reindex triggered successfully!');
  } else {
    ui.alert('Failed to trigger reindex: ' + (result.error || result.response));
  }
}

/**
 * Get all sheet names in the spreadsheet.
 */
function getAllSheetNames() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheets = ss.getSheets();
  return sheets.map(sheet => sheet.getName());
}

/**
 * Log current trigger configuration.
 */
function logTriggers() {
  const triggers = ScriptApp.getProjectTriggers();
  Logger.log(`Current triggers (${triggers.length}):`);
  for (const trigger of triggers) {
    Logger.log(`  - ${trigger.getHandlerFunction()} (${trigger.getEventType()})`);
  }
}
