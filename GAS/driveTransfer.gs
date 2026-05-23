// ==========================================
// 設定・定数
// ==========================================
const SHEET_SETTING = 'Setting';
const SHEET_MAPPING = 'Mapping'; // 移行結果一覧
const SHEET_LOG = 'Log';         // 実行ログ

// ==========================================
// 実行用関数
// ==========================================

/**
 * 【フェーズ1】フォルダ構造の複製・マッピング作成
 */
function runPhase1_Structure() {
  executePhase1();
}

/**
 * 【フェーズ2】ファイルのコピー実行・ツリー整形
 */
function runPhase2_CopyFiles() {
  executePhase2();
}

// ==========================================
// 共通: ログ書き込み
// ==========================================
function writeLog(message, ssInstance = null) {
  const ss = ssInstance || SpreadsheetApp.getActiveSpreadsheet();
  let sheetLog = ss.getSheetByName(SHEET_LOG);
  if (!sheetLog) {
    sheetLog = ss.insertSheet(SHEET_LOG);
    sheetLog.appendRow(['Timestamp', 'Message']);
    sheetLog.setColumnWidth(1, 150);
    sheetLog.setColumnWidth(2, 500);
  }
  
  const timestamp = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'yyyy/MM/dd HH:mm:ss');
  sheetLog.appendRow([timestamp, message]);
  console.log(message);
}

// ==========================================
// フェーズ1: フォルダ構造複製
// ==========================================
function executePhase1() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const props = PropertiesService.getScriptProperties();
  const state = props.getProperty('P1_STATE');
  
  let sheetMap = ss.getSheetByName(SHEET_MAPPING);
  let queue = [];

  if (!state) {
    writeLog('【フェーズ1】開始: フォルダ構造複製', ss);
    
    if (sheetMap) sheetMap.clear();
    else sheetMap = ss.insertSheet(SHEET_MAPPING);
    
    sheetMap.appendRow(['Folder', 'File', 'SourceID', 'DestID', 'SortKey']);
    sheetMap.setColumnWidth(1, 300); 
    sheetMap.setColumnWidth(2, 200); 
    sheetMap.setColumnWidth(5, 50);

    const sheetSet = ss.getSheetByName(SHEET_SETTING);
    if (!sheetSet) {
      writeLog('[エラー] Settingシートがありません', ss);
      return 'ERROR';
    }
    const sourceRootId = sheetSet.getRange('B1').getValue();
    const destParentId = sheetSet.getRange('B2').getValue();

    let sourceRoot;
    try {
      sourceRoot = Drive.Files.get(sourceRootId, { supportsAllDrives: true });
    } catch(e) {
      writeLog(`[エラー] 取得元フォルダが見つかりません: ${e.message}`, ss);
      return 'ERROR';
    }
    
    let newRoot;
    try {
      newRoot = Drive.Files.insert({
        title: sourceRoot.title,
        parents: [{id: destParentId}],
        mimeType: 'application/vnd.google-apps.folder'
      }, null, { supportsAllDrives: true });
    } catch(e) {
      writeLog(`[エラー] 移行先親フォルダ作成失敗: ${e.message}`, ss);
      return 'ERROR';
    }

    const rootPath = sourceRoot.title;
    sheetMap.appendRow([rootPath, '', sourceRootId, newRoot.id, rootPath]);
    writeLog(`ルート作成: ${sourceRoot.title}`, ss);

    queue = [{
      sourceId: sourceRootId,
      destId: newRoot.id,
      path: rootPath
    }];
    
  } else {
    writeLog('【フェーズ1】再開 (バックグラウンド実行中)', ss);
    queue = JSON.parse(props.getProperty('P1_QUEUE'));
    if (!sheetMap) sheetMap = ss.insertSheet(SHEET_MAPPING);
  }

  const startTime = new Date().getTime();
  let buffer = [];

  try {
    while (queue.length > 0) {
      if (new Date().getTime() - startTime > 4.5 * 60 * 1000) {
        savePhase1State(queue, buffer, sheetMap, ss);
        return 'CONTINUING';
      }

      const current = queue.shift();
      const currentSourceId = current.sourceId;
      const currentDestId = current.destId;
      const currentPath = current.path;

      let pageToken = null;
      
      do {
        if (new Date().getTime() - startTime > 4.5 * 60 * 1000) {
          queue.unshift(current); 
          savePhase1State(queue, buffer, sheetMap, ss);
          return 'CONTINUING';
        }

        const result = Drive.Files.list({
          q: `'${currentSourceId}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false`,
          fields: 'items(id, title), nextPageToken',
          pageToken: pageToken,
          maxResults: 100,
          supportsAllDrives: true,
          includeItemsFromAllDrives: true
        });

        const items = result.items;
        
        if (items && items.length > 0) {
          for (let i = 0; i < items.length; i++) {
            const folder = items[i];

            if (new Date().getTime() - startTime > 4.5 * 60 * 1000) {
              writeLog(`[中断] フォルダ「${currentPath}」内で中断。次回再開します。`, ss);
              queue.unshift(current);
              savePhase1State(queue, buffer, sheetMap, ss);
              return 'CONTINUING';
            }

            try {
              const existingFolders = Drive.Files.list({
                q: `'${currentDestId}' in parents and title = '${folder.title.replace(/'/g, "\\'")}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false`,
                fields: 'items(id)',
                maxResults: 1,
                supportsAllDrives: true,
                includeItemsFromAllDrives: true
              });

              let targetNewFolderId;
              if (existingFolders.items && existingFolders.items.length > 0) {
                targetNewFolderId = existingFolders.items[0].id;
              } else {
                const newFolder = Drive.Files.insert({
                  title: folder.title,
                  parents: [{id: currentDestId}],
                  mimeType: 'application/vnd.google-apps.folder'
                }, null, { supportsAllDrives: true });
                targetNewFolderId = newFolder.id;
              }

              const myPath = currentPath + ' / ' + folder.title;
              buffer.push([myPath, '', folder.id, targetNewFolderId, myPath]);
              
              queue.push({
                sourceId: folder.id,
                destId: targetNewFolderId,
                path: myPath
              });

            } catch(e) {
              writeLog(`[エラー] フォルダ処理失敗: ${folder.title} - ${e.message}`, ss);
            }
          }
        }
        pageToken = result.nextPageToken;
      } while (pageToken);

      if (buffer.length > 200) {
        sheetMap.getRange(sheetMap.getLastRow() + 1, 1, buffer.length, 5).setValues(buffer);
        buffer = [];
      }
    }

    if (buffer.length > 0) {
      sheetMap.getRange(sheetMap.getLastRow() + 1, 1, buffer.length, 5).setValues(buffer);
    }
    
    props.deleteProperty('P1_STATE');
    props.deleteProperty('P1_QUEUE');
    deleteTriggers('runPhase1_Structure');
    
    writeLog('【フェーズ1完了】フォルダ構造複製完了。', ss);
    return 'COMPLETED';

  } catch (e) {
    writeLog(`[致命的エラー] フェーズ1: ${e.toString()}`, ss);
    return 'ERROR';
  }
}

function savePhase1State(queue, buffer, sheetMap, ss) {
  const props = PropertiesService.getScriptProperties();
  if (buffer.length > 0) {
    sheetMap.getRange(sheetMap.getLastRow() + 1, 1, buffer.length, 5).setValues(buffer);
  }
  props.setProperty('P1_QUEUE', JSON.stringify(queue));
  props.setProperty('P1_STATE', 'RUNNING');
  setTrigger('runPhase1_Structure');
  writeLog(`[中断保存] フェーズ1: 残りキュー数 ${queue.length}`, ss);
}

// ==========================================
// フェーズ2: ファイルコピー（ショートカット対応版）
// ==========================================
function executePhase2() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const props = PropertiesService.getScriptProperties();
  const sheetMap = ss.getSheetByName(SHEET_MAPPING);
  
  if (!sheetMap) {
    writeLog('[エラー] Mappingシートが見つかりません', ss);
    return;
  }

  let currentRowIndex = parseInt(props.getProperty('P2_ROW_INDEX')) || 1; 
  let filePageToken = props.getProperty('P2_PAGE_TOKEN');

  if (currentRowIndex === 1 && !filePageToken) {
    writeLog('【フェーズ2】開始: ファイルコピー', ss);
  } else {
    writeLog(`【フェーズ2】再開: ${currentRowIndex}行目から`, ss);
  }

  const allData = sheetMap.getDataRange().getValues(); 
  const startTime = new Date().getTime();
  let outputBuffer = []; 

  try {
    for (let i = currentRowIndex; i < allData.length; i++) {
      const row = allData[i];
      const folderPath = row[0];   
      const fileName = row[1];     
      const sourceFolderId = row[2]; 
      const destFolderId = row[3];   
      
      if (fileName !== '' || !sourceFolderId) continue;

      do {
        if (new Date().getTime() - startTime > 4.5 * 60 * 1000) {
          savePhase2State(i, filePageToken, outputBuffer, sheetMap, ss);
          return;
        }

        let result = null;
        try {
          result = Drive.Files.list({
            q: `'${sourceFolderId}' in parents and mimeType != 'application/vnd.google-apps.folder' and trashed = false`,
            fields: 'items(id, title, mimeType, shortcutDetails), nextPageToken',
            pageToken: filePageToken || null,
            maxResults: 100, 
            supportsAllDrives: true,
            includeItemsFromAllDrives: true
          });
        } catch (e) {
          writeLog(`[エラー] リスト取得失敗(行${i}): ${e.message}`, ss);
          filePageToken = null;
          break;
        }

        const files = result.items;
        if (files && files.length > 0) {
          for (const file of files) {
            if (new Date().getTime() - startTime > 4.8 * 60 * 1000) break; 

            try {
              let targetFileId = file.id;
              let finalTitle = file.title;

              // ★ショートカットを実体としてコピーするロジック
              if (file.mimeType === 'application/vnd.google-apps.shortcut') {
                if (file.shortcutDetails && file.shortcutDetails.targetId) {
                  targetFileId = file.shortcutDetails.targetId;
                }
              }

              const newFile = Drive.Files.copy({
                title: finalTitle,
                parents: [{id: destFolderId}]
              }, targetFileId, { supportsAllDrives: true });

              const sortKey = folderPath + ' / ' + finalTitle;
              outputBuffer.push([folderPath, finalTitle, file.id, newFile.id, sortKey]);

            } catch (copyError) {
              writeLog(`[コピー失敗] ${file.title}: ${copyError.message}`, ss);
            }
          }
        }
        filePageToken = result.nextPageToken;

      } while (filePageToken);

      filePageToken = null; 

      if (outputBuffer.length > 200) {
        sheetMap.getRange(sheetMap.getLastRow() + 1, 1, outputBuffer.length, 5).setValues(outputBuffer);
        outputBuffer = [];
      }
    }

    if (outputBuffer.length > 0) {
      sheetMap.getRange(sheetMap.getLastRow() + 1, 1, outputBuffer.length, 5).setValues(outputBuffer);
    }

    props.deleteProperty('P2_ROW_INDEX');
    props.deleteProperty('P2_PAGE_TOKEN');
    deleteTriggers('runPhase2_CopyFiles');
    
    writeLog('【フェーズ2完了】コピー完了。整形処理を実行します...', ss);
    finalizeSheet(sheetMap);
    writeLog('【全工程完了】ツリー整形完了。', ss);

  } catch (e) {
    writeLog(`[致命的エラー] フェーズ2: ${e.toString()}`, ss);
  }
}

function savePhase2State(rowIndex, pageToken, buffer, sheet, ss) {
  if (buffer.length > 0) {
    sheet.getRange(sheet.getLastRow() + 1, 1, buffer.length, 5).setValues(buffer);
  }
  const props = PropertiesService.getScriptProperties();
  props.setProperty('P2_ROW_INDEX', rowIndex.toString());
  if (pageToken) props.setProperty('P2_PAGE_TOKEN', pageToken);
  else props.deleteProperty('P2_PAGE_TOKEN');
  
  writeLog(`【中断】フェーズ2: ${rowIndex}行目進行中 - 次回自動再開`, ss);
  setTrigger('runPhase2_CopyFiles');
}

function finalizeSheet(sheet) {
  const lastRow = sheet.getLastRow();
  if (lastRow < 2) return;
  const range = sheet.getRange(2, 1, lastRow - 1, 5);
  range.sort({column: 5, ascending: true});
  const dataRange = sheet.getRange(2, 1, lastRow - 1, 1); 
  const values = dataRange.getValues();
  let previousVal = "";
  for (let i = 0; i < values.length; i++) {
    const currentVal = values[i][0];
    if (currentVal === previousVal && currentVal !== "") {
      values[i][0] = ""; 
    } else {
      previousVal = currentVal; 
    }
  }
  dataRange.setValues(values);
}

function setTrigger(funcName) {
  deleteTriggers(funcName);
  ScriptApp.newTrigger(funcName).timeBased().after(1 * 60 * 1000).create();
}

function deleteTriggers(funcName) {
  const triggers = ScriptApp.getProjectTriggers();
  triggers.forEach(t => {
    if (t.getHandlerFunction() === funcName) ScriptApp.deleteTrigger(t);
  });
}

function resetAll() {
  const props = PropertiesService.getScriptProperties();
  props.deleteAllProperties();
  deleteTriggers('runPhase1_Structure');
  deleteTriggers('runPhase2_CopyFiles');
  console.log("状態を完全にリセットしました。");
}