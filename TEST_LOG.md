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
