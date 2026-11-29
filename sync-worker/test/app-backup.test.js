import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const app = await readFile(
  new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url),
  "utf8"
);

test("Cloud sync verifies its local recovery copy before continuing", () => {
  const backupStart = app.indexOf("function backupLocalStateForSync(){");
  const backupEnd = app.indexOf("\nfunction downloadProgressBackup(requireConfirmation=false){", backupStart);
  assert.ok(backupStart >= 0 && backupEnd > backupStart);
  const backup = app.slice(backupStart, backupEnd);
  assert.match(backup, /localStorage\.setItem\(BACKUP_PREFIX\+"1",serialized\)/);
  assert.match(backup, /localStorage\.getItem\(BACKUP_PREFIX\+"1"\)!==serialized/);
  assert.match(backup, /throw new Error/);
});

test("Cloud sync invokes the JSON download directly and aborts if it throws", () => {
  const syncStart = app.indexOf("async function syncCloudProgress(){");
  const syncEnd = app.indexOf("\nlet syncAccessToken", syncStart);
  assert.ok(syncStart >= 0 && syncEnd > syncStart);
  const sync = app.slice(syncStart, syncEnd);
  assert.match(sync, /backupLocalStateForSync\(\);\s*downloadProgressBackup\(true\);/);
  assert.doesNotMatch(sync, /\$\("export"\)\.click\(\)/);

  const exportStart = app.indexOf('$("export").addEventListener("click",()=>{');
  const exportEnd = app.indexOf('$("import").addEventListener("click"', exportStart);
  assert.ok(exportStart >= 0 && exportEnd > exportStart);
  const listener = app.slice(exportStart, exportEnd);
  assert.match(listener, /try\{downloadProgressBackup\(\)\}/);
  assert.match(listener, /catch\(err\)/);
});

test("JSON backup helper reports download creation failures to its caller", () => {
  const start = app.indexOf("function downloadProgressBackup(requireConfirmation=false){");
  const end = app.indexOf("\nasync function syncCloudProgress(){", start);
  assert.ok(start >= 0 && end > start);
  const helper = app.slice(start, end);
  assert.match(helper, /new Blob\(/);
  assert.match(helper, /URL\.createObjectURL\(blob\)/);
  assert.match(helper, /a\.click\(\)/);
  assert.match(helper, /requireConfirmation&&!confirm\\(/);
  assert.match(helper, /Chưa xác nhận có tệp JSON trong mục Tải xuống/);
  assert.match(helper, /Đã gửi yêu cầu tải xuống JSON/);
  assert.match(helper, /throw new Error\("Không thể tạo tệp sao lưu JSON:/);
  assert.match(helper, /URL\.revokeObjectURL\(url\)/);
});
