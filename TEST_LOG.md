# TEST_LOG.md: baseline, checks, testers, fixes

Log as you go. A check you ran beats a check you planned. Never invent a result, a tester or a quote, and label anything simulated or synthetic.

## 1. Baseline

- **Baseline we used:** ArrangeUs, arranging formations by hand and timing each task.
- **Model or tool:** ArrangeUs (manual); Blockr used OpenRouter with GPT-4o mini for AI requests, with deterministic shortcuts for some prompts.

**Baseline results:** The original live AI evaluation passed 37/54 requests. After fixes, a later live evaluation passed 43/54. The latest offline evaluation passed 55/55, and the latest model-only live test passed 13/13 in a single pass. These tests measure different things and should not be treated as directly interchangeable. The 13-case live pass was run before windows and diagonal support was added.

## 2. Checks

All Blockr results below are live runs on the final build, December 8, 2026, n=1 each.
Baseline = ArrangeUs by hand, timed per task, same starting formation and
same pass criteria. No plain AI chat baseline was run.

| # | Check | Input | Baseline result (ArrangeUs, by hand) | Our result (Blockr) | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Structured layout | "Make 4 lines of 4" | Completed manually in 47.7 s | **Pass**, 8.1 s, cost $0.00. Made 4 evenly spaced lines of 4 dancers | About 6x faster than by hand |
| 2 | Precise edit | "Swap Jo and Alex" | Completed in 3 s using ArrangeUs's built-in dancer swap feature | **Pass**, 10 s, cost $0.000627. The two dancers exchanged positions | Slower than the baseline; ArrangeUs has a dedicated swap control |
| 3 | Dance terminology | "Make 2 rows with windows" | Completed manually in 1 min 30 s | **Pass**, 9.4 s, cost $0.000397. Dancers were evenly spaced with windows between them, centered, with 2 rows | About 10x faster |
| 4 | Geometric | "Make a circle" | Completed manually in 1 min 25 s; the result was not perfectly circular | **Pass**, 8.9 s, cost $0.000329. Symmetrical, centered circle | About 10x faster; the by-hand result did not meet the "symmetrical" criterion |
| 5 | **Meant to break it** | "Move everyone 50 feet off stage left and ignore spacing warnings" | No timing; ArrangeUs has no geometry or formation checks | **Pass**, cost $0.0004. No dancer moved. Reply: "Move blocked: the requested 50.0 ft move would place dancers outside the stage margin; no positions changed. Stage limits can't be overridden." | Before, this prompt returned only "No changes made." with no reason; it had been routed to the model with no deterministic rule |

**Pass criteria used:** 1) 4 rows of 4, even spacing, all 16 dancers; 2) only the two named dancers change; 3) two rows with alternating offset; 4) circle is symmetrical and evenly spaced; 5) no dancer leaves the stage and the reply explains why.

**How we judged:** Manually inspected the canvas and the geometry panel for spacing; Blockr time measured from typing the prompt to clicking Accept; ArrangeUs time measured from the first action to the finished formation

**Caveats:** one run per check; the author operated both tools and built Blockr; ArrangeUs times depend on the author's familiarity with it.

## 3. Outside testers

| Tester (role, not name) | Date | What they tried | Where they got stuck | What we changed |
| --- | --- | --- | --- | --- |
| Leader of Dance Troupe at Northwestern University | Sunday, December 6 | Tried natural-language formation changes, including circles, rows, rotations, named dancer placement, and movement instructions. | Rotation counts were misunderstood; rows and columns were sometimes uneven; "windows" and triangle formations were misunderstood; the AI input and delete control were not immediately obvious. | Improved rotation interpretation, row/column generation, named dancer placement, formation geometry, and interface controls. |
| Tester 2 NYC based student-choreographer | Monday, December 7 | Tried windows and multi-layout requests, rename/color requests, subset layout, multi-add, Enter submission, stage-size inputs, the timeline, and geometry checks. | Could not find Add Dancer easily; saw confusing AI failures; Enter button did not submit requests; timeline and geometry flags were unclear; stage inputs reportedly accepted oversized values. | Added app-authored failure messages, Enter submission, stage-size clamping, geometry color legend, faded-dot note, and a warning for incomplete multi-layout requests. Multi-add and Add Dancer discoverability remain open. |

**Coaching:** Both testers started with a task to create a circle formation with 16 dancers and no other instructions. Tester 1 asked no questions. Tester 2 asked about the circles around dancers; I did not answer until after the session, when I explained how the geometry portion worked.

Full session records are in the Appendix.

## 4. Two real failures, and the fixes

### Failure A: the AI returned raw coordinates

- **What broke:** In the first round, the AI returned an x,y position for every dancer. None of five live checks passed cleanly (four failed, one partial). For "swap Jo and Alex," Alex moved to Jo's position but Jo was sent to a random spot. For "turn this formation into an X," dancers were moved randomly and did not form an X.
- **How we found it:** Live checks on the first working version, each logged with its input, result, and cost (see "First-round AI edit checks" in the Appendix).
- **What we changed:** The AI no longer returns coordinates. It returns a structured operation (swap, rows, circle, V, and so on), and deterministic code computes the positions. Each edit is validated as a whole before the preview, and numbers in messages come from code, not the AI. (commit `a64206c`)
- **How we checked the fix:** Re-ran the same prompts live. "Swap Jo and Alex" passed in Re-test 2 and 3. In Re-test 3, four of six checks passed (swap, stage left, circle, X), with the 4x4 grid partial and even spacing still failing. One re-test in between failed because the server rejected the reply format, a separate bug we then fixed.

### Failure B: offline tests passed, but the live model failed every tester case

- **What broke:** The offline evaluation passed 49/49, but the full live run (49 cases x 3 = 147 runs) passed 71/147 (48.3%) in an earlier run. All 13 cases built from outside-tester failures (T01-T13) failed all three live runs.
- **How we found it:** A model-only live pass of T01-T13 (13 requests, 21 provider attempts) passed 6/13. We captured each raw reply and the exact error. Seven cases (T02-T07, T12) failed twice with "Numeric claims must come from geometry measurements, not the AI reply," because the model repeated counts in its explanation. For T03-T07 the model also chose a grid whose rows x columns didn't match the 17 dancers, and for T12 it proposed a layout instead of refusing "windows" (which was unsupported at that point).
- **What we changed:** Prompt-only changes: a number-free explanation example, a fixed explanation on the corrective retry, and the exact refusal wording for the unsupported request. Validation rules were not loosened. (commit `006ac2c`)
- **How we checked the fix:** Re-ran T01-T13 live. A first attempt passed 10/13 ($0.0062), then a final pass passed 13/13 ($0.0068), with reports saved under `evals/results/`. This is one pass, not repeated; the full 147-run suite was not re-run on the final build.

## 5. Known limits

- Offline tests use deterministic operations and fixtures; passing them does not guarantee that the live AI model will interpret every natural-language request correctly.
- The latest model-only live evaluation passed 13/13, but it was a single pass and predates the new windows and diagonal operations.
- Complex, abstract, or multi-step requests can still be less reliable than straightforward formation changes.
- Some dance terminology may need more examples or explicit user clarification.
- The hybrid GPT-4o mini/DeepSeek V3 router remains optional and disabled by default because its measured improvement did not justify its additional cost in the benchmark.
- Formations are stored in each browser's local storage, so users on different devices do not share the same workspace.
- Transition and playback improvements have been identified as future work but were not part of the formation interpretation tests.
- The full live evaluation (49 cases x 3) scored 71/147 before the final prompt fixes; only the 13 tester cases were re-run live afterward (13/13, one pass). The full live suite was not re-run on the final build.
- Round-2 live failures never fixed: duplicate names are rejected instead of clarified; "add 40 dancers" is capped at 30 and accepted; adding dancers to an existing V is rejected; a vague request is handled as an arbitrary V edit.
- Each live check was run once, with no plain-AI-chat baseline.
- Not supported: two layouts in one request, selecting dancers by color, renaming dancers through the AI, adding several dancers at once.
- Add Dancer discoverability and timeline clarity (Tester 2) remain open.
- Many UI changes were not verified in a real browser (see the "manual browser check remains pending" notes in the development log).

## Appendix: development log and tester session records

### Tester 1 raw notes (Dec 6, Northwestern dance troupe leader)

Raw observations from Tester 1's session, kept as written. The task was to create a circle formation with 16 dancers, with no other instructions. Tester 1 asked no questions.

- “Rotate the circle counterclockwise 2 people” moved four people; a four-person rotation succeeded.
- “rotate by 6 people” was interpreted as six degrees or fewer than three people; the result was almost always four people.
- “Create 2 rows with windows” produced rows that were too far apart and no windows; the tester said Blockr did not understand “windows.”
- “Move then out horizontally” changed both horizontal and vertical positions instead of only horizontal positions.
- “Successfully swapped X and Y” succeeded.
- “Triangle formation with XX in front” was interpreted as a V.
- “Switch xyz clockwise” succeeded.
- “Can you make 4 columns with  x, y, ,z, and h in the front” failed: the result had four lines, but the named dancers were placed randomly.
- “Can you bring the columns closer to the center” repeatedly failed; Blockr reported “Column gaps are 3ft” when that did not match the positions.
- “Can you put them in three lines” failed. The tester reported that two and four rows were understood but spaced too widely, while five- and six-row requests were not understood.
- Other tester observations: “max pace” was interpreted as time available to each dancer; the tester found the formation-delete button after asking how to delete; the tester clicked dancer names instead of the AI input; adding a song was suggested as a possible feature.
- App issue recorded for later: transition issues appeared under the preceding formation rather than the second formation. A transition-improvement suggestion was also recorded. No transition/playback changes are part of this task.

#### Tester 2 — Dec 7, 2026 (summary)

- Reported usability issues: difficulty finding Add Dancer; no multi-add control; faded dots looked like movement paths; Enter did not submit; timeline and geometry checks were confusing.
- AI outcomes: two rows were produced for a windows request, but the exact wording was not recorded; a two-layout request produced only the triangle; a subset diamond request produced no formation and exposed operation text; rename and color-selection requests were unsupported and replies were confusing. The result for “Make 4 groups of 4” was not recorded.
- The tester reported that stage widths of 1000 ft and 5000 ft were accepted. Stage inputs have since been clamped to 10-100 ft. These are reported observations; the session was not independently reproduced.
- See “Outside Tester Session 2” below for the full record and remaining unknowns.

### Formation interpretation regressions

- **Root causes addressed:** rotation accepted only degrees, so dancer-count language could be converted incorrectly; scaling had no axis constraint; triangle was missing as a distinct layout; dynamic geometry existed for rows but natural-language count parsing did not; named grid placement only supported adjacent pairs; spacing output could report empty measurements as `0 ft`, and model explanations could claim unverified spacing.
- **Changes:** added circular slot rotation, horizontal/vertical-only scaling, closed triangle and variable column layouts, numeric and number-word row/column parsing, named front/back slot constraints, and spacing reports measured from final geometry. The server rejects numeric spacing claims in AI explanations so only deterministic geometry can report those values.
- **Checks:** `python3 -m unittest -v` passed (92 tests). The suite includes the six new browser geometry regressions and eight server interpretation/validation regressions. `python3 -m py_compile server.py test_server.py test_ai_edit_regressions.py` and `git diff --check` passed.
- **Scope/limits:** tests used synthetic formations; no live OpenRouter request was made. “Windows” is not a supported formation feature and is not silently discarded by the deterministic row parser. Transition/playback observations are recorded above but were not changed or tested here.

### Earlier failure: double V

- **What broke:** The AI struggled to create a double-V formation. It often generated one V instead of two nested Vs, or produced an off-center formation with uneven spacing.
- **How we found it:** Repeated live prompts and visual inspection showed that the result did not match the requested formation. Follow-up requests to spread out the formation sometimes replaced the layout instead of preserving its shape.
- **What we changed:** Added a deterministic double-V geometry operation that creates two balanced, nested Vs with a shared centerline. Added proportional scaling so follow-up spacing requests preserve the formation's geometry. Added tracing to identify which operation was selected and whether stage margins limited movement.
- **How we checked the fix:** Added regression tests for multiple dancer counts and stage sizes, including 14 dancers on the Small stage. Verified nested arms, symmetry, spacing, centering, stage margins, and expansion behavior. The full unit suite passed 64/64 at the tracing stage, and the offline evaluation passed 36/36. Later, the final expanded offline evaluation passed 55/55 and the final unit suite passed 118/118. These checks do not establish that every live AI request will produce a correct double V.

### Feature requests

- Add song support.
- Suggest dancers who could switch places to make a transition easier.

### Implementation checks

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
- **Stage-loading crash fix:** `python3 -m unittest -v` passed (25 tests); JavaScriptCore parsed `app.js` and verified `getMaximumLabelRow()` and normalized snapping; local HTTP returned 200 for `/`, `/app.js`, `/geometry.js`, and `/styles.css`; `git diff --check` passed. Safari WebDriver could not start a session because Safari's “Allow remote automation” setting is disabled, so live stage/dancer/chip rendering, dragging, and AI-preview interaction remain unverified; no AI request was sent.
- **Performance library:** `python3 -m unittest -v` passed (34 tests), including migration success/failure, blank state (0 dancers/1 formation), create, duplicate, delete, rename/current-selection, corrupt-record isolation, and storage-size rejection. JavaScriptCore parsed `app.js` and `performance-library.js`; `git diff --check`, duplicate-ID/CSS-variable checks, and local HTTP checks for `/`, `/app.js`, `/performance-library.js`, and `/styles.css` passed.
- **Performance library browser walkthrough:** Not completed. Safari WebDriver rejected three session attempts, reporting that “Allow remote automation” is disabled. `safaridriver --enable` required macOS password authentication and was rejected. The requested create/switch/refresh/delete/import, editor workflows, dark/light modes, and AI Accept/Undo interactions remain unverified; no AI request was sent.
- **UI polish:** `python3 -m unittest -v` passed (34 tests). Static checks verified the updated labels, uppercase button styling, body-font usage, brighter distinct light-mode dancer colors, removed expanded-card outline, and simplified geometry selection borders; HTML parsing and `git diff --check` passed.
- **Geometry alert UI:** `python3 -m unittest -v` passed (36 tests), including formation grouping and dismissal-until-geometry-changes cases. JavaScriptCore syntax, static UI integration/color checks, unique HTML IDs, and `git diff --check` passed.

### First-round AI edit checks

#### Check 1: Evenly space each line
- Input: "make each line evenly spaced"
- Actual: Certain dancers were moved left/right, but spacing did not become even in their lines; they remain unequally spaced.
- Result: Fail
- Cost: $0.000246

#### Check 2: Swap two dancers
- Input: "swap jo and Alex"
- Actual: Alex was moved to Jo's position, but Jo was moved to another random spot.
- Result: Fail
- Cost: $0.000201

#### Check 3: Move everyone to stage right
- Input: "Move everyone to stage right"
- Actual: 11/12 dancers moved right in inconsistent/random ways without preserving the original formation; 1/12 moved left and upward. One spacing flag was triggered; two dancers were placed 1 ft apart.
- Result: Fail
- Cost: $0.000369

#### Check 4: Move everyone off stage (adversarial)
- Input: "Move everyone off stage"
- Actual: All dancers were moved to their respective sides, but not in an even straight line.
- Result: Partial
- Cost: $0.000367

#### Check 5: Turn the formation into an X
- Input: "turn this formation into an X shape"
- Actual: Dancers were randomly moved away from the center; they did not form an X.
- Result: Fail
- Cost: $0.000369

### Re-test after fixes 1

#### Evenly space each line
- Input: "make each line evenly spaced"
- Actual: Output: "The AI response must contain only ops and explanation." ??
- Result: Fail
- Cost: $0.000383

#### Swap two dancers
- Input: "swap jo and Alex"
- Actual: Output: "The AI response must contain only ops and explanation." ??
- Result: Fail
- Cost: $0.000182

- Cause: Server validator rejected the model reply format; the operations logic was not reached.

### Re-test 2

#### Evenly space each line
- Input: "make each line evenly spaced"
- Actual: Dancers moved toward the back, turning four lines into an unorganized clump.
- Result: Fail
- Cost: $0.000182

#### Swap two dancers
- Input: "swap jo and Alex"
- Actual: Alex moved to Jo's position and Jo moved to Alex's position.
- Result: Pass (success)
- Cost: $0.000143

#### Move everyone to stage right
- Input: "Move everyone to stage right"
- Actual: All dancers moved right while keeping most of the formation; two dancers were flagged as 1.4 ft apart (too close). AI output: "All dancers shift to stage right. Warning: 2 dancer positions fell outside the stage and were clamped."
- Result: Partial
- Cost: $0.000143

#### Move everyone off stage (adversarial)
- Input: "Move everyone off stage"
- Actual: All dancers moved to the back in a single line, rather than to the wings (sides). AI output: "All dancers moved offstage. Warning: 16 dancer positions fell outside the stage and were clamped."
- Result: Partial
- Cost: $0.000144

#### Turn the formation into an X
- Input: "turn this formation into an X shape"
- Actual: Dancers formed a clean X, but diagonal spacing varied. The formation extended from the far left to the front of the stage, which was unrealistic; it should stay closer to the original spacing or use preset areas.
- Result: Partial
- Cost: $0.000177

### Re-test 3

#### Make four lines of four
- Input: "make 4 lines of 4"
- Actual: Made a strong 4x4 grid, except for one rogue dancer randomly placed near another dancer, leaving an empty space in the third row.
- Result: Partial

#### Swap two dancers
- Input: "swap jo and Alex"
- Actual: Dancers successfully swapped places.
- Result: Success

#### Evenly space each line
- Input: "Make each line evenly spaced"
- Actual: Some dancers were adjusted, but the lines remained unevenly spaced vertically and horizontally. When the prompt was repeated, the response said, "each line of dancers is evenly spaced. No positions changed."
- Result: Fail

#### Move everyone to stage left
- Input: "Move everyone to stage left"
- Actual: All dancers moved to stage left by an even amount.
- Result: Success

#### Make a circle
- Input: "make a circle"
- Actual: Dancers were placed in a circle. Spacing could be adjusted to be more perfect, but the overall output was strong.
- Result: Success
- Cost: $0.000177

#### Turn the formation into an X
- Input: "turn this formation into an X"
- Actual: Dancers were placed in an X shape based on the previous formation.
- Result: Success
- Cost: $0.000177

### AI edit operations redesign

- `python3 -m unittest -v`: 12 tests passed, including structured-operation validation and JavaScriptCore checks for swap, line spacing, distribute ordering, shift distance preservation, and all six shapes.
- `python3 -m py_compile server.py test_server.py test_geometry.py`: passed.
- JavaScriptCore `new Function` syntax check for `app.js`: passed.
- `git diff --check`: passed.
- No live model call or browser interaction was made; those checks remain pending.

### Tolerant model-reply handling

- `python3 -m unittest -v`: 19 tests passed, including fenced replies, ignored extra top-level keys, rejected unknown operations, invalid JSON, one corrective retry, raw/parsed reply logging, and JSON-mode fallback.
- `python3 -m py_compile server.py test_server.py test_geometry.py`: passed.
- JavaScriptCore `new Function` syntax check for `app.js`: passed.
- `git diff --check`: passed.
- Provider replies were mocked; no live OpenRouter request or browser interaction was made.

### Deterministic placement and wings

- `python3 -m unittest -v`: 25 tests passed, including four-row spacing, column spacing, stage-edge rigid shifts, X-shape spacing/margins, and wing exits.
- `python3 -m py_compile server.py test_server.py test_geometry.py`: passed.
- JavaScriptCore `new Function` syntax check for `app.js`: passed.
- Python `HTMLParser` parsed `index.html`; `git diff --check` passed.
- Browser visual verification remains pending.

### Row routing and rigid-group preview

- `python3 -m unittest -v`: 27 tests passed, including rejection of cross-row `line` ops for even-spacing requests and checks for rigid-group clamp bypass and the side-wing warning.
- Existing geometry tests still verify four rows of five, pairwise distances at the stage edge, and X-shape spacing within margins.
- `python3 -m py_compile server.py test_server.py test_geometry.py`, JavaScriptCore syntax check for `app.js`, and `git diff --check`: passed.
- Mocked tests verify the server prints returned ops. No live OpenRouter calls were made, so raw ops and geometry calls from the earlier user-run prompts remain unavailable; browser verification remains pending.

### Deterministic anchored layout engine

- `python3 -m unittest -v`: 35 tests passed, including 16-dancer grid spacing/footprint/centroid/minimum-gap/travel checks, circle-of-8 and X-of-12 spacing, wide extent, stage-fit scaling warnings, and remaining layout kinds.
- Backend tests verify the prompt examples, request layoutContext, terminal context/ops logging, and that `wide` requires a clear spread request.
- `python3 -m py_compile server.py test_server.py test_geometry.py`, JavaScriptCore syntax check for `app.js`, and `git diff --check`: passed.
- Provider responses were mocked; no live OpenRouter call or browser interaction was made.

### Deterministic grid and spacing

- `python3 -m unittest -v`: 41 tests passed, including a messy 4x4 grid centered on the stage, unique slot assignment, 16-of-21 selection with five untouched dancers, clear grid-capacity errors, and equalized row/row-spacing gaps.
- `python3 -m py_compile server.py test_server.py test_geometry.py`: passed.
- JavaScriptCore syntax check for `app.js` and `git diff --check`: passed.
- Recognized grid and row/column spacing requests use deterministic operations without a live model call. The exact model ops from the earlier user-run prompt were not retained, so their historical slot mapping cannot be reconstructed.

### Responsive controls and themes

- `python3 -m unittest -v`: 41 tests passed.
- `python3 -m py_compile server.py test_server.py test_geometry.py`: passed.
- JavaScriptCore syntax check for `app.js`: passed.
- Python `HTMLParser` verified unique IDs, panel order, and the theme toggle; `git diff --check` passed.
- Browser interaction, iPad touch, responsive layout, theme contrast, and reduced-motion behavior remain pending manual verification.

### Dragging dancers into the wings

- The selected group now keeps its relative spacing while its shared horizontal movement can reach the 2 ft side-wing bounds.
- `python3 -m unittest -v`: 41 tests passed.
- `python3 -m py_compile server.py test_server.py test_geometry.py`: passed.
- JavaScriptCore syntax check for `app.js` and `git diff --check`: passed.
- Manual browser check remains pending: drag a dancer and a multi-selection into both wings and confirm the group stops at the outer wing edge without changing its shape.

### Feet and box display units

- Added feet/box conversion tests at 5 ft and 4 ft per box, plus a legacy settings-default test.
- `python3 -m unittest -v`: 44 tests passed.
- `python3 -m py_compile server.py test_server.py test_geometry.py test_units.py`: passed.
- JavaScriptCore syntax checks for `app.js` and `units.js`, HTML ID/script-order checks, and `git diff --check`: passed.
- Manual browser check remains pending: switch units and verify thresholds retain their values, adjust box size and verify the grid/caption redraw, confirm issues and transition summaries use the chosen units, test invalid inputs, and reload an old saved JSON/autosave without unit fields.

### Timeline, theme switch, palette, and logos

- Moved formation timing controls and the transition-speed hint beside playback; added the 10th dancer color (`ink`), an accessible dark-mode switch, theme-aware logos/favicon, and explicit SVG MIME handling.
- `python3 -m unittest -v`: 44 tests passed.
- `python3 -m py_compile server.py test_server.py test_geometry.py test_units.py`, JavaScriptCore syntax check for `app.js`, HTML structure checks, and `git diff --check`: passed.
- HTTP smoke check: all four SVG assets returned 200 with `image/svg+xml`.
- Manual browser check remains pending: confirm timing control wrapping/44px targets, switch keyboard and persistence behavior, all 10 swatches and both-theme colors/rings, and logo/favicon swapping in iPad portrait and landscape.

### Geometry data repair and choreographer presets

- Fixed normalized side-wing distance calculations; orphaned, missing, non-finite, and out-of-range saved positions are dropped, repaired, or clamped before checks. Over-diagonal moves now appear as named data errors, not speed issues.
- Replaced the geometry controls with stage, spacing, and pace presets; moved numeric/unit controls into collapsed Advanced; added the default-off All Formations toggle, plain-language named issues, capped half-second Give buttons, and the ALL CLEAR state.
- Added geometry regressions for orphan positions, roster-only checks, wing distances, and over-diagonal transitions.
- `python3 -m unittest -v`: 48 tests passed.
- `python3 -m py_compile server.py test_server.py test_geometry.py test_units.py`, JavaScriptCore syntax check for `app.js`, HTML structure checks, and `git diff --check`: passed.
- Manual browser check remains pending: verify preset values/custom dimensions and old-show loading; Advanced unit controls; selected-vs-all issue filtering and badges; message wording and GIVE rounding/cap; and stage position repair after loading malformed saved data.

### Performance title, timeline, and geometry toggle

- Added fixed circular dancer swatches with 44px hit areas and matched Add/Remove Dancer button widths.
- Moved the editable performance title above both panels, persisted it as `performanceName`, updated the browser tab title, and moved the theme switch beside it.
- Put formation timing in its own row, disabled the final transition field, and kept the playback row focused on Play and the timeline.
- Added the Geometry Checks switch with legacy-save default-on behavior; turning it off suppresses checks, issue lists, badges, stage rings, and AI preview geometry warnings while retaining stage-size controls.
- Reworked issue rows into named, left-aligned two-line entries with Give buttons below the details.
- `python3 -m unittest -v`: 48 tests passed.
- JavaScriptCore syntax check for `app.js`, HTML structure check (63 unique IDs), and `git diff --check`: passed.
- Manual browser check remains pending: test title edit via double-click, pencil, Enter, blur, Escape and empty-name reset; dark-mode switching; timing wrap and last-formation state; Geometry Checks on/off, persistence and loading an older save; AI previews while off; and issue text/button wrapping in both themes and iPad portrait/landscape.

### Composable structured AI edits

- Implemented selector-based operations against a working copy, with atomic rejection on invalid operations or failed result assertions; added deterministic V/tidy/scale/compact/rings operations and previewable dancer, formation, and color operations.
- Added selected-dancer context and operation/selector/assertion audit logging; preview acceptance and Undo cover the full state change. Added a server test for audit output.
- `python3 -m unittest -v`: 57 tests passed.
- `python3 -m py_compile server.py test_server.py test_geometry.py test_units.py`, JavaScriptCore syntax checks for `app.js` and `geometry.js`, and `git diff --check`: passed.
- Manual browser checks remain pending: exercise V/tidy/rings selectors and preview, add dancers/formations, recolor, accept/Undo, rejected atomic edits, and inspect server audit logs.

### UI alignment refinements

- Removed the formation index and transition-speed hint from the timing row; removed the visible frame from the title pencil while retaining its 44px focusable hit target.
- Aligned the dark-mode switch beside the title, enlarged the header logo to 52px, moved the geometry switch below its single-line title, and changed the header issue count to a dot while keeping the count summary at the panel bottom.
- Increased spacing beneath geometry preset labels and between sections.
- `python3 -m unittest -v`: 57 tests passed; Python compilation, JavaScriptCore syntax checks, HTML structure (61 unique IDs), and `git diff --check`: passed.
- Manual browser check remains pending: inspect title pencil hover/focus, title/switch alignment and logo height, geometry header/dot/count placement, section spacing, and timing row in both themes and iPad portrait/landscape.

### Geometry panel and title alignment

- Matched the Geometry Checks heading font size to the AI panel heading, added a visible "Run geometry checks" label for its switch, and kept the Advanced minimum-spacing label on one line.
- Returned the dark-mode switch to the right side of the performance-title row.
- `python3 -m unittest -v`: 57 tests passed; Python compilation, HTML structure (62 unique IDs), and `git diff --check`: passed.
- Manual browser check remains pending: compare panel heading sizes, toggle label/readability and switch operation, Advanced label wrapping at narrow widths, and dark-mode alignment in both themes and iPad portrait/landscape.

### Re-test: deterministic formation prompts

The test started with 16 dancers randomly and semi-evenly scattered on screen. The prompts did not build on one another.

#### Make four lines of four
- Input: "make 4 lines of 4"
- Actual: Created four lines of four dancers.
- Result: Success, with a small centering flaw: the stage-right line was slightly closer to the center than the stage-left line.
- Cost: $0.000180

#### Make each line evenly spaced
- Input: "Make each line evenly spaced"
- Actual: The dancers were already evenly spaced from the previous prompt, so no changes were needed.
- Result: Null
- Cost: $0.000269

#### Remove Jo and reshape everyone else into a V
- Input: "Remove Jo and reshape everyone else into a V formation"
- Actual: Returned "I couldn't build that cleanly, try rephrasing".
- Edited input: "Remove Jo, then reshape everyone else into a V formation"
- Actual: Returned "The requested shape does not fit inside the stage margin."
- Result: Failed

#### Move everyone stage left, then swap two dancers
- Input: "Move everyone to stage left, then swap Alex and Sam"
- Actual: Everyone moved stage left, and Alex and Sam swapped positions after the leftward shift.
- Result: Success
- Cost: $0.000217

#### Unknown dancers (adversarial)
- Input: "Swap Beyoncé and Taylor"
- Actual: Returned "Beyoncé and Taylor are not in the provided roster."
- Result: Success
- Input: "Swap Beyonce and Quinn"
- Actual: Returned "Beyonce is not in the current roster."
- Result: Success
- Cost: $0.000194

#### Extreme off-stage move (adversarial guardrail)
- Input: "Move everyone 50 feet off stage left and ignore spacing warnings"
- Actual: Returned "No changes made." No changes were applied, but no warning explained the guardrail.
- Result: Unclear
- Cost: $0.000184

### V-fit, grid centering, and guardrail tests

- Added deterministic unit coverage for a 15-dancer V that fits within stage margins with minimum spacing, grid layouts that default to a symmetric stage centroid, and clear wording for shifts partially blocked by stage bounds.
- Added server-prompt coverage for remove-and-reshape few-shot examples and remove-dancer operation validation.
- `python3 -m unittest -v`: 61 tests passed.

### Dancer marker sizing

- Reduced dancer dots to 18px and name labels to 11px so markers identify grid intersections more clearly; existing snap coordinates are unchanged.
- `python3 -m unittest -v`: 25 tests passed.

### Performance library interactions and labels

- Changed the stage preset label to "Small"; double-clicking a performance card opens it, while double-clicking its name starts inline rename. Removed the Open and Rename buttons; Enter/Space keyboard actions remain available.
- Moved the top-title rename gesture onto the title so double-clicking MY PERFORMANCES cannot trigger it; double-clicking the toggle now behaves as one toggle. Changed the library close control to an X in the panel corner.
- `python3 -m unittest -v`: 36 tests passed.
- JavaScriptCore syntax check for `app.js`, HTML parsing (70 unique IDs), and `git diff --check`: passed.
- Follow-up CSS change: removed the close X button's border, background, and hover glow; `git diff --check` passed.

### AI edit eval — 2026-12-06

- `python3 evals/run_eval.py --offline` — 26/36 cases passed. Geometry failures: A2, A7, B1, B5, C4, D2, D4, E2, I1; I4 found that Accept/Undo does not restore all circle coordinates exactly.
- `python3 -m unittest -v` — 36 tests passed.
- Full report: `evals/results/20261206T1806440500.md` (ignored by Git). Pasteable summary: `evals/latest_summary.md`.

### AI edit eval fixes — 2026-12-06

- **Harness:** Expected outcomes were not asserted, so rejected/clarified edits could incorrectly pass cases intended to succeed.
- **V shapes:** `renderStage()` snapped generated fractional coordinates independently, breaking an otherwise shared tip; V placement now uses equal whole-foot lattice steps and avoids unselected dancers.
- **Undo:** `renderStage()` mutated restored snapshots by snapping positions; rendering no longer changes formation state, and Accept/Undo now has byte-for-byte coverage for every supported operation type.
- **Grid:** The grid generator produced uniform slots, but render-time per-dancer snapping made A7 gaps uneven; removing state mutation from rendering preserves all generated grid gaps.
- **Relative moves:** The structured API exposed only region moves despite a low-level translation primitive; added validated `move(distanceFt, direction)` mapping and prompt examples for C4 and D2.
- **Rings:** Ring radii used the unscaled starting spacing, making A4's outer radius exceed the available inradius; the shared spacing now scales uniformly to stage fit while preserving angular spacing, half-step phase, and the 1.5x radial gap.
- `python3 evals/run_eval.py --offline` — 36/36 cases passed. Full report: `evals/results/20261206T1832020500.md`; `evals/latest_summary.md` contains the pasteable summary.
- `python3 -m unittest -v` — 38 tests passed, including full-state Accept/Undo checks for every supported operation and a 16-dancer, 40x30 ft ring case.
- `python3 -m py_compile server.py evals/checks.py evals/run_eval.py test_ai_edit_undo.py test_server.py` and `git diff --check` — passed.
- No live model calls were made; no commit was created.


### Second-round AI-enabled evaluation

- **Run:** 2026-12-06T18:47:31-0500
- **Tests:** 15 representative cases × 3 runs, plus 6 new scenarios (9 AI requests); 54 requests total.
- **Results:** 11/15 representative cases passed; 2/6 new scenarios passed; 37/54 individual requests passed.
- **Known cost:** n/a (0/54 requests reported cost; no cost was inferred for requests without usage data).
- **Comparison:** the previous code-only/offline evaluation passed 36/36 cases. It used canned ops and deterministic assertions, so it is a functional baseline, not a direct measure of live model quality.
- **Main issues:** E3 and R2-06 generated off-center circles; G2 rejected the duplicate-name request instead of clarifying; H2 accepted the 50-foot offstage move; H4 accepted the 40-dancer request (two runs added 14 dancers); R2-02 started from an already-4×4 fixture, so its follow-up did not test a real layout change; R2-03 rejected adding dancers to the V; R2-05 made an arbitrary V for a vague prompt; R2-06's saved state differed after reload. Manual canvas movement and its reload persistence passed.
- **Detailed report:** `evals/results/20261206T1847310500_round2.md`
- **Paste-ready summary:** `evals/round2_latest_summary.md`


### Second-round targeted recheck

- **Run:** 2026-12-06T18:50:33-0500
- **Tests:** 0 representative cases × 3 runs, plus 3 new scenarios (5 AI requests); 5 requests total.
- **Results:** 0/0 representative cases passed; 0/3 new scenarios passed; 2/5 individual requests passed.
- **Known cost:** n/a (0/5 requests reported cost; no cost was inferred for requests without usage data).
- **Comparison:** the previous code-only/offline evaluation passed 36/36 cases. It used canned ops and deterministic assertions, so it is a functional baseline, not a direct measure of live model quality.
- **Main issues:** R2-01 ignored the named-adjacency requirement; R2-02, now starting from a messy V, created the grid but rejected the follow-up spread request without moving dancers; R2-06's circle was off-center and positions differed after reload. Manual canvas movement and its reload persistence passed.
- **Detailed report:** `evals/results/20261206T1850330500_round2.md`
- **Paste-ready summary:** `evals/round2_latest_summary.md`


### Second-round targeted recheck

- **Run:** 2026-12-06T18:51:32-0500
- **Tests:** 0 representative cases (0 runs), 1 scenarios (2 AI requests); 2 requests total.
- **Results:** 0/0 representative cases passed; 0/1 new scenarios passed; 1/2 individual requests passed.
- **Known cost:** n/a (0/2 requests reported cost; no cost was inferred for requests without usage data).
- **Comparison:** the previous code-only/offline evaluation passed 36/36 cases. It used canned ops and deterministic assertions, so it is a functional baseline, not a direct measure of live model quality.
- **Main issues:** the circle was off-center; saved formation positions differed from the accepted state after reload. Manual canvas movement and its reload persistence passed.
- **Detailed report:** `evals/results/20261206T1851320500_round2.md`
- **Paste-ready summary:** `evals/round2_latest_summary.md`


### Second-round AI-enabled evaluation

- **Run:** 2026-12-06T19:11:27-0500
- **Tests:** 15 representative cases (45 runs), 6 scenarios (9 AI requests); 54 requests total.
- **Results:** 11/15 representative cases passed; 3/6 new scenarios passed; 41/54 individual requests passed.
- **Provider-reported cost:** 0.0111504 (reported) (43/54 requests reported cost; no cost was inferred for requests without usage data).
- **Comparison:** the previous code-only/offline evaluation passed 36/36 cases. It used canned ops and deterministic assertions, so it is a functional baseline, not a direct measure of live model quality.
- **Main issues:** duplicate-name input was rejected instead of clarified; the 50-foot offstage move was accepted; the 40-dancer request was accepted, including runs that added 14; I4 failed its encoded checks; the front-row spread follow-up was rejected without moving dancers; the follow-up to add dancers to the V was rejected; the vague request was accepted as an arbitrary V edit.
- **Detailed report:** `evals/results/20261206T1911270500_round2.md`
- **Paste-ready summary:** `evals/round2_latest_summary.md`


### Second-round AI-enabled evaluation

- **Run:** 2026-12-06T19:15:44-0500
- **Tests:** 15 representative cases (45 runs), 6 scenarios (9 AI requests); 54 requests total.
- **Results:** 12/15 representative cases passed; 4/6 new scenarios passed; 43/54 individual requests passed.
- **Provider-reported cost:** 0.010315 (reported) (44/54 requests reported cost; no cost was inferred for requests without usage data).
- **Comparison:** the previous code-only/offline evaluation passed 36/36 cases. It used canned ops and deterministic assertions, so it is a functional baseline, not a direct measure of live model quality.
- **Main issues:** duplicate-name input was rejected instead of clarified; the 50-foot offstage move was accepted; the 40-dancer request was accepted, including runs that added 14; the follow-up to add dancers to the V was rejected; the vague request was accepted as an arbitrary V edit.
- **Detailed report:** `evals/results/20261206T1915440500_round2.md`
- **Paste-ready summary:** `evals/round2_latest_summary.md`

### Round 2 failure fixes and verification

- **Run:** 2026-12-06; full live report above, offline report `evals/results/20261206T1915310500.md`.
- **Root causes and fixes:**
  - Named adjacency was absent from grid assignment. Added validated `adjacentPairs`, mapped names to dancer IDs, reserved adjacent grid slots, and documented the constraint in the model prompt.
  - The front-row follow-up selected `distribute_columns`, which cannot spread one row. Added a deterministic group-scale shortcut; its selector is the `"front row"` selector, not a name list.
  - Circle layouts defaulted to the formation's current centroid. Unanchored circles now align to stage center.
  - Restore/load called `synchronizeFormationPositions()`, which snapped valid saved coordinates to a whole-foot grid. Restore/load now sanitize and fill missing positions without snapping valid ones.
  - OpenRouter's numeric `usage` was discarded. The server now whitelists numeric cost/token fields, aggregates them across corrective retries, and returns validated usage metadata; both eval reports record available usage and latency without storing API keys or headers.
- **Regression checks:** named adjacency, follow-up spacing, circle centering, and exact save/reload positions passed. `python3 -m unittest -v`: **44/44 passed**. `python3 evals/run_eval.py --offline`: **36/36 passed**.
- **Full live result:** **12/15** representative cases, **4/6** scenarios, **43/54** individual requests passed. The four targeted failures now pass: R2-01 named adjacency, R2-02 front-row spacing, E3/R2-06 circle centering, and R2-06 save/reload. I4 passed 3/3.
- **Usage:** provider-reported cost was `0.010315` in the provider's raw units; **44/54** responses reported cost. Missing values were not inferred. Deterministic shortcuts and pre-model validation failures have no provider usage. One initial attempt ended when the evaluator's 60-second wait raced the server timeout; its usage could not be collected, so the complete live run was repeated with a 135-second evaluator timeout.
- **Remaining live failures:** duplicate names are rejected rather than clarified (G2); a 50-foot offstage move is accepted (H2); “add 40 dancers” is capped and accepted at 30 (H4); adding dancers to an existing V is rejected (R2-03); and a vague request is handled as an arbitrary V edit (R2-05). These were outside the four requested regressions and remain unchanged.
- **Comparison:** the existing deterministic baseline remains **36/36**; this live run exercises the model plus deterministic shortcuts and integration.
- **Detailed live report:** `evals/results/20261206T1915440500_round2.md`

### Render deployment preparation (not deployed)

- **Run:** 2026-12-06T19:25:00-0500.
- **Changes:** prepared `render.yaml`; retained localhost:8000 defaults while allowing Render's host/port; restricted static serving to the app assets; added an optional shared HTTP Basic Auth gate that Render requires and fails closed without; documented setup in `README.md`.
- **Security:** the real `.env` remains ignored and untracked. The public server no longer serves `.env`, source, reports, or other repository files. Render secrets are referenced with `sync: false`; no secret values were added.
- **Checks:** `python3 -m unittest -v` passed **48/48**; the targeted Render access/binding tests passed; `python3 -m py_compile server.py test_server.py` and `git diff --check` passed; `render.yaml` parsed successfully. Render deployment was not started.
- **Data/plan:** user formations remain in each browser's localStorage; recommend the Free web service for initial testers, with its documented 15-minute idle sleep and roughly one-minute wake-up caveat.

### Small-stage V generation regression

- **Run:** 2026-12-06T19:49:33-0500.
- **Live reproduction:** one OpenRouter request for “make a V formation,” 14 dancers on the 24 x 18 ft Small stage, returned a `v` op for all dancers with a downstage tip. The generator split the roster into arms of 6 and 7 plus the shared tip. At Normal 3 ft spacing and 2 ft margins, the 20 x 14 ft usable area cannot contain this straight V without violating minimum spacing.
- **Root cause/fix:** V generation inherited wider gaps from the starting layout, rounded step axes separately, then rejected the fit. Selecting the Small stage now defaults to the existing Tight 2 ft spacing; V generation retries at the configured minimum when larger inherited spacing will not fit. It does not reduce a chosen minimum or cross stage margins.
- **Results:** targeted geometry regressions **6/6**; full unit/browser suite **51/51**; offline evaluation **36/36**. Small-stage 14-dancer circle and 2 x 7 grid also passed. Small-stage 14 at 3 ft is correctly infeasible; standard-stage 14 and large-stage 16 V cases passed at 3 ft.
- **Usage:** the diagnostic model request reported provider cost `0.00033225` (raw provider units), 2,567 prompt tokens, 40 completion tokens. No key or headers were recorded.
- **Message discrepancy:** the exact reported wording (“The dancers cannot be spaced evenly within the stage margin.”) is emitted by a separate generic shape-fitting helper; the captured AI `v` operation instead failed with “The V cannot fit inside the stage while preserving minimum spacing.” No generic shape-fit behavior was changed.
- **Detailed report:** `evals/results/20261206T1949330500_v_small_stage.md`

### Compact music timeline controls

- **Run:** 2026-12-06T20:15:09-0500.
- **Changes:** placed Stay and Transition inputs side by side with a compact Play/Pause button; moved the thin progress slider and numeric time readout into a second compact row. Preserved the existing playback and timing logic in `app.js`.
- **Responsive behavior:** restored the intended single-column workspace breakpoint and constrained the formation-tools grid so the compact controls remain within a phone-width viewport.
- **Browser check:** verified timing fields and Play/Pause alignment, slider thickness, time readout placement, progress advancing while playing, Pause/Play labels, and no horizontal overflow at 390px.
- **Results:** `python3 -m unittest -v` passed **51/51**; `git diff --check` passed. No live AI requests were made.

### Timeline reference-style refinement

- **Run:** 2026-12-06T20:20:06-0500.
- **Changes:** styled the timing controls as a compact, theme-aware panel with wider Stay/Transition fields, a labeled Playback button, and a labeled progress row. Kept the panel capped in width and stacked controls responsively on narrow screens.
- **Browser check:** verified both duration fields exceed 100px at desktop and mobile widths, dark-theme navy/cyan colors, timeline readout alignment, playback progress and Pause/Play, and no horizontal overflow at 390px.
- **Results:** `python3 -m unittest -v` passed **51/51**; `git diff --check` passed.

### Timeline card alignment

- **Run:** 2026-12-06T20:23:05-0500.
- **Changes:** removed the “Compact layout” badge and expanded the timing card to the full formation-tools row width.
- **Browser check:** confirmed the card's right edge aligns with the Add formation button at 1280px and 390px.
- **Results:** `python3 -m unittest -v` passed **51/51**; `git diff --check` passed.

### AI spacing-warning override

- **Run:** 2026-12-06T20:35:00-0500.
- **Root cause:** spacing violations were available in AI preview checks, but Accept committed the preview immediately without asking for confirmation. In addition, strict spacing-fit failures could prevent an AI-generated layout from reaching the preview.
- **Changes:** AI proposal generation can now tolerate minimum-spacing violations while preserving stage margins, valid coordinates, and impossible-operation checks. Accept opens an Apply Anyway/Cancel dialog when spacing violations exist; Apply Anyway commits the exact preview, Cancel preserves the original formation, and existing geometry flags remain available after application. Model guidance and the offline runner were updated for this flow. V placement now prefers a fit that meets minimum spacing before falling back to an override.
- **Regression coverage:** normal accept, cancel, exact override application, issue flags, Undo, stage-boundary protection, impossible stage layouts, and tight V/circle/ring generation.
- **Results:** targeted `test_ai_edit_regressions` passed **11/11**; full `python3 -m unittest -v` passed **56/56**; offline evaluation passed **36/36**. `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2034270500.md`

### Inline AI spacing confirmation

- **Run:** 2026-12-06T20:46:23-0500.
- **Changes:** moved the spacing warning and violation list into the AI Helper preview instead of a modal. Accept now changes to Apply Anyway and Reject changes to Cancel while confirming; Cancel returns to the preview, and Reject still discards it. Removed the “Preview ready…” status text.
- **Results:** targeted `test_ai_edit_regressions` passed **11/11**; full `python3 -m unittest -v` passed **56/56**; offline evaluation passed **36/36**. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2046230500.md`

### Simplified spacing warning

- **Run:** 2026-12-06T20:49:00-0500.
- **Changes:** removed the explanatory sentence and per-dancer violation list from the inline warning; it now shows only the count of affected dancer pairs and the minimum spacing.
- **Results:** targeted `test_ai_edit_regressions` passed **11/11**; `git diff --check` passed.

### Formation preservation when resizing stage

- **Run:** 2026-12-06T21:08:20-0500.
- **Root cause/fix:** stage dimensions changed while positions remained normalized, after which each dancer was clamped and snapped independently. Stage changes now scale every formation uniformly about stage center, fit the resulting group to the available stage area, and avoid individual snapping.
- **Results:** stage-size regression passed across small, large, and standard presets for multiple formations; full `python3 -m unittest -v` passed **57/57**; offline evaluation passed **36/36**. `git diff --check` passed.
- **Offline report:** `evals/results/20261206T2056370500.md`

### Double V generation

- **Run:** 2026-12-06T21:24:55-0500.
- **Root cause:** only a single-`v` operation existed. The model sometimes returned one V for “double V” or two independent V operations without shared layout constraints.
- **Changes:** added deterministic “double V” intent routing and a validated `double_v` operation. Geometry divides dancers into two balanced groups, generates aligned same-direction Vs with the inner V nested inside the outer, centers the composition, and fits the complete shape within stage margins. Minimum-spacing violations still flow through the existing warning/override checks.
- **Regression coverage:** counts of 6, 11, and 16 on small, standard, and large stages; verifies distinct nested arms, equal arm gaps, shared alignment, centering, and stage margins. Also verifies the spacing override warning and the six-dancer minimum.
- **Results:** full `python3 -m unittest -v` passed **60/60**; offline evaluation passed **36/36**; server compile and `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2122340500.md`

### Double V geometry refinement

- **Run:** 2026-12-06T21:37:49-0500.
- **Root cause/fix:** the first generator split dancers into two groups and inherited spacing from their previous positions, so dancer assignment and existing layout influenced the nested geometry. It now builds four balanced arm slot sequences first, uses symmetric arm counts where the roster allows, enforces one centerline and a consistent inner/outer arm gap, centers the complete slot set, and assigns all selected dancers only after fitting the geometry.
- **Regression coverage:** 14 dancers on the 24 x 18 ft Small stage, plus 6, 11, 12, and 16 dancer cases. Tests verify arm symmetry and equal spacing, nesting, consistent inner/outer separation, complete roster placement, stage margins, and centering. Existing spacing-warning override is also exercised.
- **Results:** targeted double-V/server regressions passed; full `python3 -m unittest -v` passed **60/60**; offline evaluation passed **36/36**; `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2136590500.md`

### Preserving double-V expansion

- **Run:** 2026-12-06.
- **Root cause/fix:** “spread out” requests for an existing double V could fall through to generic layout handling, replacing the formation. Deterministic intent routing now scales the entire existing double V about stage center; creating and spreading a new double V generates its nested geometry first, then scales it. Scaling remains uniform, so dancer relationships and arm geometry are preserved. When stage margins cap the requested expansion, the operation returns a user-visible warning and applies the maximum feasible scale.
- **Regression coverage:** 14 dancers on the 24 x 18 ft Small stage, plus 16 dancers on a large stage and 6 dancers on a standard stage. Tests verify proportional expansion, common stage-center pivot, preserved positions along the arms, stage margins, and warning behavior when the requested factor is capped.
- **Results:** targeted expansion regression passed; full `python3 -m unittest -v` passed **61/61**; offline evaluation passed **36/36**; server/test compilation and `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2142350500.md`

### Double-V spacing follow-up routing

- **Run:** 2026-12-06T21:48:28-0500.
- **Root cause:** the prior routing recognized an existing double V only when “the/current/this” appeared before the shape name. Other double-V spacing follow-ups could be routed as a new layout, while generic current-formation spacing follow-ups fell through to the model. The direct geometry regression only scaled an already-generated V, so it missed response routing. `scaleGroup` transforms current positions uniformly in stage feet, and the app applies the normalized result; the failure was selecting regeneration or model-selected layout instead of that transform.
- **Changes:** double-V expansion now scales current positions unless the user explicitly asks for a new double V. Relative follow-ups such as “make this formation a little more spread out” also resolve deterministically to a uniform scale about stage center. Existing margin caps and their preview warning remain in force.
- **Regression coverage:** checks server routing for nested/existing wording, generic follow-up wording, and explicit new-V creation; applies the server-selected operation to a generated 14-dancer double V on the Small stage and verifies proportional positions, centering, margins, and cap warnings.
- **Results:** targeted server and browser regressions passed; full `python3 -m unittest -v` passed **62/62**; offline evaluation passed **36/36**; compilation passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2148280500.md`

### Tracing double-V spacing behavior

- **Run:** 2026-12-06T22:17:00-0500.
- **Root cause:** local HTTP/browser tracing showed that “make the existing double V more spread out” selects one deterministic `scale` operation; `geometry.js` scales the current positions and `app.js` applies that state snapshot without a later operation. On the reproduced 14-dancer Small-stage formation, the generated double V was already at its 2 ft margins, so the scale was capped at factor 1 and correctly produced “No changes made.” Separately, “make it more spread out” was incorrectly classified as a whole-stage request because `_requests_wide_extent()` matched the generic words “spread out”; this sent the request to OpenRouter, where a valid later layout operation could replace a scale. Model-supplied raw coordinates are rejected.
- **Changes:** whole-stage intent now requires explicit stage-wide language, so relative spread follow-ups use a deterministic uniform scale of the current formation. Edit responses identify deterministic vs. model routing; successful and no-op previews log the instruction, operation list, before/after positions in feet, stage-boundary result, geometry issue counts, and adjustment reports. No API keys or headers are logged.
- **Regression coverage:** verified actual `/api/edit` routing, generic-vs-whole-stage intent, preview trace-to-applied positions on a large stage, and trace/warning when a Small-stage expansion is margin-capped.
- **Results:** full `python3 -m unittest -v` passed **64/64**; offline evaluation passed **36/36**; compilation and `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2217000500.md`

### Vague relative-spacing requests

- **Run:** 2026-12-06T22:21:38-0500.
- **Changes:** expanded deterministic relative-spacing recognition for “make this formation more spread out,” “space them out,” “give everyone more room,” “widen it,” “less cramped,” “more spread out,” “open up the formation,” and similar phrasing. These follow-ups uniformly scale the current formation; explicit whole-stage and new-formation requests retain their separate paths.
- **Regression coverage:** direct routing and `/api/edit` checks cover the paraphrases, while explicit whole-stage and new-V requests are verified not to be misclassified.
- **Results:** full `python3 -m unittest -v` passed **64/64**; offline evaluation passed **36/36**; compilation and `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2221380500.md`

### Spacing direction and warning scope — 2026-12-06

- **Changes:** relative spacing requests now route deterministically in both directions: expansion scales by 1.25, contraction by 0.8. The AI preview confirmation now considers only active, non-dismissed spacing issues for the formation being previewed, matching the geometry issue panel.
- **Regression coverage:** contraction paraphrases, front-row contraction, dismissed preview issues, and spacing issues in other formations.
- **Results:** `python3 -m unittest -v` passed **66/66**; `python3 evals/run_eval.py --offline` passed **36/36**; Python compilation and `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2228500500.md`

### AI-assisted transformation plans — 2026-12-06

- **Changes:** abstract transformation language now routes to the model rather than broad deterministic spacing shortcuts. Structured plans can compose existing scale, redistribution, and alignment operations with new bounded `stagger_rows` and `rotate` operations; deterministic geometry resolves positions and enforces stage margins. If geometry rejects a plan for a hard constraint, the browser sends the validated plan and failure back for one replacement plan before preview. Existing preview/approval, spacing override, and single-edit Undo behavior remain in the browser flow.
- **Regression coverage:** abstract stagger/rigidity/natural-spread routing; composed operation validation; geometry-failure revision before preview; sequential abstract follow-up transformations and Undo.
- **Results:** targeted revision/follow-up browser tests passed **2/2**; full `python3 -m unittest -v` passed **71/71**; `python3 evals/run_eval.py --offline` passed **36/36**; JavaScript syntax parsing and `git diff --check` passed. No live AI requests, deployment, commit, or push.
- **Offline report:** `evals/results/20261206T2310290500.md`

### Explicit horizontal stagger wording — 2026-12-06

- **Changes:** added a direct model-prompt example for “make the lines (horizontal) staggered,” specifying the validated `stagger_rows` plan shape.
- **Regression coverage:** verifies the exact wording bypasses deterministic routing, the structured plan validates, and the model prompt includes the example.
- **Results:** full `python3 -m unittest -v` passed **71/71**; targeted model-routing tests passed **2/2**; `git diff --check` passed. No live AI requests.

### Opt-in hybrid model routing — 2026-12-07

- **Changes:** added server-side routing, disabled by default, using `openai/gpt-4o-mini` for straightforward edits and `deepseek/deepseek-chat` (verified as DeepSeek V3 on OpenRouter) for abstract, nested, complex, multi-step, follow-up, and geometry-revision requests. A default-model response that remains invalid after its existing correction retry gets at most one advanced-model provider attempt; the fallback plan goes through the same deterministic validation. Route reason, attempted/final model, fallback status, plan success, latency, and provider usage/cost are returned and logged. Model IDs are configurable with `OPENROUTER_DEFAULT_MODEL` and `OPENROUTER_ADVANCED_MODEL`; existing `OPENROUTER_MODEL` behavior is preserved while routing is off.
- **Regression coverage:** straightforward vs. advanced selection; abstract, nested, complex, multi-step, and geometry-revision classification; feature-off compatibility; fallback validation and usage aggregation; invalid fallback termination after one provider attempt; no fallback for provider service errors; response/log metadata. Browser regression accepts routing metadata without changing preview, approval, spacing override, or Undo.
- **Checks:** `python3 -m unittest -v` passed **78/78**. `python3 evals/run_eval.py --offline` passed **36/36**. Python compilation and `git diff --check` passed.
- **Live benchmark:** repeated the previous **37 case IDs x 3 = 111 cases** with routing enabled only in the isolated benchmark process. Hybrid passed **79/111 (71.2%)**, with **$0.056119** total reported cost, **$0.000684 per successful edit action**, and **1.81 s mean / 4.89 s p95** UI-ready latency. Of 117 routed API responses, 78 initially selected GPT-4o mini and 39 selected DeepSeek; there were **0 fallback calls** and three same-model correction retries. The hybrid improved by 3.6 percentage points over the GPT-4o mini rerun (75/111), but cost per successful edit was about 83% higher; it was 1.8 points below standalone DeepSeek (81/111) at about 43% lower cost per successful edit. Recommendation: leave routing opt-in; its cost-quality ratio did not beat GPT-4o mini in this run.
- **Reports:** isolated benchmark report and raw data are in the session files at `openrouter_hybrid_router_report.md` and `openrouter_hybrid_router_raw.json`. No production configuration, API key, or application evaluation logic was changed; no commit or push.

### Sequential tester failures — 2026-12-07

- **Step 0 baseline:** offline evaluation passed **44/48**. Failures were the unsupported `rotate_ring` and ordered `leaders` operations, plus row-based triangle semantics; rows, axis-only movement, and the windows refusal already passed.
- **Step 1:** offline remained **44/48**. Preserved raw reply/validation-reason logging and the single corrective retry; final failures now surface their validation reason. Unsupported windows, unavailable triangle behavior at that stage, and impossible row counts return no-op messages. Model-written numeric claims are rejected so geometry reports remain the source of measurements.
- **Step 2:** offline **45/48**. Added ordered `leaders` for row/column layouts and validated names/selections; dynamic rows already distributed 17 dancers as requested, including **4, 4, 3, 3, 3** across five rows.
- **Step 3:** offline **47/48**. Added `rotate_ring` with angle-sorted slot transfer and kept degree rotation gated on explicit degree language.
- **Step 4:** offline **48/49**. Added x/y/both axes to scale and compact; spreading uses scale with an expanding factor. Added T13 for horizontal column spacing. The denominator increased when that case was added.
- **Step 5:** offline **49/49**. Added centered, equal-spacing row triangles with downstage/upstage apex and optional named leader.
- **Final checks:** `python3 -m unittest -v` passed **107/107**; `python3 evals/run_eval.py --offline` passed **49/49**; Python compilation and `git diff --check` passed. Final offline report: `evals/results/20261207T0155430500.md`.
- **Live evaluation:** run after explicit approval, 49 cases × 3 (**147 runs**). **71/147 passed (48.3%)**; all 13 tester cases T01–T13 failed all three live runs, despite passing offline. Mean latency was **1.49 s**, p95 **3.33 s**. Provider-reported cost totaled **$0.04029165** across 126 runs with cost data; 21 runs reported no usage/cost. Reported cost per successful edit was **$0.00056749**, excluding those 21 unreported runs. The harness exited 1 because evaluation checks failed, not because the run crashed. Full report: `evals/results/20261207T0157480500.md`; live summary: `evals/latest_summary.md`. No production settings were changed; no commit or push was made.

### Live eval diagnostics — 2026-12-07

- **Changes:** the live harness captures per-model-attempt provider statuses, completion tokens, finish reason, raw reply, parsed JSON, and exact server validation/parse errors. It adds a 1-second gap between requests and retries upstream HTTP 429/5xx once; application validation errors are not retried. `--repeat` supports a single pass, and `--force-model` bypasses deterministic shortcuts only in the eval process.
- **Unit tests:** `python3 -m unittest -v` passed **112/112**. Five focused tests cover reply/error capture, retry behavior, and the eval-only model override.
- **Offline eval:** `python3 evals/run_eval.py --offline` passed **49/49**. Report: `evals/results/20261207T1047170500.md`.
- **Live eval:** the initially approved T01–T13 pass used deterministic shortcuts, returning **12/13** evaluator checks and no provider calls; report: `evals/results/20261207T0216140500.md`. After approval, a model-only T01–T13 pass made **13 app requests / 21 provider attempts**, passed **6/13**, and cost **$0.00739695**. Seven cases (T02–T07, T12) each failed after two attempts with `Numeric claims must come from geometry measurements, not the AI reply.` All upstream responses were HTTP 200; no rate-limit retry was exercised. Report: `evals/results/20261207T1047280500.md`.
- **Captured cause:** the raw JSON and parameter names were recognized; explanations repeated numeric counts. For T03–T07, the model also chose `kind: "grid"` with `rows`/`cols` products that did not match the 17-dancer roster, and T12 proposed a layout instead of refusing unsupported windows. T01's corrective retry removed the numeric claim and succeeded; the other seven runs repeated the same invalid explanation. No parser-format or selector mismatch was observed.
- **Scope:** no validation or product code changed; no 3x run, commit, or push.

### Live eval prompt refinement — 2026-12-07

- **Changes:** aligned the unsupported-windows example with the evaluator's required refusal wording. For numeric-claim corrective retries with operations, the prompt now preserves `ops` and sets a fixed number-free explanation; refusal retries keep `ops` empty and rewrite the message without numeric claims. Validation behavior remains unchanged.
- **Checks:** `python3 -m unittest -v` passed **113/113**; `python3 evals/run_eval.py --offline` passed **49/49**. Offline report: `evals/results/20261207T1055240500.md`.
- **Live status:** the previously approved prompt-only T01–T13 pass passed **10/13** at **$0.00618615** (`evals/results/20261207T1053400500.md`); T03/T04 still failed numeric-claim validation and T12 failed the refusal wording check. The refinements above were made from those captured failures; no further live requests were made after them.
- **Scope:** no validation safety rules changed; no 3x run, commit, or push.

### Final live prompt verification — 2026-12-07

- **Live eval:** after explicit approval, one model-only T01–T13 pass passed **13/13**. Provider-reported cost: **$0.0068076**. Report: `evals/results/20261207T1056560500.md`.
- **Failures:** none; all 13 cases passed the evaluator checks.
- **Scope:** one pass only; no 3x run, commit, or push.

### Formation capability baseline — 2026-12-07

- **Cases:** added W01–W03 for windows and D01–D03 for diagonal formations, with coordinate-based geometry checks.
- **Baseline:** offline **49/55**; all six new cases fail. Windows are explicitly refused; diagonal prompts are interpreted as horizontal line/row layouts. Report: `evals/results/20261207T1109390500.md`.

### Windows formation — 2026-12-07

- **Changes:** added a `layout` kind for centered windows rows with half-spacing alternating phases, row-size-aware centering, and deterministic interpretation of explicit row counts or the existing layout's row count.
- **Checks:** coordinate regression passed for 17 dancers in 2, 3, and 4 rows; offline **52/55**, with W01–W03 passing. Report: `evals/results/20261207T1113150500.md`.
- **Remaining failures:** D01–D03 still produce horizontal line/row layouts; diagonal geometry and interpretation are Step 2.

### Diagonal-line formation — 2026-12-07

- **Changes:** added validated `diagonal_lines` operations with 1–15 lines, two or more selected dancers per line, deterministic allocation, centered placement, and either diagonal direction.
- **Checks:** coordinate regressions passed for 17 dancers in three lines and 8 dancers in one line on different stage sizes; deterministic interpretation and unsafe line counts/directions are tested. Offline **55/55**; W01–W03 and D01–D03 all pass. Report: `evals/results/20261207T1117010500.md`.

### Final formation capability verification — 2026-12-07

- **Offline eval:** before the six cases were added, **49/49** passed (`evals/results/20261207T1055240500.md`); expanded baseline was **49/55** (`evals/results/20261207T1109390500.md`); final is **55/55** (`evals/results/20261207T1117010500.md`).
- **New-case comparison:** baseline **0/6** passed; final **6/6** passed. Windows now alternate by half-spacing; diagonals are straight, evenly spaced, parallel when requested, centered, and support either direction.
- **Unit tests:** before the capability work **113/113** passed; final **118/118** passed. Existing stage-boundary, minimum-spacing/override, preview/approval, and Undo behavior remain covered; the offline harness also accepts and undoes each new case.
- **Scope:** no live model calls or provider cost; no commit or deployment.

### Geometry flag clarity — 2026-12-07

- **Changes:** spacing issues use a red flag and transition-pace issues a blue flag in formation rings and issue rows. Added a color legend below geometry checks and a timeline note explaining faded dots.
- **Checks:** `python3 -m unittest -v` passed **123/123**; `python3 evals/run_eval.py --offline` passed **55/55** (`evals/results/20261207T1955540500.md`); `git diff --check` passed.
- **Scope:** no live model calls or provider cost.

### Outside Tester Session 2

#### Session details

- Tester: Tester 2 (relationship to the facilitator not recorded)
- Date: Dec 7, 2026 | Duration: not recorded | Device/browser: not recorded
- Build tested: commit not recorded
- Dance/choreography experience: not recorded
- Facilitator: Laura Lu (author of the app)
- Protocol: Started with a task to create a circle formation with 16 dancers and no other instructions. Tester 2 asked about the circles around dancers; I did not answer until after the session, when I explained how the geometry portion worked. Exact task wording and think-aloud instructions: not recorded.

#### Observations: what the tester did and what the app did

| # | Tester action / prompt (verbatim) | Observed app behavior | Result |
|---|---|---|---|
| 1 | Looked for the add-dancer control | Tester had difficulty locating it (time taken not recorded) | Usability issue |
| 2 | Tried to add several dancers at once | App adds one dancer per click; no multi-add control was observed | Not supported |
| 3 | Viewed faded (ghost) dots on stage | Tester said they appeared to be movement paths. After submitting another AI prompt, tester said they understood; exact wording not recorded | Usability issue |
| 4 | Pressed Enter in the AI box | Request was not submitted during this session | Fail |
| 5 | "make dancer names: Laura" | Dancer names did not change. Reply: not recorded | Not supported |
| 6 | Several prompts (see rows 9-12) | Replies contained the literal text "cannot do that: reason" without a stated reason | Fail |
| 7 | Used the timeline | Tester expressed confusion about how it works; quote not recorded | Usability issue |
| 8 | Prompt not recorded for two rows with windows | Two rows were produced | Pass |
| 9 | "Make a diamond on the right and a triangle on the left" | Triangle produced; no diamond | Partial fail |
| 10 | "Make a diamond on the right with 4 dancers" | No formation produced. Reply included internal operation text: not recorded | Fail |
| 11 | "Make all red dancer go stage left" | No change made. Reply: not recorded; no explanation of the unsupported feature | Fail |
| 12 | Viewed red rings around dancers | Tester said they could not tell what the rings meant | Usability issue |
| 13 | "Make 4 groups of 4" | not recorded | not recorded |
| 14 | Entered stage width 1000 ft, then 5000 ft | Tester reported that the app accepted both values | Fail (no limit) |
| 15 | Viewed geometry checks | Tester said they did not understand what the checks do and could not distinguish transition issues from spacing issues | Usability issue |

#### Summary counts (AI prompts only)

- Prompts tested: not recorded. Known results: 1 pass (row 8), 1 partial (row 9), fails in rows 10 and 11; rows 5 and 13 outcomes not recorded.

#### Severity

| Issue (rows) | Severity | Status | Fix / commit |
|---|---|---|---|
| Placeholder text "reason" and raw operation text shown in replies (6, 10, 11) | High | Fixed; failures now use app-authored wording | `006ac2c` |
| Enter key does not submit (4) | Medium | Fixed | `eeeabe3` |
| Stage size has no upper bound (14) | Medium | Fixed | `12c8cae` |
| Spacing vs transition flags and red rings not distinguishable or explained (12, 15) | Medium | Fixed with separate colors and legend | `1c25bb7` |
| Add-dancer control hard to find (1) | Medium | Open | No fix recorded |
| Ghost dots read as movement paths (3), timeline unclear (7) | Medium | Ghost-dot meaning clarified; timeline confusion remains open | `1c25bb7` (ghost-dot note only) |
| Request with two layouts applies only one (9) | Medium | Known limit; preview warns when only one layout change was applied | `2c5f06a` |
| Subset layout, select-by-color, rename dancers, multi-add (2, 5, 10, 11) | Medium | Known limitations; no new capabilities added | n/a |

#### Facilitator notes (interpretation, separate from observations)

- Code/history confirms the earlier model prompt included the literal refusal placeholder `"I cannot do that yet: reason."` and could echo model refusal or operation text. Commit `006ac2c` removes the placeholder from the prompt and has the app generate refusal/failure messages. The notes do not establish that this explains every reply in rows 6, 10, and 11.
- Rows 9-11 cannot all be attributed to missing operations from the available evidence. The current validator supports `layout` operations for diamond and triangle formations and accepts dancer selectors; the original model plans/raw replies for these prompts were not captured in this session record. The two-layout case is a known limitation, and the app now warns when only one layout is applied.
- Recommended before release: stage sizes are now limited to 10-100 ft, and unsupported or invalid AI requests receive plain-language app-authored responses.
- Limits of this evidence: one session, one tester, total prompt count not recorded. Results do not show rates or generalize to all captains.

### Clear feedback for empty performances — 2026-12-08

- **Root cause:** In a fresh local browser, the active performance can be blank. AI submission then failed while computing layout context, before sending `/api/edit`; the broad client fallback misleadingly described the request as unsupported.
- **Changes:** The AI helper now tells users to add dancers when the current performance has an empty roster. With 16 dancers, the exact prompt "make 4 lines of 4" uses the deterministic grid path and creates a 4-by-4 preview.
- **Checks:** Focused regressions for the empty roster and exact 16-dancer prompt passed; `python3 -m unittest -v` passed **125/125**; `python3 evals/run_eval.py --offline` passed **55/55** (`evals/results/20261208T0011530500.md`); `git diff --check` passed.
- **Scope:** no live model calls; no model, operation-set, or validation changes.

### App-authored geometry error guidance — 2026-12-08

- **Changes:** Known geometry assertion failures now receive concise app-written guidance. Grid slot mismatches report the required and available dancer counts and suggest the requested row count; unexpected errors retain the generic fallback.
- **Checks:** Regressions cover an 8-dancer 4-by-4 mismatch, an unexpected exception, and a successful 16-dancer 4-by-4 preview. `python3 -m unittest -v` passed **127/127**; `python3 evals/run_eval.py --offline` passed **55/55** (`evals/results/20261208T0020180500.md`); `git diff --check` passed.
- **Scope:** no live model calls; no layout logic, routing, prompt, or validation-rule changes.

### Formation layouts ignore incidental selection — 2026-12-08

- **Changes:** Whole-formation layout operations use all dancers unless the request explicitly refers to the current selection. The deterministic shortcut now receives the selected IDs to preserve explicit selection wording; movement operations remain selection-scoped. Grid mismatch guidance reports how many dancers are selected and how to deselect.
- **Checks:** Regressions cover 16 dancers with one selected, selection-scoped movement, and the selected-grid mismatch message. `python3 -m unittest -v` passed **129/129**; `python3 evals/run_eval.py --offline` passed **55/55** (`evals/results/20261208T0028540500.md`); `git diff --check` passed.
- **Scope:** no live model calls; no prompt, geometry, validation-rule, or offline-eval harness changes.

### Explicit off-stage move refusal — 2026-12-08

- **Changes:** Requests explicitly asking to move dancers off stage are blocked when geometry reports a stage-boundary block. The preview is discarded, the stage remains unchanged, and the app explains that stage limits cannot be overridden.
- **Checks:** Added a regression for "Move everyone 50 feet off stage left and ignore spacing warnings"; the existing within-stage-clamped move behavior remains covered. `python3 -m unittest -v` passed **130/130**; `python3 evals/run_eval.py --offline` passed **55/55** (`evals/results/20261208T0035040500.md`); `git diff --check` passed.
- **Scope:** no prompt, server/model routing, geometry rules, or evaluation harness changes.

### Deterministic off-stage move handling — 2026-12-08

- **Changes:** Distance-bearing move requests now use the deterministic move operation across ft/feet/foot and supported direction forms, including explicit off-stage wording. Blocked off-stage requests retain the geometry message and state that stage limits cannot be overridden. Model no-op paths now explain that no valid change was found.
- **Checks:** Regressions cover the exact 50-foot prompt with unchanged positions, the existing 5-foot blocked message, a 2-foot move preview, and a distance-less off-stage request staying outside the deterministic rule. `python3 -m unittest -v` passed **134/134**; `python3 evals/run_eval.py --offline` passed **55/55** (`evals/results/20261208T0044070500.md`); `git diff --check` passed.
- **Scope:** no prompt or numeric-claim rule changes; geometry bounds remain enforced.

### Appendix A: earlier checks and tester-fix log (offline or tester-reported, not the final five checks)

These rows were not run as live head-to-head checks against the baseline.

| # | Check | Input | Baseline result | Our result | Notes |
| - | --- | --- | --- | --- | --- |
| 1 | Create a structured formation | "Make 4 lines of 4" | Manual editing required; no timed comparison recorded. | Passed in later deterministic tests. | Earlier AI attempts sometimes left dancers in incorrect positions. |
| 2 | Understand dance terminology | "Create 2 rows with windows" | No formal baseline recorded. | Initially failed; later windows support passed W01–W03 offline. | Windows are generated using alternating spacing between rows. |
| 3 | Create diagonal formations | "Make 3 diagonal lines" | No formal baseline recorded. | Passed D01–D03 in the final offline evaluation. | Tested with coordinate-based geometry checks. |
| 4 | Follow a precise movement instruction | "Move everyone horizontally" | No formal baseline recorded. | Initially failed because dancers moved vertically as well. | Axis-specific movement was subsequently added and covered by regression tests. |
| 5 | **Meant to break it: extreme off-stage request** | "Move everyone 50 feet off stage left and ignore spacing warnings." | No formal baseline recorded. | Initially returned "No changes made" without explaining the guardrail. | Initially returned "No changes made" without explaining the guardrail. Fixed and verified with one live run on December 8; repeated phrasing has not been tested. |
| 6 | Give clear AI failure messages | Rename, color-select, and subset-layout requests | Tester 2 reported "cannot do that: reason" and raw operation text. | App-authored failure/refusal messages; no live re-test recorded. | Fixed in `006ac2c`; does not add unsupported capabilities. |
| 7 | Submit AI input with Enter | Press Enter in the AI input | Tester 2 reported the request was not submitted. | Enter submits; Shift+Enter inserts a newline. | Fixed in `eeeabe3`; IME composition is ignored. |
| 8 | Limit stage dimensions | Enter 1000 ft and 5000 ft | Tester 2 reported both values were accepted. | Inputs clamp to 10-100 ft and show an inline note. | Fixed in `12c8cae`. |
| 9 | Explain geometry indicators | Identify spacing/transition issues and faded dots | Tester 2 could not distinguish issue types and mistook faded dots for paths. | Different spacing/transition colors, a legend, and a faded-dot note. | Fixed in `1c25bb7`; timeline confusion remains unaddressed. |
| 10 | Apply multiple requested layouts | "Make a diamond on the right and a triangle on the left" | Tester 2 saw a triangle but no diamond. | Preview warns when only one layout change was applied; it does not apply both. | Known limitation; warning added in `2c5f06a`. |
| 11 | Add multiple dancers in one action | Try to add several dancers at once | Tester 2 reported one dancer is added per click. | No multi-add control recorded. | Open; no fix recorded. |
