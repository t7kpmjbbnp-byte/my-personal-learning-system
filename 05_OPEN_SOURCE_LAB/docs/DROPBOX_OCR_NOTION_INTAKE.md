# SÁCH TRỜI — Dropbox OCR to Notion review queue

## Implemented in this branch
- The existing Windows watcher continues to create local OCR text reports.
- The uploader scans those .txt reports and creates one child page per report under the Notion OCR review queue.
- SHA-256 of report name and bytes is the idempotency key. The local checkpoint advances only after Notion returns a page ID.
- Transient Notion/network failures retry with bounded backoff. Authentication, permission and validation failures stop without advancing the checkpoint.
- A conservative structural screen routes short, corrupt or repetitive text to manual_review_required; otherwise it is ready_for_human_review.
- Neither status means medically verified. The pipeline never publishes knowledge or changes learner progress.

## One-time Windows setup
Run from PowerShell in the repository checkout:

    Set-ExecutionPolicy -Scope Process Bypass
    .\05_OPEN_SOURCE_LAB\windows\Set-NotionCredential.ps1

The token is entered as a secure string and exported with Windows DPAPI through Export-Clixml. It can be decrypted only by the same Windows account on the same machine. Do not put the credential file in Dropbox, Git, a shared folder, or a support message.

## Preview first
    .\05_OPEN_SOURCE_LAB\windows\Run-OcrNotionUploader.ps1 -DryRun

Dry run never contacts Notion and never writes the upload checkpoint.

## Upload
After inspecting the preview:

    .\05_OPEN_SOURCE_LAB\windows\Run-OcrNotionUploader.ps1

Open the Notion page “SÁCH TRỜI — Hàng đợi OCR cần kiểm tra”. Each report becomes a child page. Review the original image/PDF alongside OCR, verify source and usage rights, correct errors, and only then decide whether content may be curated into a knowledge source.

## Checkpoint and recovery
- Checkpoint: C:\SACH_TROI_OCR_AUTO\work\notion_upload_state.json
- Results: C:\SACH_TROI_OCR_AUTO\results
- If a run fails before Notion returns a page ID, it does not record success; retry after fixing the cause.
- If Notion created a page but the response was lost, retry may create a duplicate. Compare the SHA-256 in Notion with the local report before removing or merging anything. This is an at-least-once network boundary, not exactly-once delivery.
- Back up the checkpoint before any repair.

## Not yet automated / limitations
- The current watcher monitors its configured JPG folder; this uploader consumes .txt reports only.
- It does not yet match OCR reports to Dropbox file ID/revision or verify the original is still present.
- It does not download PDFs or other file types, OCR them, or attach source files to Notion.
- Quality checks are structural only; they cannot establish OCR accuracy, clinical correctness, source authenticity, copyright or usage rights.
- No scheduled uploader task is installed by this change. First validate manual preview and upload on the Windows laptop; schedule only after a successful end-to-end test.
