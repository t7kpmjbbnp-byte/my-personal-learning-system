# SÁCH TRỜI Glass Universe — V1 design

Task-ID: ST-PWA-V1-001 | Tracking: #340 | Base: main at 7be5bb12a7a1529c896395edfe39dd0b49bdef52
Accountable assignee: @t7kpmjbbnp-byte | Head: feat/sach-troi-pwa-v1

## Intent
One installable, Vietnamese, iPhone-first home screen for the existing personal learning system. Make it easier to resume studying than to navigate separate dashboards. Owner approved the V1 branch approach; no changes to live service or existing data.

## Approaches
- Native SwiftUI / Flutter package: better native integration but requires Apple signing/distribution or periodic reinstall. Rejected for cost and maintenance.
- Separate hosted web app: duplicates hosting and can split state. Rejected.
- Add a small progressive web app under existing GitHub Pages deployment: selected. Existing site root and links unchanged; existing authentication and tools retain their behavior. No new server or dependency.

## User experience
Entry `03_KNOWLEDGE_GRAPH/app/index.html`, deployed as `/my-personal-learning-system/app/` only after approved merge. Four fixed-bottom navigation destinations: Hôm nay, Học liệu, Học tập, Tiến độ. Hôm nay emphasizes a single real next action: open the existing learning lobby. Học liệu routes to existing source intake and library; Học tập routes to the existing Universe through the login lobby and has an AI trợ giảng action opening ChatGPT; Tiến độ routes to the existing learning lobby and explains that no counts are yet read directly. AI is a clearly labeled handoff, not an embedded chat or paid API. A distinct "Mở ChatGPT" action is available from home/study; no fake AI responses, progress values, deck or due counts. Provide browser back/forward via hash routes with safe default for unknown routes. All main actions use native anchors/buttons.

## Design system
Midnight navy, gold/moonlight accent, original subtle celestial accents, readable translucent panels, system type, mobile safe areas. Use lightweight CSS opacity/transform transitions, one restrained glass layer and CSS fallback when backdrop-filter unavailable; no constant 3D render or new runtime library. Respect prefers-reduced-motion. No decorative videos or autoplay. Verify 390 and 428 CSS pixel viewports, controls 44×44 CSS px minimum and no horizontal overflow; verify desktop too.

## Integration and privacy
Existing index.html owner login remains unchanged, reached via ../index.html. Existing source-intake.html may be opened by relative link; no secrets or private uploads in shell. Generic external ChatGPT and Library links explicitly open the existing service with its own login, no embedded MCP. Do not add private URLs/content to public GitHub. The static shell is public; protected records remain behind current service authorization. No reading or writing progress, no fake data and no new datastore in V1. No modifications to auth, Worker, production data, other dashboards, deployment workflow, or source maps.

## PWA
Manifest relative start_url ./index.html, scope ./, display standalone, background/theme #081426, 192 and 512 PNG app icons and apple-touch-icon. Service worker registered only in app folder. Precache a fixed allowlist of shell HTML/CSS/JS/manifest/icons, no API, external URL, learning material, token, session or responses from existing tools; no interception outside app scope. Use named versioned shell cache, delete only own stale shell caches, provide offline explanation (external tools require network). Install via Safari share > Add to Home Screen. Device/browser differences and storage isolation must be checked on real iPhone before claiming installation or seamless login.

## Acceptance
- No paid service or extra hosting; no edits outside scoped files.
- Four tabs, history, unknown hash fallback, correct tool links and AI handoff visible.
- Manifest references actual icon files and valid relative scope/start URL; service-worker offline reload works after first successful load. No authenticated content or cross-origin cache.
- Navigation targets >=44 CSS px, no viewport overflow at 390/428, ordinary desktop layout, reduced-motion preference honored.
- Automated browser output and screenshots verified; report WebKit emulation honestly; physical iPhone test is separate.
- Submit feature branch PR for independent review; owner decides merge/deploy. Never merge or deploy automatically.
