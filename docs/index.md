# Blockr

AI-assisted stage blocking for dance team leaders and choreographers who need to create, revise, or adapt performance formations when dancers are missing.

[See it work: screenshot or GIF pending] · [Try Blockr: link pending] · [Code: repository link pending]

## Who it's for

**The person:** Dance team leaders and choreographers planning or editing performance formations.

**Today:** Choreographers may spend hours manually dragging 15–25 dancer dots in ArrangeUs when revising formations or adapting them for missing dancers.

**With Blockr:** A choreographer requests a formation edit, reviews suggested adjustments on a stage canvas, and makes or approves the changes there. The app is designed to help them revise formations faster while seeing geometry issues before approval; time savings have not yet been measured.

## See it work

[Add a screenshot or GIF of Blockr running on a real case.]

[90-second demo video: link pending]

## How it works

1. The choreographer asks for a formation change in the stage-blocking web app.
2. The AI suggests structured edits to the formation.
3. Deterministic geometry checks—not the AI model—flag stage-boundary, minimum-spacing, and sprint-distance issues.
4. The choreographer reviews the proposed change and its visual geometry flags on the canvas.
5. The choreographer reviews the proposed changes and explicitly approves or cancels them before they are applied.

[AI edit logic documentation: link or file pending]

## Evidence

The manual baseline is hours spent repositioning 15–25 dancer dots. Evaluation results below distinguish live model requests from offline geometry checks; the offline checks use canned replies and do not establish live-model reliability.

| Check | Baseline | Blockr result |
| --- | --- | --- |
| Full offline evaluation | 49/49 before the six new formation cases; 49/55 when those cases were first added | 55/55 after the geometry changes |
| Windows geometry cases | 0/3 passed in the expanded baseline | 3/3 passed coordinate checks offline |
| Diagonal geometry cases | 0/3 passed in the expanded baseline | 3/3 passed coordinate checks offline |
| Targeted live cases T01–T13 | All 13 failed in each of the three runs in the earlier live report | 13/13 passed in one later model-only pass; not repeated |
| Time saved versus manual editing | Hours spent manually repositioning 15–25 dots | [Not measured] |

Reports: [expanded baseline](../evals/results/20261207T1109390500.md), [final offline evaluation](../evals/results/20261207T1117010500.md), and [targeted live evaluation](../evals/results/20261207T1056560500.md).

### Outside testers

The log contains user-provided prompts and observed outcomes, but does not record tester roles or dates, or confirm whether they were outside the team. [Add two or three outside-tester observations, including roles and dates.]

### What broke, and what we changed

In the earlier 147-run live evaluation, 71/147 runs passed and all 13 targeted tester cases failed in each of three runs. Captured replies showed numeric claims in explanations and unsupported handling of some formation requests. A prompt refinement addressed numeric-claim retries; one later T01–T13 model-only pass passed 13/13. The windows and diagonal capabilities were added and verified offline afterward; they have not been tested with live model requests.

## What it costs

**Per run:** Approximately **$0.00052 per AI request**, based on the latest 13-request live evaluation, which reported $0.0068076 in provider usage. This is an estimate from one test batch; actual cost varies with prompt complexity, retries, and model routing.

**At 50 users:** Assuming each user makes 25 AI requests per week, that is approximately 1,250 requests per week, or **$0.65 per week** in estimated AI provider costs. Hosting is separate. The current Render Free deployment may sleep after inactivity; an always-on paid hosting plan would add to the cost.

## Our call

**Ready for a small, controlled pilot.**

Blockr passes all 55 offline evaluation cases. An earlier targeted T01–T13 live pass passed 13/13 once, before the windows and diagonal operations were added. Geometry validation, preview, and approval provide safeguards around formation edits. However, the new operations have only been verified offline, live reliability has not been established through repeated runs of the latest test set, and outside-tester feedback still needs to be documented. The next step is a small pilot with independent users.

## Build log

### Ideation & build studio · November 24

The team began developing Blockr, an AI-assisted stage-blocking tool for dance team leaders and choreographers. The goal was to make it easier to create and revise formations without manually repositioning every dancer. We started building a visual stage editor and explored how natural-language AI instructions could translate into formation changes.

### Build studio · December 1

We expanded the formation editor and AI chat functionality, added formation validation, and began testing AI-generated changes against expected geometry. Testing revealed issues with dancer positioning, spacing, formation interpretation, and saving and restoring formations. We used these failures to improve the geometry logic, validation, and evaluation harness.

### Final demo · December 8

Blockr now supports visual dancer positioning, AI-assisted formation edits, formation validation, preview and approval, timeline sequencing, and playback. The current evaluation passes 55/55 offline cases and 118/118 unit tests. An earlier targeted live T01–T13 pass passed 13/13 once, before the windows and diagonal operations were added.

Windows and diagonal formation capabilities have been verified through offline geometry tests. Next steps include testing these capabilities with live model requests, gathering independent user feedback, improving dance terminology recognition, and exploring shared formation storage.

## Who did what

Laura (Solo Project) - ideation, front end and back end, manual testing & running testing scripts, monitoring testers, implement feedback, presentation

**Models and tools used:** OpenAI GPT-4o mini; DeepSeek V3 through OpenRouter for optional hybrid routing; GitHub Copilot for code assistance; Python, JavaScript, GitHub, and Render for deployment.
