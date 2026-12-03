# PERSONAL KNOWLEDGE GRAPH

## Purpose

Build a traceable map of concepts and their relationships across the learner's subjects. The graph supports learning and review; it is not a diagnostic or treatment tool.

## Files

- `nodes.json`: concepts (nodes), including definitions, subject, learning status, and evidence.
- `relationships.json`: directed relationships (edges) between concepts.
- `index.html`: responsive, read-only browser viewer with search, filters, node details, relationship navigation, and evidence links.

## Data principles

1. Preserve all existing learning records. This folder is additive and does not replace any current file.
2. Every node and relationship must have a stable, unique ID.
3. Cite the learning record that supports each medical concept. Use repository paths and Issue numbers where available.
4. Distinguish a concept being discussed from the learner having mastered it. The initial status `introduced` means only that it appeared in a learning record.
5. Do not infer mastery, errors, or clinical competence from a single case.
6. Add uncertain or unverified relationships only after checking an appropriate source; mark them as needing verification.
7. Keep simulated cases clearly identified as educational examples, not real patient records.
8. Use UTF-8 JSON and validate JSON syntax before committing.

## Node fields

- `id`: stable identifier.
- `label`: Vietnamese display name.
- `subject`: subject area.
- `type`: concept, condition, investigation, threshold, or action.
- `summary`: concise educational description.
- `learning_status`: introduced, reviewing, or assessed.
- `evidence`: array of source records supporting the node.

## Relationship fields

- `id`: stable identifier.
- `source` and `target`: node IDs.
- `type`: relationship category (for example, mechanism, assessed_by, suggests, or management).
- `label`: readable relationship label.
- `evidence`: source records supporting the relationship.

## Initial scope

The first graph is seeded only from the educational ascites/SBP case recorded in Issue #12. It is intentionally small and will grow as new learning updates are recorded and reviewed.

## Viewer

Open `index.html` in a browser through GitHub Pages to use the read-only graph viewer. It loads `nodes.json` and `relationships.json` from the same folder. It includes search, type/status filters, node details, related concepts, and links to evidence files.

The viewer uses plain HTML, CSS, and JavaScript with no external libraries, API keys, analytics, or write permissions. It does not edit repository data.

## GitHub Pages deployment (least-privilege workflow)

The workflow `.github/workflows/knowledge-graph-pages.yml` deploys **only** the `03_KNOWLEDGE_GRAPH/` folder. It does not publish the rest of the repository. It runs when this folder or the workflow changes on `main`, and can also be started manually.

One-time setup on GitHub:

1. Open the repository on GitHub and tap **Settings**.
2. Open **Pages** under **Code and automation**.
3. Under **Build and deployment → Source**, choose **GitHub Actions** (not Deploy from a branch).
4. Save if GitHub shows a Save button.
5. Open the **Actions** tab and select **Deploy Knowledge Graph to GitHub Pages**.
6. If a run is not already in progress, use **Run workflow** on branch `main`.
7. Wait for the workflow to finish successfully. Open its deployment environment link, or visit `https://t7kpmjbbnp-byte.github.io/my-personal-learning-system/`.

The site root is the graph viewer because the workflow uploads only this folder. Its JSON data and viewer are deployed together. The viewer is read-only and requires no API key, external JavaScript library, analytics, or write permission.

**Privacy check:** GitHub Pages creates a published website. Confirm that the repository and the graph data are appropriate for public viewing before enabling it. The workflow deliberately excludes other repository folders, but the graph's own nodes, relationships, and evidence links will be visible to site visitors. Pages eligibility for private repositories depends on the current GitHub plan and organization settings.


## CLS Tiêu hóa curriculum expansion

- `cls_tieu_hoa_curriculum.json` stores the four-group curriculum outline for the 35-page CLS Tiêu hóa source.
- It is an additive, structured outline; the existing interactive case graph remains preserved.
- The curriculum metadata is aligned with `cls_tieu_hoa_source_audit.json`: all 35/35 original PDF pages received visual review on 2026-11-29. This confirms page-level visual coverage, not independent medical validation or redistribution permission.
- The next viewer phase is to render the curriculum hierarchy (subject → four groups → topics → subtopics) while retaining the existing case graph and evidence navigation.
- Do not mark topics as mastered based only on their presence in this outline.


## SÁCH TRỜI Universe ↔ Notion source-note integration

- `universe.html` now loads `cls_tieu_hoa_source_map.json` alongside the existing curriculum.
- The source map contains **37 source-backed Notion note records** (N01–N37), with stable note IDs, direct Notion URLs, PDF page locators, evidence type, and verification state.
- **32 notes** are mapped to the existing 17 CLS mother-planet topics; **5 group-summary notes** are attached at their existing parent learning branches. The current four visual learning branches are preserved; the source taxonomy's fifth group (G05, lab values/tumor markers) is nested within the existing function/lab branch.
- Selecting a mother planet shows its related Notion source notes. Opening a lesson satellite also shows the same traceable references and page locators.
- Lesson-level provenance is now curated separately: **32 of 37 notes** are mapped to **59 satellite-to-note links** using stable satellite IDs. A satellite shows only notes explicitly assigned to that lesson; group summaries remain at branch level, and an unmapped lesson is not given a misleading source link.
- Evidence coverage report: `cls_tieu_hoa_coverage.json` inventories all **57 satellites**. Current snapshot: **54/57** have direct note links, **3/57** need source review; all 37 notes remain `in_progress`. The satellite panel shows whether a direct note exists and its verification state. `no_direct_source` means no explicit mapping yet, not proof that the original document lacks content.
- The satellite-specific references are also included in the generated teaching prompt, so the prompt no longer passes every note from the parent planet to every lesson.
- The mapping does not create new mastery progress, overwrite existing local progress, or claim that opening a source equals learning it.
- All source notes remain marked **in progress / đang đối chiếu**. The links provide provenance, not independent medical validation.
- GitHub Pages workflow run [46114885820](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46114885820) completed successfully on 2026-11-28 after the Universe integration changes.


## Kiểm toán độ phủ nguồn theo từng trang – 28/11/2026

- Báo cáo máy đọc được: `cls_tieu_hoa_source_audit.json` (35 trang, mỗi trang có unit ID ổn định P001–P035).
- Đã đối chiếu chỉ mục theo trang với 37 ghi chú N01–N37, 4 ghi chú hình N33–N36, manifest nguồn và báo cáo 57 vệ tinh.
- Các trang nội dung chuyên môn 3–34 đều có ghi chú nguồn tương ứng. Trang 2 (mục tiêu học tập) chưa có bản ghi/đường liên kết riêng; trang 1 và 35 là trang phi nội dung học tập.
- 3 lỗ hổng hiện tại là **lỗ hổng ánh xạ vệ tinh**, không phải thiếu nội dung trong PDF: hai vệ tinh đường sinh thiết (PDF p.15) chưa được gắn N11; vệ tinh nhuộm Gram/cấy dịch báng (PDF p.20) chưa được gắn N17.
- Bốn trang hình chuyên môn p.4, p.6, p.7, p.10 có ghi chú hình N33–N36. Cần tiếp tục làm rõ caption/dấu hiệu hình và phân loại 38 vị trí ảnh (10 ảnh nhúng duy nhất, 28 vị trí lặp).
- Các cờ QA được giữ nguyên: lỗi OCR p.18 đã đối chiếu; câu ngưỡng prothrombin p.27 cần giảng viên xác minh; giá trị xét nghiệm p.25–34 chỉ được đối chiếu với slide, chưa thẩm định y khoa độc lập.
- Bộ trích xuất tự động nhận diện 0 bảng; không được diễn giải thành kết luận tài liệu không có bảng.
- Audit là kiểm tra độ phủ và truy xuất nguồn, không phải thẩm định chuyên môn hay xác nhận mastery.


## Cập nhật khắc phục audit – 28/11/2026

- Đã tạo ghi chú mục tiêu học tập N38 từ PDF trang 2 (ba mục tiêu: thăm dò hình thái, chức năng và nguyên nhân), giữ trạng thái `Đang đối chiếu`.
- Đã nối N11 vào đủ ba vệ tinh sinh thiết; N17 vào vệ tinh nhuộm Gram/nuôi cấy dịch báng.
- **Số liệu mới nhất thay thế snapshot cũ:** 57/57 vệ tinh có ít nhất một nguồn trực tiếp; 62 liên kết ghi chú–vệ tinh; 38 ghi chú nguồn N01–N38. Không thay đổi trạng thái kiểm chứng y khoa.
- Báo cáo audit JSON đã cập nhật: trang 2 có N38; các lỗ hổng mapping trang 15 và 20 đã đóng.
- Các ghi chú hình N33–N36 đã được rà soát nội dung mô tả hiện có; tiếp tục chuẩn hóa caption/đối tượng từng ảnh mà không suy diễn dấu hiệu ngoài slide.

## Independent galaxy data boundary — 2026-12-02

- `universe.html` remains the shared Universe Engine and 3D navigation layer.
- CLS mother-planet satellite definitions are stored in `cls_tieu_hoa_satellites.json` (17 topics); CLS provenance and coverage remain in `cls_tieu_hoa_source_map.json` and `cls_tieu_hoa_coverage.json` (57 satellites).
- Triệu chứng học tiêu hóa has its own `trieu_chung_tieu_hoa_curriculum.json` (8 mother topics, 24 satellites), `trieu_chung_tieu_hoa_source_map.json` (8 notes), and `trieu_chung_tieu_hoa_coverage.json` (24 satellites).
- Runtime catalog, source-map, and coverage lookups are keyed by galaxy ID. A fetch or validation failure in one galaxy is handled locally and must not prevent the other galaxy from loading.
- The existing runtime topic ID for “Đau bụng” is `trieuchung.symptoms.au-bung`; this matches the source map under the current `topicId()` normalization. No alias or learner-data migration is required.
- Existing saved lesson arrays are authoritative. Catalog loading does not replace a saved lesson or its progress/history.
- All eight symptom source notes remain `in_progress`. The 24/24 coverage result means a direct provenance note is mapped to each satellite; it is not medical validation or mastery.
- Contract tests: `node --test 03_KNOWLEDGE_GRAPH/tests/galaxy-data-isolation.test.mjs`. CI workflow: `.github/workflows/galaxy-data-validation.yml`.


## Symptom-galaxy source-link semantics — 2026-12-02

The eight symptom-galaxy source records (N01–N08) are logical sections of one Notion page, **“Chỉ mục tri thức theo trang – Triệu chứng học tiêu hóa”**; they are not eight separate Notion pages. The source map declares `note_link_mode: "shared_index"` and the index title explicitly. The Universe renderer deduplicates the shared destination and displays one truthful index link with the applicable page locators. Do not fabricate individual Notion URLs. The records remain `in_progress`; provenance links are not medical validation or learner mastery.
