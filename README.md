# Intern Take-Home: Review Insights (React + Django + PostgreSQL)

**Time: 4 hours** from when you receive this. Please submit on time even if it's unfinished: a small app that works and an honest README beat a big one that doesn't start.

## The story
**Zesto** is a (made-up) food-delivery app in India. Its product manager, Priya, gets hundreds of app-store reviews a week and can't read them all. She wants to open a web page and see, in a minute:

- **what customers are talking about**: the *themes* (e.g. "Delivery") and *sub-themes* (e.g. "Delivery Time")
- **how they feel** about each one: positive or negative
- **the reviews behind each number**, so she can read them and trust it

Build her that app.

> All the data is **synthetic** (generated for this exercise). It is not real customer data.

---

## What's in this pack

| Path | What it is |
|---|---|
| `data/reviews.csv` | 300 reviews: `review_id, date, city, platform, rating, review_text` |
| `data/labels.csv` | **Our labels for those 300 reviews**: `review_id, theme, sub_theme, sentiment`. Use them to check your output. |
| `starter/` | A working skeleton: **PostgreSQL + Django REST Framework + React (Vite)** in Docker Compose. Use it, change it, or replace it. |
| `check_labels.py` | Compares your exported labels with `data/labels.csv` (standard-library Python). |

**Required stack:** React frontend, Django backend, PostgreSQL database, all started by Docker Compose. Any libraries on top are fine.

**Getting started:** copy the *contents* of `starter/` to the root of your new repo (`docker-compose.yml` must be at the repo root), then:
```bash
cp .env.example .env              # put your own LLM key in .env (never in .env.example)
docker compose up --build         # UI: http://localhost:3000   API: http://localhost:8000/api/health
docker compose exec backend python manage.py makemigrations   # after you change models; commit the files it creates
```
Code edits reload automatically (the code folders are mounted into the containers).

---

## What to build

### 1. Backend (Django + PostgreSQL)
- **Import reviews** from a CSV and store them in Postgres.
- **Find the themes.** For every review decide which theme(s) and sub-theme it is about, and the sentiment for each. You choose how: an LLM, embeddings, rules, or a mix.
  - A review can be about **several** themes ("food was cold **and** the rider was rude" → 2 themes).
  - Reviews with no real content (`"ok"`, `"👍"`, `"asdf"`) get theme `NONE`.
  - **Don't hard-code our theme list.** When we run your app, the reviews we upload include **topics that are not in `labels.csv`**. Your app should find them and name them.
- **Design your own data model and API** for whatever your UI needs. We read this part closely.
- **Write a few tests** for the parts that matter most, such as the import and the label export.

### 2. Frontend (React)
A dashboard Priya can understand **without you explaining it**:
- themes and sub-themes with review counts and positive/negative split
- **click a theme → see its reviews**
- at least **one filter** (city, platform, month or rating)
- sensible loading, empty and error states (including "no LLM key configured")

### 3. One thing you choose
Add **one feature you think Priya would want** that isn't listed above. Examples: a trend over time, "what changed this month", an "ask a question" box, exporting a report. In your README, say **why** you picked it.

---

## The API we call (keep these exact paths)
We test your app with a script, so three endpoints are fixed. Everything else is up to you.

| Endpoint | What it must do |
|---|---|
| `GET /api/health` | `200` once the app is up and the database is ready |
| `POST /api/import` | multipart form upload with the CSV in a field named `file` (same columns as `data/reviews.csv`, up to 1,000 rows). We call it **once**, on an empty database. Return any `2xx`. |
| `GET /api/export/labels.csv` | **non-200** (e.g. `202`) while themes are still being worked out; then `200` with a CSV in exactly this shape, one row per (review, theme):<br>`review_id,theme,sub_theme,sentiment`<br>`TST-00001,Delivery,Delivery Time,negative`<br>`TST-00001,Food Quality,Taste,positive`<br>`TST-00002,NONE,NONE,neutral` |

`sentiment` is one of `positive`, `negative`, `neutral`. We match your theme names to ours **by which reviews they contain**, not by spelling, so "Late delivery" vs "Delivery Time" doesn't matter.

**Optional bonus:** `POST /api/ask` with `{"question": "..."}` → `{"answer": "...", "evidence_review_ids": ["TST-00012", ...]}`. Numbers in the answer must be **computed from your database**, not guessed by an LLM. If the data can't answer the question, say so.

---

## How we will run it
1. Create `.env` from your `.env.example`, filling in the keys with ours (see "LLM key").
2. Run `docker compose up --build`. API on host port `${API_PORT:-8000}`, UI on `${WEB_PORT:-3000}` (we may change both, so keep those variables as in the starter).
3. Wait for `/api/health`, upload **300 reviews you haven't seen** to `/api/import`, and wait up to **10 minutes** for `/api/export/labels.csv`.
4. Open the UI and use it.

**The app must start even when the LLM variables are empty.** Without a key, show a clear message instead of crashing. Migrations must run by themselves on start.

## LLM key
Use **any LLM and any SDK** you like (OpenAI, Claude, Gemini, Groq etc), with your own key. Free tiers (e.g. Gemini, Groq) are fine.

So we can run your app with **our** keys:
- Read every key and setting from environment variables. **Never commit a real key.**
- List **every** variable your app needs in `.env.example`: leave the keys empty, and fill in the non-secret values (model name, base URL).
- Use the provider's **standard key name**: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or `GROQ_API_KEY`. We fill those in with our own keys.
- Using some other provider? Tell us when you submit, and we'll ask you for a temporary key.

Example `.env.example`:
```
GEMINI_API_KEY=
LLM_MODEL=gemini-3.0-flash
```

## AI coding assistants
You may use ChatGPT, Claude, Copilot, etc. In the follow-up call you will **walk us through your code and make a small change live**, so make sure you understand every line.

**Tell us what you used.** In your README, list the AI tools you used and what you used each one for. Using them is fine. Not saying so is not.

---

## What to submit (within the 4 hours)
1. A link to a **private GitHub repo** (add the user we send you). Please do not make it public. It holds your code, `docker-compose.yml` and a `.env.example` (no real keys).
2. **`README.md`** (max ~1 page). Keep it short and factual. It is our guide to your app, and it earns no marks for good writing (see "How we score"). It must cover:
   - **How to run it**, and anything we need to know that differs from the starter
   - **Product:** who uses this, what decision it helps them make, the one feature you chose (and why), and what you left out on purpose
   - **Architecture:** your data model and main endpoints, and where theme-finding runs (in the request? in the background?) and why
   - **How well it works:** import `data/reviews.csv`, export your labels and run `python3 check_labels.py my_labels.csv`. Paste the numbers and name 2 cases it gets wrong.
   - **AI tools:** which ones you used, and what for
   - **What you'd do next** with another day
3. A **screen recording, max 3 minutes** (Loom, or any video link): your app running, a theme drill-down, and your chosen feature. If something breaks on our machine, this is what we look at.

## How we score

| Part | Points | What we look at |
|---|---|---|
| **Product** | 20 | Is this useful to Priya? |
| **Architecture** | 20 | Your data model, your API, and how the work is organised |
| **Design (UI/UX)** | 20 | Can Priya get her answer at a glance? |
| **Implementation** | 25 | Theme and sentiment accuracy on our hidden reviews (scored automatically), finding the new topics, readable code with a few tests, it starts with one command |
| **Follow-up call** | 15 | Explain your choices, make a small change live |
| Bonus: `/api/ask` | +5 | 5 questions we ask it |

**About the README.** We score what your app does, not how well the README is written. A polished README earns nothing extra. A README that leaves out the points listed under "What to submit" loses marks, because we then cannot follow your app. We will ask you about your choices, such as why you picked your feature, in the follow-up call.

If `docker compose up --build` fails on our machine, it is **not** an automatic zero: we watch your recording, and may fix one small issue (with a small penalty).

Good luck, and have fun with it!
