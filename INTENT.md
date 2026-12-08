# INTENT.md: one-page product brief

**Product:** Blockr · **Team:** Laura Lu (solo) · **Product Page:** https://github.com/gen-ai-lab-f26/gen-ai-final · **Online Deployment:** https://blockr-j358.onrender.com

## 1. Who is it for?

- **The person:** Captains and choreographers of student and street-style dance teams (15-30 dancers) who plan stage formations and now drag every dancer by hand in ArrangeUs
- **How you'll reach them to test:** Two outside testers so far: a student-choreographer in NYC and the leader of a dance troupe at Northwestern (Dec 6-7). Next, I will email at least 10 NYU troupes (such as Pulse, Kinesis, the Ballet Company, NYU Dance Team, Asian Fusion, Diablo, and Dillagi), student troupes at nearby schools (CUNY Baruch, Rutgers, Stony Brook, Columbia), and NYC street-style teams (such as the Neighbors, Outburst, and my own team, Synchronic, whose results I will label as coming from the author's team).

## 2. Their workflow today, and with your product

- **Today (before):** Open ArrangeUs and drag dots one at a time. In our timed checks (one run each, by hand), "4 lines of 4" took 47.7 s, "2 rows with windows" 1 min 30 s, and "make a circle" 1 min 25 s, and the circle was not symmetrical.
- **With your product (after):** Type the change in plain English, for example "make 4 lines of 4." Blockr shows a preview on the stage, with geometry flags for tight spacing and fast transitions. The same three tasks took 8.1 s, 9.4 s, and 8.9 s.

## 3. Your core claim

Choreographers can revise a formation faster than manually repositioning 15–30 dots, while seeing geometry issues before approving edits. For common formation changes, a captain can get a usable arrangement in about 10 seconds with Blockr, versus 30-90 seconds by hand.

## 4. Why not just use a plain AI chat?

A plain chat can't see or edit the stage; the user would copy coordinates in and out and check the result themselves. When our AI returned raw coordinates directly, it failed most tests (for example, "swap Jo and Alex" sent Jo to a random spot). So in Blockr, the AI only chooses an operation (swap, rows, circle, V, and so on), and our code computes the positions. Deterministic checks, not the AI, report spacing and stage-edge problems.

## 5. Where a person checks the AI

Every AI edit appears as a preview on the stage. Nothing changes until the captain clicks Accept (or Reject). If the preview breaks the minimum-spacing setting, Accept becomes "Apply Anyway." Undo reverts the last accepted edit. Moves that would leave the stage are blocked, and the reply says so. The AI handles layout work; the choreographer decides what ends up on stage.

## 6. What one run costs

- **Cost per run:** About $0.0005-0.0006 per AI request. Requests handled by built-in rules cost $0 because they make no model call.
- **How you measured it:** Provider-reported cost from OpenRouter: $0.0068 for 13 live requests (about $0.0005 each), and $0.00057 per successful edit across the full 147-run live evaluation (21 runs reported no cost and are excluded). Earlier hand-run edits cost $0.00014-0.00038.

## 7. Your first 50 users

Blockr is a working prototype that is not ready for wide release yet. Therefore, the next step is feature development and more testing before broader pilot. To pilot with the first 50 users, I'd email the outreach list in Section 1, with the Product Page link and a shared password in each message. Ask each captain to pass it to the other choreographers on their team and use it to stage an upcoming performance. The shared password also limits who can spend the AI budget. Blockr is hosted on Render's free plan. Formations are saved in each browser, so there are no accounts to set up. Estimated AI cost for 50 users at an assumed 100 requests each per month: about $3 per month; hosting is $0 on the free plan.

## 8. Not building (yet)

- User accounts and cloud sync (formations are stored in each browser).
- Song and audio sync.
- Multiple layouts in one request (ex: "diamond on the right and triangle on the left" applies only one).
- Making changes to several formations at once.
- Abstract artistic requests (ex: "What formation should come next?")

## 9. Riskiest assumption

That choreographers find manually arranging dots tedious enough to turn to AI, and that the dance community, which values artistry and is often wary of AI, will accept it for blocking. We have no evidence on this yet: the two testers' notes don't record their attitude toward AI. The preview-and-Accept design is meant to keep the artistic decisions with the choreographer. Next test: ask each captain in the outreach, before they try Blockr, how long blocking takes them and whether they would use AI for it, then track whether they accept the previews. A secondary risk is reliability: the full live evaluation scored 71/147 before our final fixes.
