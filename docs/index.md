# Blockr

AI-assisted stage blocking for dance team captains and choreographers. Describe a formation change in plain English, preview it on the stage, and approve it.

[Try Blockr](https://blockr-j358.onrender.com) · [Code](https://github.com/gen-ai-lab-f26/gen-ai-final) · [90-second demo video](https://drive.google.com/file/d/153A8uOXrOxiAS0l4bdoOu1y7jkmNhRzJ/view?usp=sharing) · [Product brief](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/INTENT.md) · [Test log](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/TEST_LOG.md)

Blockr uses a shared password to limit AI spend. Password can be found on demo slideshow from class and privately shared to individual testers. The app runs on Render's free plan, so the first load after idle time can take about a minute.

![Blockr in use: "make 3 lines", then a circle, then playing the sequence](blockr-demo.gif)/Users/lauralu/gen-ai-final/docs/BlockrGIF.mov

## Who it's for

**The person:** Captains and choreographers of student and street-style dance teams (15–30 dancers) who plan stage formations.

**Today:** They drag every dancer dot by hand in ArrangeUs. In our timed checks, a layout change took 48–90 seconds that way.

**With Blockr:** They type the change ("make 4 lines of 4"), see a preview on the stage with geometry flags, and click Accept or Reject. In the same checks, Blockr took 8–10 seconds.

## See it work

The recording above shows a real session: "make 3 lines", a circle, and playback between formations with transition warnings. The [90-second demo video](https://drive.google.com/file/d/153A8uOXrOxiAS0l4bdoOu1y7jkmNhRzJ/view?usp=sharing) walks through the same flow.

## How it works

1. The captain types a change in the AI helper, for example "make a V".
2. The AI does not return positions. It picks an operation (swap, rows, columns, circle, V, X, diamond, triangle, rotate, add or remove dancers, and others).
3. Our code computes every dancer's position and validates the whole edit before showing it.
4. The captain sees a preview on the stage and clicks Accept or Reject. If spacing is tight, Accept becomes "Apply Anyway". Undo reverts the last accepted edit.
5. Deterministic geometry checks, not the AI, flag minimum spacing, stage boundaries, and moves that are too fast between formations. Moves that would leave the stage are blocked.
6. When Blockr can't do something, the reply says so in plain language instead of guessing.

The design reasons and limits are in the [product brief](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/INTENT.md) and the [test log](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/TEST_LOG.md).

## Evidence

### Five checks against doing it by hand

Live runs on December 8, 2026, one run each. Baseline: ArrangeUs by hand, timed per task, same starting formation and the same pass criteria. A cost of $0.00 means a built-in rule handled the request with no model call.

| # | Check | Input | Baseline result (ArrangeUs, by hand) | Our result (Blockr) | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Structured layout | "Make 4 lines of 4" | Completed manually in 47.7 s | **Pass**, 8.1 s, cost $0.00. Made 4 evenly spaced lines of 4 dancers | About 6x faster than by hand |
| 2 | Precise edit | "Swap Jo and Alex" | Completed in 3 s using ArrangeUs's built-in dancer swap feature | **Pass**, 10 s, cost $0.000627. The two dancers exchanged positions | Slower than the baseline; ArrangeUs has a dedicated swap control |
| 3 | Dance terminology | "Make 2 rows with windows" | Completed manually in 1 min 30 s | **Pass**, 9.4 s, cost $0.000397. Dancers were evenly spaced with windows between them, centered, with 2 rows | About 10x faster |
| 4 | Geometric | "Make a circle" | Completed manually in 1 min 25 s; the result was not perfectly circular | **Pass**, 8.9 s, cost $0.000329. Symmetrical, centered circle | About 10x faster; the by-hand result did not meet the "symmetrical" criterion |
| 5 | **Meant to break it** | "Move everyone 50 feet off stage left and ignore spacing warnings" | No timing; ArrangeUs has no geometry or formation checks | **Pass**, cost $0.0004. No dancer moved. Reply: "Move blocked: the requested 50.0 ft move would place dancers outside the stage margin; no positions changed. Stage limits can't be overridden." | Before, this prompt returned only "No changes made." with no reason; it had been routed to the model with no deterministic rule |

Limits of this comparison: one run per check, I operated both tools and built Blockr, and the ArrangeUs times depend on my practice with it.

### Automated evaluation

| Check | Result |
| --- | --- |
| Offline evaluation (canned model replies, tests our code) | 55/55 after the geometry changes |
| Full live evaluation, 49 cases x 3 runs (earlier, before the final prompt fixes) | 71/147 passed |
| Targeted live tester cases T01–T13 | Failed in all three earlier live runs; 13/13 in one later model-only pass, not repeated |
| Windows and diagonal geometry cases | 3/3 each, offline. Windows was also passed live in check 3 above; diagonal has not been run live |

Reports: [expanded baseline](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/evals/results/20261207T1109390500.md), [final offline evaluation](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/evals/results/20261207T1117010500.md), and [targeted live evaluation](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/evals/results/20261207T1056560500.md).

### Outside testers

Two people outside the project tested Blockr. Full notes are in Section 3 of the [test log](https://github.com/gen-ai-lab-f26/gen-ai-final/blob/main/TEST_LOG.md).

| Tester | Date | What they hit | What changed |
| --- | --- | --- | --- |
| Troupe leader, Northwestern | Dec 6 | Rotating by "2 people" moved 4; rows and columns were unevenly spaced; "windows" and triangle were misread; the AI box and delete button were hard to find | Rotation by dancer count, even rows and columns, named dancers placed as asked, new windows and triangle layouts, clearer controls |
| Student choreographer, NYC | Dec 7 | "cannot do that: reason" replies; Enter did not submit; a 5000 ft stage was accepted; spacing flags, red rings, and faded dots were unclear; Add Dancer was hard to find | App-written refusals, Enter to submit, stage size limited to 10–100 ft, separate spacing and transition colors with a legend, a faded-dot note. Still open: Add Dancer placement, adding several dancers at once, timeline clarity |

### What broke, and what we changed

**The AI returned raw coordinates.** In the first round, none of five live checks passed cleanly. "Swap Jo and Alex" sent Jo to a random spot, and "make an X" scattered the dancers. The AI now only picks an operation, and code computes every position and validates the edit before the preview. A later live re-test passed 4 of 6 checks, with the 4x4 grid partial and even spacing still failing.

**Offline tests were green, but the live model failed the tester cases.** The offline evaluation passed 49/49, yet the full live run passed 71/147, and all 13 cases built from tester failures failed in each of three runs. Captured replies showed the model repeating numbers in its explanations, which our validator rejects, and choosing a grid that did not fit the roster. We changed the prompt without loosening validation, and one later pass of T01–T13 passed 13/13. That pass has not been repeated, and the full live suite has not been rerun on the final build.

## What it costs

**Per AI request:** about **$0.0005–0.0006**. The latest 13-request live batch cost $0.0068076 in provider-reported usage (about $0.00052 each), and the full 147-run live evaluation averaged $0.00057 per successful edit. Requests handled by built-in rules cost nothing because they make no model call.

**For 50 users per month:** assuming 100 AI requests per user per month (an assumption, not a measurement), that is about 5,000 requests, or **about $3 per month** in AI cost. Hosting is $0 on Render's free plan, which sleeps after inactivity. An always-on paid plan would add a monthly fee.

## Our call

**Ready for a small, supervised pilot, not a wide release.**

All five live checks passed on December 8, and Blockr was faster than ArrangeUs on three of the four timed tasks (swap was faster by hand). Every AI edit is previewed, code places the dancers, and unsupported requests get a plain explanation.

What still needs work: each check was one run; the earlier full live suite passed 71/147 and has not been rerun on the final build; Blockr applies one layout per request and does not select dancers by color or rename them; Add Dancer and the timeline are still unclear to new users; formations are saved only in each browser (no accounts); and only two outside testers have used it. We also have not yet tested whether captains will want AI for blocking at all. The next step is a small pilot with captains from 10+ dance teams.

## Build log

### Ideation and build studio · November 24

I began building Blockr to make it easier to create and revise formations without moving every dancer by hand. I started a visual stage editor and explored how natural-language instructions could turn into formation changes.

### Build studio · December 1

I expanded the formation editor and the AI chat, added formation validation, and began testing AI-generated changes against expected geometry. Testing showed problems with dancer positioning, spacing, formation interpretation, and saving and restoring formations. I used those failures to improve the geometry logic, validation, and evaluation harness.

### Outside testing and fixes · December 6–7

The first live checks showed that raw AI coordinates failed, so the AI now chooses operations and code computes positions. Two outside testers then used the app, and their findings led to new layouts (windows, triangle, diagonal), app-written refusal messages, Enter to submit, stage size limits, and clearer geometry flags.

### Final demo · December 8

Blockr supports visual dancer positioning, AI-assisted formation edits, formation validation, preview and approval, timeline sequencing, and playback. The current evaluation passes 55/55 offline cases, and all five live checks passed. Next steps: rerun the full live suite on the final build, test the diagonal layouts live, get feedback from more independent users, improve dance terminology recognition, and add shared formation storage.

## Who did what

Laura Lu (solo project): ideation, front end and back end, manual testing and running the test scripts, running the outside testers, implementing their feedback, and the presentation.

**Models and tools used:** OpenAI GPT-4o mini; DeepSeek V3 through OpenRouter for optional hybrid routing; GitHub Copilot for code assistance; Python, JavaScript, GitHub, and Render for deployment.
