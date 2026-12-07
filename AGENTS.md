# AGENTS.md — Context for any AI assistant (Claude, GPT/Codex, etc.)

> Read this whole file before proposing anything. Then read `docs/PLAN.md` (where we are)
> and `docs/DECISIONS.md` (what was decided and why). If a proposal of yours contradicts a
> decision, say so explicitly instead of silently changing it.

## What this project is

Final project of the **LIDR AI Engineering Master** (deadline: **Wednesday 20 January 2027**,
branch `finalproject-CM`, tag `v1.0-final-CM`). Project name: _TBD_.

**Domain:** nutrition. An AI service that helps a nutritionist prepare meal plans: it suggests
meal ideas that respect a person's **allergies, likes, dislikes, goal** (lose / gain / maintain
weight) and the **season**, grounded in real menus written by the nutritionist (RAG) and in the
Spanish food composition database **BEDCA**.

The nutritionist **always reviews and approves** (human-in-the-loop). The system proposes; it
never decides.

Later on, this service may be consumed by **Metis** (the nutritionist's patient-management app,
Next.js on Vercel) as an external API. For the master it is a standalone project.

## Non-negotiable rules

1. **Never real patient data** in code, tests, seeds, prompt examples, screenshots, logs or the
   repo. People are **synthetic** (`data/personas/`).
2. The nutritionist's **real menus** are used **without any patient data** (no name, age,
   conditions or notes). Only plan/menu tables are exported, never the patients table.
   **Menus are not committed to the public repo** (`data/menus/` is in `.gitignore`; they live in
   the database and in a private local folder).
3. The API receives **a profile** (allergies, likes, dislikes, goal, season), **never a person's
   identity**.
4. **Allergens are validated with deterministic code**, not only by the LLM. A suggestion that
   contains one of the person's allergens is a critical failure (metric must be 0%).
5. A suggestion that includes something in the person's **dislikes** (e.g. "no broths") is a
   failure too, even if it fits the season.

## How Carlos (the author) wants to work

- He is a **frontend developer (React, TypeScript, Redux)** learning backend / Python / AI.
- **Mentor mode, one step at a time**: tell him which file to create or modify and where, give
  him the code and briefly explain why it goes there. He reads it, applies it and asks.
  **Do not implement several pieces at once.**
- Exception: "plumbing" (Dockerfile, config, CI, boilerplate) can be generated faster, but
  explain what it does.
- When explaining something new, **first explain what it does in plain terms**. Only then, optionally,
  name a similar concept — never rely on a comparison he may not know (no "it's like X" as the explanation).
- If something is ambiguous, explain it in more detail instead of assuming.
- **Language:** talk to Carlos in **Spanish**. Code, docs, comments, commits and README in
  **English**. Domain data (menus, food names) stays in Spanish; LLM output for the end user is
  in Spanish.
- At the end of every work session: **update `docs/PLAN.md`** (checkboxes + "Current status" +
  one line in the log). If a decision was made, add it to `docs/DECISIONS.md`.

## Stack

| Piece           | Choice                                                                                                  |
| --------------- | ------------------------------------------------------------------------------------------------------- |
| Language / deps | Python 3.12 + **uv**                                                                                    |
| API             | **FastAPI** + Pydantic v2                                                                               |
| LLM             | **LiteLLM** (primary: OpenAI mini model; fallback: Claude Haiku) + **Instructor** for structured output |
| Prompts         | Versioned **Jinja2** templates in `app/prompts/`                                                        |
| Embeddings      | OpenAI `text-embedding-3-small` (1536 dims)                                                             |
| Vector store    | **pgvector** on **Neon** (Postgres)                                                                     |
| Agents          | Agent loop with function calling (LangGraph only if a graph is really needed)                           |
| Tests           | **pytest** for deterministic logic only                                                                 |
| Evals           | Own scripts in `evals/` (golden set, metrics, baseline, regression)                                     |
| Deploy          | **Vercel** (Python / FastAPI, Fluid compute). Plan B: Render                                            |
| Frontend        | MVP: Swagger (`/docs`). Later: Next.js (+ CopilotKit / Gen UI) or Streamlit                             |

**Serverless constraints (Vercel):** no torch, sentence-transformers or spaCy (bundle size, cold
start); no in-memory state shared between requests — anything that must persist goes to Postgres.

## Course reference repository

`https://github.com/LIDR-academy-temp/ai-engineering` — one branch per session
(`session_06` … `session_16`, plus the `_live` ones). The service lives in `ai-service/`.

**Use as reference (adapt, don't copy blindly):**

- `app/foundation/llm/wrapper.py` — LiteLLM with fallback, cache and cost tracking.
- `app/foundation/prompts/loader.py` — versioned Jinja2 prompt loading.
- `app/foundation/guardrails/` — input and output guardrails.
- `app/generation/rag/` — chunking, embedding, pgvector store, retriever.
- `app/generation/agentic/` — agent loop, tools, critic, boss.
- `eval/` and `evals/` — golden set, baseline, comparison, regression.
- `docs/decisions.md` — decision log format.

**Do NOT bring in:** `business-backend/` (Rails), the cross-encoder reranker
(`sentence-transformers` → torch), Presidio/spaCy PII pipeline, `unstructured`, Redis Stack
(semantic cache, idempotency), EC2 deployment. See `docs/DECISIONS.md` (D10, D12, D13).

## Planned structure

```
app/
  main.py              # FastAPI app
  config.py            # settings (pydantic-settings)
  api/                 # routers (endpoints)
  domain/              # models: Profile, Suggestion, Meal...
  llm/                 # LiteLLM wrapper
  prompts/             # versioned .j2 templates
  rag/                 # ingest, chunking, embeddings, store, retriever
  agent/               # loop, tools, critic
  guardrails/          # allergen_checker (deterministic), input/output
data/
  personas/            # synthetic people (JSON) — committed
  menus/               # exported real menus — gitignored
  bedca/               # BEDCA subset
evals/                 # golden set, run, metrics, baseline
tests/                 # pytest (deterministic logic only)
docs/                  # PLAN.md, DECISIONS.md, architecture diagram
```

## Commands (to be completed)

```bash
uv sync                          # install dependencies
uv run uvicorn app.main:app --reload
uv run pytest
uv run python -m evals.run
```
