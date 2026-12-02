# SÁCH TRỜI — OCR to Notion human-review intake

## Scope and safety boundary

This uploader accepts **one explicitly selected, final OCR report** (.txt) from the local
results directory. It does not consume region fragments, images, source PDFs, or the
intermediate work directory. A region_*.txt file is an OCR shard and is rejected even
if copied into results; assemble the complete document and review it against the original
before intake.

The local uploader creates a child page in the Notion OCR review queue only after the
single-file selection and quality gate pass. This is an intake action, not approval to use
the content as medical knowledge. It never indexes/publishes knowledge or changes learner
progress.

## Quality gate

The structural triage returns one of these statuses:

| Status | Meaning | Intake behavior |
|---|---|---|
| EMPTY | No extracted text | Blocked |
| TEST_DATA | Known SÁCH TRỜI watcher test marker | Blocked |
| CORRUPT_NOISY | Replacement/control characters, repeated noise, or very low alphanumeric content | Blocked |
| REVIEW | Short text or suspected mojibake/encoding issue | May enter the human-review queue; never approved |
| READY_FOR_HUMAN_REVIEW | Basic structural checks passed | May enter the human-review queue; never approved |

READY_FOR_HUMAN_REVIEW is deliberately not called APPROVED. OCR can be fluent and still
be factually wrong. The original image/PDF must be checked before a human changes the content's
review decision to APPROVED. Medical correctness and usage rights are separate checks.

The gate detects obvious UTF-8 replacement characters and common mojibake markers, but it
cannot repair OCR text or prove that Vietnamese words, numbers, answer options, tables, or
clinical statements were recognized correctly. It is a triage filter, not an OCR confidence
model.

## Directory roles on Windows

- Final reports consumed by this uploader:
  C:\SACH_TROI_OCR_AUTO\results
- Intermediate OCR regions and working files:
  C:\SACH_TROI_OCR_AUTO\work
- Upload checkpoint / audit state:
  C:\SACH_TROI_OCR_AUTO\work\notion_upload_state.json

The checkpoint is not expected to exist before the first successful Notion upload.
A dry run does not create it. The state file is written only after the Notion page has been
read back and its content matches the expected text.

## One-time Windows setup

Run from PowerShell in the repository checkout:

    Set-ExecutionPolicy -Scope Process Bypass
    .\05_OPEN_SOURCE_LAB\windows\Set-NotionCredential.ps1

The token is entered as a secure string and exported with Windows DPAPI through Export-Clixml.
It can be decrypted only by the same Windows account on the same machine. Do not put the
credential file in Dropbox, Git, a shared folder, or a support message.

## Preview first

Select exactly one final report:

    .\05_OPEN_SOURCE_LAB\windows\Run-OcrNotionUploader.ps1 -FileName "final-report.txt" -DryRun

Dry run never contacts Notion and never writes the upload checkpoint. It reports blocked
fixtures and quality-gate findings. It does not prove OCR accuracy.

## Upload to the human-review queue

After inspecting the preview and the original source:

    .\05_OPEN_SOURCE_LAB\windows\Run-OcrNotionUploader.ps1 -FileName "final-report.txt"

Each accepted report becomes one child page under “SÁCH TRỜI — Hàng đợi OCR cần kiểm tra”.
The page is explicitly marked PENDING_HUMAN. Review the original image/PDF alongside OCR,
verify source and usage rights, correct errors, and only then decide whether content may be
curated into a knowledge source.

## State, idempotency, and recovery

- State schema v2 records UPLOADED, quality status, Notion page ID, timestamp, SHA-256,
  source filename, quality reasons, and pending human approval.
- Existing v1 uploaded checkpoints are read and migrated in memory; the original file is
  not rewritten merely by reading it.
- SHA-256 of report name and bytes is the local idempotency key.
- Before creating a Notion page, the uploader searches the queue for the digest in existing
  child-page titles. It then reads the page back before advancing the local checkpoint.
- Transient Notion/network failures retry with bounded backoff. Authentication, permission,
  validation, or read-back failures stop without recording success.
- Back up the checkpoint before any manual repair. Never delete or hand-edit it without
  inspecting the Notion queue and the existing file first.

This is a cautious at-least-once network boundary, not a mathematical exactly-once guarantee.
If Notion creates a page but the response is lost, retry first searches by SHA-256. Do not
remove or merge pages automatically.

## Related pipelines and limitations

- dropbox_source_watcher.py is metadata-only; it lists Dropbox revisions and registers
  source metadata. It does not run OCR.
- dropbox_exam_ocr_bridge.py is a separate private Dropbox-to-Dropbox Docling/Tesseract
  image OCR bridge. Its outputs are not automatically the local final reports consumed by
  this Notion uploader.
- Quality checks are structural only. They cannot establish OCR accuracy, clinical correctness,
  source authenticity, copyright, or usage rights.
- No bulk upload is enabled. No scheduled uploader task is installed by this change.
- Do not upload intermediate region_*.txt shards as separate Notion documents.
- The workflow never updates Topic State/Event Log, indexes/publishes questions, or deploys
  the Cloudflare Worker.
