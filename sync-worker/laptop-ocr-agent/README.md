# SÁCH TRỜI — Windows local OCR agent

This agent runs OCR on the owner's Windows laptop using **Tesseract locally**. It polls the private intake queue, downloads a source only while holding its five-minute lease, verifies SHA-256, performs OCR, and submits a page-ordered report for owner review on iPhone.

## Safety boundaries

- No paid API, hosted OCR, telemetry, auto-publication, or learning-progress writes.
- The owner bearer token is read only from the local environment variable \`SACH_TROI_OWNER_TOKEN\`; it is never written to disk or logged.
- Source files are processed in a temporary directory and removed when the job finishes or errors.
- The agent does not approve OCR reports. The owner reviews the report in the iPhone intake page.
- It refuses to submit if the lease is lost, the source hash differs, page count differs, or report limits are exceeded.
- The Worker currently supports 25 MiB source files, 1–50 pages and a 2 MiB OCR JSON report. If OCR output exceeds the report limit, reduce scan resolution upstream or split the source into smaller uploads; do not silently truncate.
- OCR text is an extraction aid, not verified medical content. Diagrams, tables, handwriting, formulas and numeric values require human review.
- This agent is not yet connected to a deployed Worker until the account setup and deployment gates below are completed.

## Windows prerequisites (free)

1. Install Python 3.10 or newer.
2. Install Tesseract OCR for Windows and its Vietnamese \`vie.traineddata\` language file (English is optional but recommended).
3. Install Poppler for Windows and add its \`Library/bin\` directory to PATH (provides \`pdfinfo.exe\` and \`pdftoppm.exe\`).
4. For HEIC photos only, install ImageMagick with HEIC/HEIF delegate support. JPEG and PNG work without it.
5. Open PowerShell in this folder. No Python packages are required; the agent uses only the standard library.

Check tools:

\`\`\`powershell
python --version
tesseract --list-langs
pdfinfo -v
pdftoppm -v
\`\`\`

The language list must include \`vie\`. If not, install the Vietnamese traineddata before processing.

## Configure the owner token locally

Sign in to SÁCH TRỜI on the laptop and use the existing session. The browser stores the session in its own profile; the agent needs the same bearer value supplied locally as an environment variable. Do not send the token in ChatGPT, email, screenshots, GitHub issues, or source code.

For the current PowerShell window only:

\`\`\`powershell
$env:SACH_TROI_OWNER_TOKEN = "PASTE_TOKEN_LOCALLY_FROM_YOUR_OWN_SESSION"
\`\`\`

The app does not currently expose a safe token-export UI. Do not attempt to extract it by sending browser storage or secrets to another person. A future local pairing flow should provide this securely; until then, do not run the agent if you cannot obtain the token safely from your own device.

Optional executable overrides:

\`\`\`powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$env:PDFINFO_CMD = "C:\tools\poppler\Library\bin\pdfinfo.exe"
$env:PDFTOPPM_CMD = "C:\tools\poppler\Library\bin\pdftoppm.exe"
$env:MAGICK_CMD = "C:\Program Files\ImageMagick-7.1.1-Q16-HDRI\magick.exe"
\`\`\`

## Run

Process at most one queued job:

\`\`\`powershell
python .\agent.py --once
\`\`\`

Poll continuously:

\`\`\`powershell
python .\agent.py
\`\`\`

Stop with Ctrl+C. Keep the laptop awake and connected while processing. The agent renews its five-minute lease every 60 seconds.

## Processing contract

- Claims \`GET /v1/intake/jobs\`.
- Downloads \`GET /v1/intake/jobs/{id}/source?leaseId=...\` and verifies both response hash header and actual SHA-256.
- PDF: checks page count using Poppler, renders each page at 300 DPI, and OCRs in numeric page order.
- JPEG/PNG: OCRs the single image. HEIC: converts locally with ImageMagick, then OCRs.
- Uses Tesseract language \`vie+eng\` by default; override with \`--language vie\` if English data is unavailable.
- Sends schemaVersion, source hash, engine/version, language, render DPI, creation timestamp and ordered page text to \`POST /v1/intake/jobs/{id}/result\`.
- Does not write Notion, Topic State, Event Log, question bank, mastery, forgetting count or learning history.

## Validation

Run the dependency-free unit tests:

\`\`\`powershell
python -m unittest -v
\`\`\`

The tests use synthetic bytes only and do not connect to the Worker or access personal source files.

## Release gates still outside this agent

- The private Cloudflare R2 bucket and Durable Object binding must be provisioned after checking current costs/quotas and retention policy.
- The Worker must be deployed manually after review; this agent does not deploy anything.
- A safe local token-pairing UX is still needed; do not paste the owner token into chat.
- End-to-end test with a synthetic Vietnamese PDF/image, confirm the report appears on iPhone, then manually review OCR before any future content-import feature.
