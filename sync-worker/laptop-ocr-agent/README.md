# SÁCH TRỜI — Windows local OCR agent

This worker reuses the repository's existing **04_SOURCE_ENGINE/reader.py** and **05_OPEN_SOURCE_LAB/scripts/source_engine_review_bridge.py**. It does not create a second OCR/parser pipeline. It polls the private intake queue, downloads a source only while holding its five-minute lease, verifies SHA-256, runs the local Source Engine, and submits ordered page text plus provenance metadata for owner review on iPhone.

## Safety boundaries

- No paid API, hosted OCR, telemetry, auto-publication, or learning-progress writes.
- The agent reads its bearer credential only from local environment variable \`SACH_TROI_AGENT_TOKEN\`; it never writes or logs the token.
- Source files and temporary extraction artifacts are kept in a temporary directory and removed when the job finishes or errors.
- The agent does not approve OCR reports. The owner reviews the report in the iPhone intake page.
- It refuses to submit if the lease is lost, the downloaded source hash differs, the page count differs, source-unit provenance is inconsistent, or report limits are exceeded.
- The Worker currently accepts 25 MiB source files, 1–50 pages and a 2 MiB OCR JSON report. It refuses to truncate oversized results.
- Source Engine keeps text, tables, figures and page locators separate. Figures/tables are flagged for visual review; their content is not silently inferred.
- OCR is an extraction aid, not verified medical content. Terminology, numbers, tables, diagrams, handwriting and clinical correctness require human review.
- This agent is not connected to a deployed Worker until the account setup and deployment gates below are completed.

## Windows prerequisites (free)

1. Install Python 3.11 or newer.
2. Install Tesseract OCR for Windows and its Vietnamese \`vie.traineddata\` language file. English is recommended.
3. Open PowerShell at the repository root and install the existing Source Engine dependencies:

\`\`\`powershell
py -m pip install -r 04_SOURCE_ENGINE/requirements.txt
py -m pip install -r 04_SOURCE_ENGINE/requirements-ocr.txt
\`\`\`

4. Confirm Tesseract is available on PATH and includes Vietnamese:

\`\`\`powershell
python --version
tesseract --list-langs
\`\`\`

The language list must include \`vie\`. PDF parsing/rendering is handled by the existing PyMuPDF Source Engine; Poppler is not required. For HEIC photos only, install ImageMagick with HEIC/HEIF delegate support and add \`magick.exe\` to PATH. JPEG and PNG work without ImageMagick.

## Credential pairing

The worker requires a **scoped local agent credential**. The iPhone intake page now has a one-time scoped pairing flow in PR #191. It becomes usable only after PR #191 is merged, the Worker is manually deployed, and the private R2 bucket is configured. Do not copy browser storage, paste owner sessions into ChatGPT, or put any token in source code. Until those release gates are complete, do not run the polling agent against production.

When pairing is available, the credential will be stored only in the current PowerShell process as \`SACH_TROI_OWNER_TOKEN\`. It will not be saved to a file.

## Run

After account setup and secure pairing:

\`\`\`powershell
$env:SACH_TROI_OWNER_TOKEN = "SCOPED_AGENT_TOKEN_FROM_IPHONE_PAIRING"
python .\sync-worker\laptop-ocr-agent\agent.py --once
\`\`\`

Poll continuously:

\`\`\`powershell
python .\sync-worker\laptop-ocr-agent\agent.py
\`\`\`

Stop with Ctrl+C. Keep the laptop awake and connected while processing. The agent renews its five-minute lease every 60 seconds.

Optional executable override:

\`\`\`powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$env:MAGICK_CMD = "C:\Program Files\ImageMagick-7.1.1-Q16-HDRI\magick.exe"
\`\`\`

## Processing contract

- Claims \`GET /v1/intake/jobs\`.
- Downloads \`GET /v1/intake/jobs/{id}/source?leaseId=...\` and verifies both response hash header and actual SHA-256.
- PDF/JPEG/PNG are passed through the existing Source Engine. HEIC is converted locally to PNG first; the original transport hash is retained separately.
- Source Engine outputs manifest, page-ordered JSONL units and coverage report in a temporary directory.
- The existing OCR Review Bridge validates source IDs, source-version hashes, unique unit IDs and evidence locators. Non-text units remain flagged for human visual review.
- Sends ordered page text and Source Engine provenance to \`POST /v1/intake/jobs/{id}/result\`.
- Does not write Notion, Topic State, Event Log, question bank, mastery, forgetting count or learning history.

## Validation

Dependency-free contract tests:

\`\`\`powershell
python -m unittest discover -s sync-worker/laptop-ocr-agent -v
\`\`\`

Existing Source Engine tests:

\`\`\`powershell
python -m unittest discover -s 04_SOURCE_ENGINE -v
\`\`\`

Tests use synthetic data only and do not connect to the Worker or access personal source files.

## Release gates still outside this agent

- The private Cloudflare R2 bucket and Durable Object binding must be provisioned after checking current costs/quotas and retention policy.
- The Worker must be deployed manually after review; this agent does not deploy anything.
- A safe one-time scoped credential-pairing UI and Worker authorization path must be implemented before the agent can run.
- End-to-end test with a synthetic Vietnamese PDF/image, confirm the report appears on iPhone, then manually review OCR before any future content-import feature.
