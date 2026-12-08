# Blockr

> **One line:** AI-assisted stage-blocking for dance team leaders and choreographers to create and adapt performance formations.

- **Team:** ll5353 (solo)
- **Product Page:** `https://gen-ai-lab-f26.github.io/gen-ai-final/`
- **Live app or demo:** https://blockr-j358.onrender.com

## Start here

1. **Turn on your Product Page:** Settings → Pages → Deploy from a branch → main → /docs → Save. About a minute later it's live at the address above.
2. **Add your teammates:** Settings → Collaborators and teams → Add people, with the Write role.
3. **Start [`INTENT.md`](./INTENT.md) during Week 5 (November 24):** who it's for, their workflow today, and your riskiest assumption.
4. **Build the smallest version that runs on a real case,** and start testing it early.
5. **Log your checks and testers in [`TEST_LOG.md`](./TEST_LOG.md) as you go,** not the night before.
6. **Keep your Product Page current** in [`docs/index.md`](./docs/index.md). It's plain text: replace everything in [brackets].

## Make your commits count

Everyone on the team commits to this repo on at least two different days every week. It's part of your own grade. Git only knows a commit is yours if it knows who you are, so run this once in your cube or on your laptop, with your own name and the email on your GitHub account:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

If GitHub keeps your email private, use the noreply address it shows under Settings → Emails. Commits you make on GitHub's website count automatically.

## The easiest way to edit

You don't need to install anything. On GitHub, open a file, press the pencil to edit it, then press **Commit changes**. Your Product Page updates about a minute later.

To add your screenshot, open the `docs` folder, choose **Add file → Upload files**, and upload a picture named `demo.png`. It replaces the placeholder.

## Let your agent help

Clone this repo into your cube or onto your laptop, start your agent (Pi, Claude Code or Codex) inside the folder, and try:

- "Read INTENT.md and TEST_LOG.md, then fill in docs/index.md. Don't make anything up: leave a [bracket] wherever we don't have the answer yet."
- "Show me what changed, write a short commit message that says why, then commit and push."

## What's in this repo

| File | What it's for | Hand in? |
| --- | --- | --- |
| [`docs/index.md`](./docs/index.md) | Your public Product Page: pitch, demo, evidence | Its link |
| [`INTENT.md`](./INTENT.md) | Your one-page product brief | Yes |
| [`TEST_LOG.md`](./TEST_LOG.md) | Baseline, five checks, testers, fixes | Yes |
| [`AGENTS.md`](./AGENTS.md) | The rules your agent reads first | |
| [`.env.example`](./.env.example) | Where API keys go. Your real `.env` stays off GitHub. | |

The [Final Project brief](https://www.icerynk.com/c/fa26-tech-ub-41-7w2-001/content/final-project-ai-product-and-demo) in Icerynk has the rubric and the submission box.

## Working from your cube or laptop

```bash
git clone https://github.com/gen-ai-lab-f26/<your-repo>.git
cd <your-repo>
```

Pull before you start (`git pull`), commit when something works, and push when you're done (`git push`). Pushing from your cube asks for your GitHub username and a password: use a personal access token (GitHub → Settings → Developer settings → Personal access tokens), never your GitHub password. Treat the token like a password and keep it out of the repo.

## Running locally

The backend uses only Python's standard library. Copy `.env.example` to `.env` and set
`OPENROUTER_API_KEY` there. `OPENROUTER_MODEL` is optional and defaults to
`openai/gpt-4o-mini`.

The hybrid router is opt-in: `BLOCKR_AI_ROUTING_ENABLED` defaults to `false`.
When enabled, `OPENROUTER_DEFAULT_MODEL` selects the straightforward-request
model and `OPENROUTER_ADVANCED_MODEL` selects the advanced-request/fallback
model; the defaults are GPT-4o mini and `deepseek/deepseek-chat`. With routing
disabled, the existing `OPENROUTER_MODEL` setting remains in effect.

```bash
python3 server.py
```

Open `http://127.0.0.1:8000`. Run the backend checks with:

```bash
python3 -m unittest -v
```

Read the [AI edit logic documentation](./docs/ai-logic.md).

## Render tester deployment

The project includes a Render Blueprint in `render.yaml`. It uses the Python
standard library, so no dependency installation is needed. The service starts
with `python3 server.py`; locally it continues to bind to `127.0.0.1:8000`,
while Render sets `HOST=0.0.0.0` and provides `PORT`.

When creating the Render service, set `OPENROUTER_API_KEY` and
`BLOCKR_ACCESS_CODE` (a randomly generated value of at least 16 characters) as
secrets in the Render dashboard. Do not put their
values in `render.yaml`, `.env.example`, or Git. The tester passcode is HTTP
Basic Auth and protects the app and edit API; give it only to invited testers.
`OPENROUTER_MODEL` defaults to `openai/gpt-4o-mini`.

The hybrid router remains disabled unless `BLOCKR_AI_ROUTING_ENABLED=true` is
set in the service environment. Configure its model IDs with
`OPENROUTER_DEFAULT_MODEL` and `OPENROUTER_ADVANCED_MODEL` only after verifying
the routing benchmark.

Formations are saved in each tester's browser storage, not in Render. Testers
on separate computers or browser profiles have separate workspaces; data is
not shared between them. The Free web service sleeps after 15 idle minutes,
so its first request after idle may take about a minute. Use a paid instance
if a warm, consistently available service is important.
