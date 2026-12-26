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

### D11 · Menu privacy (2026-12-03, updated 2026-12-15)

**Decision:** real menus are not committed (`data/menus/` gitignored). They were extracted from
the nutritionist's weekly meal plans (Word documents) by a one-off local script that is **not** in the repo and printed only counts. Patient
records were read only by Carlos, with the nutritionist's permission, to check tags. Synthetic
personas are committed. Any menu used inside a committed prompt (CAG) needs her explicit permission.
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

### D17 · Own ingredient table built from BEDCA + LanguaL + Open Food Facts (2026-12-03, revised 2026-12-12)

**Decision:** the allergen checker reads **one curated file of our own** (`data/ingredients/ingredients.json`),
generated offline by a build script that combines several sources. At runtime the API only reads that file.

Sources and what each one gives:

| Source | Gives | Fails at |
|---|---|---|
| **Open Food Facts** ingredients taxonomy (ODbL) | Spanish names and synonyms (e.g. "maní" = peanut), ingredient → allergen links using EU categories (peanut separate from tree nuts), inherited through its hierarchy | Compound foods (mayonnaise without egg, hummus/marzipan with nothing), some single items (miso) |
| **LanguaL** food-source code (facet B) in each BEDCA food, decoded with the LanguaL 2017 thesaurus | Main source of the food (tofu → SOYBEAN, seitan → WHEAT, surimi → FISH); 953 of 969 BEDCA foods have exactly one B code (289 distinct codes) | Only the main ingredient (mayonnaise → sunflower, no egg); some generic codes (tahini → "spice plant"); some data errors ("galletas María" coded as oat); tree groups peanut with tree nuts |
| **BEDCA** | Canonical list of foods, Spanish names, nutrients per 100 g (for `lookup_food` and substitutions) | **81% of foods have no food group** (787/969) — group-based rules do not work |
| **Manual overrides** reviewed by the nutritionist | Compound foods and corrections (mayonnaise → egg, hummus → sesame, marzipan → tree nuts, bechamel → gluten) | — |

Each row stores: name, Spanish synonyms, allergens (EU 14 + own families), **the source of every allergen**,
BEDCA id (for nutrients) and a review status (`auto` = sources agree, `needs_review` = sources disagree,
`manual` = set by a person). Merge rule: **union of all sources** (a false positive is safer than a missed
allergen); manual overrides win; disagreements go to the nutritionist's review list. Runtime layers: own table
→ keyword safety net → ingredient not found = `unknown`, flagged for review (e.g. hummus is not in BEDCA).

**Why:** no official EU dataset maps foods to allergens (the regulation only defines the 14 categories), and no
single open source is complete; combining them with provenance makes every label traceable instead of guessed.

**Discarded:** mapping allergens from BEDCA food groups (most foods have no group — the original version of this
decision assumed otherwise after checking a single file).

**Licences (not legal advice):** BEDCA allows reproduction citing "AESAN/BEDCA Base de Datos Española de Composición de Alimentos": our derived `data/bedca/foods.json` is committed with that attribution; the raw XML is not. LanguaL is free to use but copyrighted with no open licence: raw files are not committed, only the codes stored per food. Open Food
Facts is ODbL: attribute it in the README and publish our derived table under ODbL. Source versions are recorded
(Open Food Facts taxonomy as of 2026-12-11, LanguaL 2017).

**Result (2026-12-22):** `scripts/build_ingredients.py` builds `data/ingredients/ingredients.json`:
2,556 rows (2,180 from Open Food Facts with a Spanish name, 373 BEDCA foods with no Open Food Facts
match, 3 manual-only), 701 with at least one allergen. BEDCA foods join an Open Food Facts row by
Spanish name (full name or the part before the first comma). LanguaL milk and egg depend on the part
code (cow + MILK -> dairy; cow meat or coconut milk -> nothing); the hand-made code mapping is
`data/ingredients/langual_allergens.json`. Manual overrides (`data/ingredients/overrides.json`, 36 so
far, partly from a review against Annex II) replace allergens, add synonyms and set
`allowed_free_from` (the "free from" versions that exist for a food: galleta -> sin gluten, leche ->
sin lactosa). An override with only `allowed_free_from` never creates a row, so no unchecked row can
claim "no allergens". 15 rows where the sources disagree are in `needs_review.csv`, pending the
nutritionist (e.g. pine nuts: not an EU tree nut, kept as one on the safe side until she decides).

**Update (2026-12-26):** 2,557 rows, 703 with allergens, 42 overrides. Bread words used in her menus
(tostada, biscote, bocadillo, sandwich, wasa) and nut butters added; "tostada" is a synonym of the
bread row.

**Also from BEDCA:** `lookup_food` tool (nutrients ground the agent's justifications) and optional
`suggest_substitute` tool (nearest food in the same source family by nutrient vector).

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

### D20 · Menu extraction rules (2026-12-15)

**Decision:**

- Only the menu table is read: no headers, no paragraphs, no patient data. Clinical notes found in a cell are removed.
- Typos are fixed and the original is kept in `text_original`.
- Changes of meaning (lactose-free cheese, gluten-free bread, generic template meals replaced with her other dishes) only with the nutritionist's approval.
- When a later plan reintroduced a food on purpose, the first plan of that patient is used.
- Tags are checked against the menu; plans that do not match are fixed, retagged or dropped.
- `free_choice` means no concrete dish (free meal or "repeat a previous one"): not indexed.

**Why:** the menus are the RAG's ground truth; a wrong tag would teach the system that, for example,
walnuts are fine for a tree-nut allergy.

### D21 · Allergy vs. intolerance (2026-12-15) — planned for phase 2+

**Decision:** the profile will separate **allergies** (strict, any trace), **intolerances** (lactose
and fructose: amount matters; lactose-free dairy is fine) and **coeliac disease**, and allow specific
foods outside the EU 14.
**Why:** the real menus treat them differently: lactose intolerance gets lactose-free cheese, a milk
allergy would not. For now `allergies` is one list and validated strictly, which is the safe side.
**Update (2026-12-26):** partly done without changing the profile: "gluten" / "celiaquía" / "lactosa"
entries accept the free-from version of a food (`free_from`, D23); "leche" or "trigo" never do.

### D22 · Held-out menus for evaluation (2026-12-18)

**Decision:** 8 of the 47 real menus are reserved for evaluation (`data/eval_holdout.json`): P004, P010,
P015, P020, P024, P031, P035, P037. They are never used as CAG examples, never indexed for RAG and never
used while developing prompts. Selection criteria: one plan per group that has several plans, plus one
extra from the largest group (weight loss); spread across seasons; never the CAG plans; never a plan that
is the only one of its kind (vegan, low-FODMAP, no seafood, fish, egg, fructose, multi-restriction,
diabetes), so the RAG keeps at least one example of every case.
**Why:** to measure whether the system generalises to a patient it has not seen, which is the real use.
If a held-out menu were indexed, retrieval would return its own dishes and the evaluation would look
perfect while proving nothing (data leakage).
**Known limitation:** the nutritionist reuses dishes across plans. Measured on text (2026-12-18): of 151
distinct held-out dishes, 7 are identical to a development dish and 6 share at least 70% of their words;
91% are new. Text overlap misses dishes with the same idea in other words: to be re-measured with
embeddings in phase 2.
**After delivery:** the held-out menus are added to the RAG index for real use (no more measurements
depend on them).

### D23 · Validator: ingredient table first, keywords as safety net; `free_from` (2026-12-26)

**Decision:**

- Each ingredient is looked up in the table (D17) and checked by its allergen families. If it is not
  found, it is `unknown` and checked with keywords.
- `free_from` (`{"name": "pan", "free_from": ["gluten"]}`) is accepted only for safe restrictions
  (gluten / coeliac disease, lactose intolerance) and only if the row's `allowed_free_from` allows it.
- The title is still checked with keywords, because the model may leave an ingredient out of the list.
  A title word counts as explained if it is in an ingredient's name or in a synonym of that
  ingredient's row ("Tostada s/g" with `pan`). Free-from words ("sin gluten", "s/g") are removed from
  the title only when an ingredient declares that version.

**Why:** keywords alone gave false positives ("pan sin gluten") and false negatives (any word missing
from the list). Structured data fixes both without parsing free text. When in doubt the option is still
rejected: a false alarm is safe, a missed allergen is not.

### D24 · Family vs. specific allergy (2026-12-22)

**Decision:** an allergy to a family ("frutos secos") rejects every food of that family. An allergy to
a specific food ("pistacho") rejects that food and the generic terms that may contain it ("frutos
secos", "fruto seco"), but not the other foods of the family (almonds are fine).
**Why:** the nutritionist's rule. A person can be allergic to one nut and eat others (a real case:
allergic to cashews and pistachios, eats almonds). Generic terms are still rejected because they may
include the specific nut.

### D25 · Prompt v3 by default; CAG examples trust the reviewed plan tags (2026-12-26)

**Decision:** `suggest_v3.j2` is the default prompt. It adds the `free_from` rules (the title must name
the version) and asks the rationale not to claim "allergen-free". When filtering CAG examples, a plan's
tag covers its allergy: gluten → gluten-free plan, lactosa → lactose-free plan, frutos secos → nut-free
plan. Milk, fish and egg are never covered by a tag (a lactose-free plan can have lactose-free cheese).
Other allergies and dislikes are still checked with keywords.

**Evidence** (same code, 9 eval cases, 2 runs each):

| | v2 | v3 |
| --- | --- | --- |
| Completion | 100% / 89% | 100% / 100% |
| First-attempt success | 56% / 67% | 67% / 67% |
| Rejections for gluten | 2 / 3 | 0 / 0 |
| Cost per accepted option (USD) | 0.000142 / 0.000124 | 0.000131 / 0.000113 |

The remaining v3 rejections are the trap cases (nuts, tofu, hummus), caught by the validator.

**Why:** with keyword filtering, coeliac profiles got 0 breakfast examples (every breakfast has
tostada, avena or pan). The tags were checked menu by menu with the nutritionist (D20). In the RAG
these tags become chunk metadata.
