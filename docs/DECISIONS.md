# DECISIONS.md — Decision log

Format: what was decided, why, and what was discarded. Decisions can be revisited: if one stops
making sense, change it and note it with a date. This file feeds the "technical decisions"
section of the README.

---

### D1 · Domain and data (2026-12-03)

**Decision:** meal-planning assistant for a nutritionist. Real data = menus written by a
nutritionist (40–60, with no patient data) + BEDCA. Synthetic personas.
**Why:** the master requires real data available before starting; here it exists, and there is a
real user with a concrete need.
**Discarded:** using real patients (privacy; health data).

### D2 · Standalone service that receives a profile, not an identity (2026-12-03)

**Decision:** FastAPI API separate from Metis. It receives a profile (allergies, likes,
dislikes, goal, season).
**Why:** meets the master's deliverable and lets Metis consume it later as an external API
without coupling code. Not receiving identity reduces privacy risk.
**Future:** before using it with real patients from Metis, review privacy (provider EU region,
data processing agreements).

### D3 · LLM providers: OpenAI primary, Claude fallback, via LiteLLM (2026-12-03)

**Decision:** OpenAI mini model as primary; Claude Haiku as fallback (from phase 3).
**Why:** same pattern as the course; cheap to iterate; a prompt that works on a small model
usually works on a bigger one. LiteLLM makes the switch a config change.
**Discarded:** local model (Qwen3 via Ollama): unreachable from the public URL, and switching
models later would mean re-validating everything.

### D4 · Embeddings: OpenAI `text-embedding-3-small` (2026-12-03)

**Decision:** 1536 dimensions, same model for ingestion and query.
**Why:** Anthropic offers no embeddings model; it is the course's choice; very cheap; available
in production.

### D5 · Vector store: pgvector on Neon (2026-12-03)

**Decision:** managed Postgres + pgvector on Neon.
**Why:** same as the course (vectors and relational data in one engine); existing Neon account;
no server to maintain.
**Discarded:** Qdrant / Chroma (one more service with no benefit at this scale).

### D6 · Deployment: Vercel (Python, Fluid compute); plan B Render (2026-12-03)

**Decision:** deploy on Vercel.
**Why:** the long-term goal is for the nutritionist to use it from Metis (also on Vercel), so it
must be always-on with no cold-start minute. Pro account already paid (function max duration
configurable up to 800 s — far above what a multi-step agent needs). Differs from the course
(Docker on EC2): a deliberate decision explained in the README.
**Consequences:** no torch / sentence-transformers / spaCy (bundle size, cold start, memory);
no in-memory state shared between requests — persistent state goes to Postgres.
**Plan B:** Render (Docker container). Free tier sleeps after 15 min idle (~1 min cold start),
acceptable for the evaluator but not for daily use.

### D7 · MVP = point suggestions; weekly plan later (2026-12-03)

**Why:** narrower, easier to evaluate, and already useful for the nutritionist.

### D8 · Testing strategy: pytest for deterministic logic only + evals for LLM behaviour (2026-12-03)

**Decision:** ~10–20 unit tests (allergen and dislike checkers, calculations, parsers). LLM
behaviour is measured with evals (golden set + baseline + regression).
**Why:** maximum value for minimum time; it is what the rubric asks for.
**Discarded:** test-first for everything.

### D9 · Frontend: Swagger for the MVP; own UI at the end (2026-12-03)

**Why:** the UI is recommended, not required. Preferred option if time allows: Next.js +
CopilotKit (Gen UI: the agent renders meal cards). Fast alternative: Streamlit.

### D10 · Selective reuse of the course repo (2026-12-03)

**Decision:** use the LLM wrapper, prompt loader, guardrails, RAG, agent and evals as reference.
Do not bring Rails (the course's client app, a teacher preference), `unstructured`, or the EC2
deployment.
**Why:** keep the service light and deployable on serverless.

### D11 · Menu privacy (2026-12-03)

**Decision:** real menus are not committed (`data/menus/` gitignored); they are ingested into the
database. Synthetic personas are committed.
**Why:** menus are the nutritionist's professional work; even if they identify no one, they are
not published without her permission.

### D12 · No Redis; no semantic cache (2026-12-03)

**Context:** the course uses Redis Stack for (a) an exact-match LLM cache, (b) a semantic cache
(reuse an answer when a new request is ≥0.92 cosine-similar, using RediSearch), (c) idempotency
keys for retries, and (d) runtime model config.
**Decision:** no Redis. A **semantic cache is unsafe in this domain**: two profiles that look
similar ("lactose intolerant, likes fish" vs "nut allergy, likes fish") must never share an
answer, and personalization makes the hit rate low anyway. If time allows, an **exact-match
cache keyed by the hash of the full request**, stored in a Postgres table (Neon), which also
survives serverless instances.
**Why:** one less service; the risk/benefit of semantic caching is bad here — a strong point to
explain in the README.

### D13 · No cross-encoder reranker; no Presidio/spaCy (2026-12-03)

**Context:** the course uses a local cross-encoder (`sentence-transformers` → torch) to rerank
retrieved chunks (S10), and Presidio + spaCy to detect and pseudonymize personal data in raw
transcripts (S6).
**Decision:** leave both out.
**Why:** the corpus is small (40–60 menus → a few hundred chunks), so metadata filters (meal
type, allergens, season) matter more than reranking; if retrieval quality needs it, use a
hosted rerank API instead of a local model. Data already arrives clean and personas are
synthetic, so there is no PII to detect. Both would also break the serverless deployment (D6).

### D15 · How the system "learns" from errors (2026-12-03)

**Decision:** no automatic learning (no fine-tuning, no self-modifying prompts). Errors are
handled by a human-in-the-loop improvement cycle: a bad output becomes a golden-set case (a
human decides the expected answer) → fix the prompt / retrieval / deterministic checks → the
regression suite keeps it from coming back. Optional runtime layer: the nutritionist's reject
comments are stored and retrieved as "lessons", and approved suggestions can enrich the corpus.
**Why:** same approach as the course (S16 `capture_case.py`, deliberately not automatic);
automatic learning would let bad feedback contaminate the system and would be hard to evaluate.
**Related:** errors at answer time are contained by relevance thresholds + abstention,
citations to retrieved menus, deterministic allergen/dislike checks and (optionally) a critic.

### D16 · "Plain ChatGPT" baseline in evals (2026-12-03)

**Decision:** compare the full system against the same model with a simple prompt and no
RAG / checks, on the same golden set.
**Why:** it proves (or disproves) with data that the system adds value over a commercial chat.

### D17 · BEDCA as the food knowledge base (2026-12-03)

**Decision:** use BEDCA (969 foods, food groups, nutrients per 100 g) for three things:

1. **Ingredient linking + allergen families:** each menu ingredient is linked to a BEDCA food;
   its food group maps to an allergen family; the allergen checker works on families, not on
   words ("yogur griego" is caught as dairy).
2. **`lookup_food` tool:** the agent grounds its justifications in real nutrient data.
3. **`suggest_substitute` tool (optional):** nearest food in the same group by nutrient vector.
   **Why:** string matching misses most allergen cases; this makes the core safety guarantee robust.
   **Known limitations (README):** BEDCA has no allergen field — the group → family mapping is ours;
   processed foods can hide allergens (traces, compound ingredients); vague items ("bolsa de
   verduras del Mercadona") cannot be linked and are flagged as `unknown`, never silently passed.

### D18 · No calorie counting for now (2026-12-03)

**Decision:** no calorie/macro totals in suggestions.
**Why:** the nutritionist's method does not use calories, and her menus contain vague items that
cannot be quantified reliably. The system respects the professional's method. To revisit if she
asks for it when integrating with Metis.

### D14 · Languages (2026-12-03)

**Decision:** code, docs, comments, commits and README in English. Domain data and end-user LLM
output in Spanish.
**Why:** English is the norm for the course and for a portfolio repo; the end user (a nutritionist
in Spain) works in Spanish.

### D19 · Season: explicit value wins; date-based default assumes Spain (2026-12-07)

**Decision:** `season` is optional in the request. If missing, it is derived from today's date
using meteorological seasons for the Northern Hemisphere (Spain).
**Why:** good default for the nutritionist's current patients; keeps the MVP simple.
**Known limitation:** wrong for Southern Hemisphere patients (seasons shifted 6 months) and
meaningless in tropical climates (no four seasons). **Future:** Metis sends the season (or the
patient's hemisphere/climate) explicitly, or the nutritionist picks it.
