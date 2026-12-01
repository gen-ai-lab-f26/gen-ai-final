# TEST_LOG.md: baseline, checks, testers, fixes

Log as you go. A check you ran beats a check you planned. Never invent a result, a tester or a quote, and label anything simulated or synthetic.

## 1. Baseline

*The easy option your product has to beat: doing it by hand, or pasting it into a plain AI chat.*

- **Baseline we used:**
- **Model or tool:**

## 2. Checks (at least five, one meant to break it)

| # | Check | Input | Baseline result | Our result | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | Meant to break it: | | | | |

## 3. Outside testers (2–3, no coaching)

*People outside your team. Hand it over, stay quiet, and write down what happens.*

| Tester (role, not name) | Date | What they tried | Where they got stuck | What we changed |
| --- | --- | --- | --- | --- |
| | | | | |
| | | | | |
| | | | | |

## 4. One real failure, and the fix

- **What broke:**
- **How we found it:**
- **What we changed:**
- **How we checked the fix:**

## 5. Known limits

*What it still can't do, or does badly. Say it before someone else finds it.*

## Implementation checks

- **Phase A, step 1:** Python's built-in `HTMLParser` verified the page structure and local CSS/JS references; passed.
- **Phase A, step 1:** Static state checks verified 16 unique dancers, two formations, and 32 normalized position entries; passed.
- **JavaScript runtime check:** Not run because Node.js is unavailable in this environment (`node: command not found`). Browser verification remains pending.
- **Phase A, step 2:** Python static checks verified accessible canvas markup, both labels, 1 ft/5 ft grid loops, centered 28 px crosshair, palette variables, `theme-color` sync, and no hard-coded UI colors outside the CSS variables; passed.
- **Phase A, step 2:** Local HTTP smoke check returned 200 for the page, `app.js`, and `styles.css`; passed. JavaScript syntax and visual browser checks remain pending because no JavaScript runtime or browser check was available.
- **Phase A, step 3:** Python static checks verified pointer capture and lifecycle handlers, 40 px minimum dancer targets, clamping, roster limits and formation synchronization, rename, six CSS-variable swatches, and responsive touch styles; passed.
- **Phase A, step 3:** Local HTTP smoke check returned 200 for the page, `app.js`, and `styles.css`; passed. Interactive JavaScript and browser checks remain pending because no JavaScript runtime or browser is available here.
- **Phase A, step 4:** Python static checks verified circular dots sized within a grid cell, labels below dots, 1 ft grid snapping across both formations, six named colors, grey numbered additions, and collapsible responsive controls; passed.
- **Phase A, step 4:** Local HTTP smoke check returned 200 for the page, `app.js`, and `styles.css`; passed. Interactive JavaScript and visual browser checks remain pending because no JavaScript runtime or browser is available here.
- **Phase A, step 5:** Python static checks verified formation strip actions, start times 4 seconds apart, ease-in-out requestAnimationFrame playback, editing locks, JSON shape/position validation, and responsive controls; passed.
- **Phase A, step 5:** Local HTTP smoke check returned 200 for the page, `app.js`, and `styles.css`; passed. Interactive playback and JSON file checks remain pending because no JavaScript runtime or browser is available here.
- **Phase A, step 6:** Static integration checks verified the Blockr title, nine CSS-variable dancer colors, workspace name/autosave and New show wiring, valid HTML IDs, and formation/timeline order; passed.
- **Phase A, step 6:** `osascript -l JavaScript` parsed `app.js` with JavaScriptCore; passed. `git diff --check` passed.
- **Phase A, step 6:** Local HTTP smoke check returned 200 for `/`, `/app.js`, and `/styles.css`; passed. Browser layout, touch, autosave restoration, and confirmation interactions remain to be checked on iPad/browser.
- **Formation timing update:** JavaScriptCore syntax and behavior checks verified the 4-second hold, 0.5-second interpolation, custom timing reflow, instant transitions, legacy JSON defaults, and rejection of invalid hold durations; passed.
- **Formation/layout update:** Static checks verified duration controls, collapsible panel layout wiring, formation renaming without a pencil action, numbered new dancer names, unique HTML IDs, and local asset references; passed.
- **Formation/layout update:** Local HTTP smoke check returned 200 for `/`, `/app.js`, and `/styles.css`; passed. Visual layout and touch interaction remain to be checked in a browser/iPad.
- **Responsive layout update:** JavaScriptCore syntax, static markup/CSS checks for the header, two-column/stacked layout, stage sizing, sidebar controls, chip scrolling, and CSS-variable colors passed; local HTTP smoke check and `git diff --check` passed. Visual browser/iPad checks remain pending.
- **Phase B geometry:** JavaScriptCore checks verified DOM-free geometry functions, stage clamping, feet-based spacing distances, and spacing/sprint pair counts for 1–30 dancers; passed. The `runGeometryTest()` console fixture returned the expected three flagged spacing/sprint issues.
- **Phase B geometry:** Static integration checks verified editable thresholds, issue-list wiring, canvas highlighting, and refresh calls for drags, roster/settings changes, and imports; local HTTP smoke check and `git diff --check` passed. Interactive browser checks remain pending.
- **Speed-based travel guardrail:** JavaScriptCore syntax and geometry checks passed for 1–30 dancers, feet-based distance/speed conversion, minimum-duration math, strict threshold equality, zero/missing transition times, and a zero-speed limit.
- **Speed-based travel guardrail:** JavaScriptCore exercised `validateLoadedState` and verified legacy `maxSprintFt` data defaults to 6 ft/s, omitted transition times default to 2 seconds, and explicit `maxSpeedFtPerSec` is preserved. Static checks covered grouped issue rendering and summary/message wiring. Local HTTP returned 200 for `/`, `/app.js`, `/geometry.js`, and `/styles.css`; visual and interaction checks remain pending in a browser.
- **Geometry-checks UI redesign:** JavaScriptCore syntax and synthetic-DOM checks verified selected-formation filtering, selected-scoped summary counts, show-all grouping, row focus, and quick-time action. A JavaScriptCore action check verified duration updates, timeline reflow, autosave/UI refresh, and cleared highlights.
- **Geometry-checks UI redesign:** Static HTML/CSS checks verified responsive timing controls, CSS-variable status colors, whole-column scrolling without nested issue scrolling/clipping, stage indicators, and formation badges. Local HTTP returned 200 for `/`, `/app.js`, `/geometry.js`, and `/styles.css`; visual browser checks remain pending.
- **AI edit and warning toggle:** Six Python backend unit tests and Python compilation passed. JavaScriptCore syntax and preview lifecycle checks passed for clamping, unknown dancer filtering, proposal geometry, reject-without-change, accept, and undo.
- **AI edit and warning toggle:** Local HTTP smoke checks returned 200 for static assets and 503 for `/api/edit` with no API key; `.env` ignore and variable-only `.env.example` checks passed. `git diff --check` passed. No live model call was made; browser verification remains pending.
