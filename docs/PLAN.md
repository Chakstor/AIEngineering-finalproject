# PLAN.md — AI Engineering final project (nutrition)

> Source of truth for progress. Update at the end of every work session.
> Context and rules: `AGENTS.md`. Decisions: `docs/DECISIONS.md`.

## Current status

- **Phase:** 2 — RAG (phase 1 done; phase 0 done except "may contain" warnings)
- **Last step done:** validator checks each ingredient against the ingredient table (keywords stay for
  titles and unknown items), `free_from` per ingredient, family vs. specific allergies (D24), prompt v3
  (default) and CAG examples filtered with the plans' reviewed tags (D25). Eval v2 vs v3 (2 runs each): v3
  has no gluten rejections and 67% first-attempt success.
- **Next step:** RAG — dish ingredients extracted by an LLM at indexing time, chunking, embeddings, pgvector.
- **Blockers:** — (the nutritionist's review of `needs_review.csv` is pending, not blocking)

## Key facts

- Deadline: **Wed 20/01/2027** (last session of the master). Internal target: **done by 14/01**, leaving a buffer.
- Final branch: `finalproject-CM` · Tag: `v1.0-final-CM` · README with diagram.
- Start: Mon 07/12/2026. Availability: Mon–Fri 1–2 h, weekends 2–3 h (~10–14 h/week).
  Near-off days: 24, 25, 31 Dec and 1 Jan. Pending days off from work can be used for phase 3 or the final buffer.
- Hours check (11/12): ~60–68 h project + ~12–15 h theory left vs ~60–70 h available at 2 h/day → plan to cut 1–2 optional items (custom frontend first). Review every Friday.
- Remaining live sessions: S14 (09/12), S15 (16/12), break 17/12–12/01, S16 (13/01), S17 (20/01).

## Deliverables (from the master's guide)

| Artifact                                                                       | Status | Type        |
| ------------------------------------------------------------------------------ | ------ | ----------- |
| README.md (domain, architecture + diagram, decisions, how to run, limitations) | ☐      | Required    |
| AI service in FastAPI with working endpoints                                   | ☐      | Required    |
| RAG pipeline (ingestion, chunking, embeddings, retrieval) over domain data     | ☐      | Required    |
| At least one agent with function calling and orchestration                     | ☐      | Required    |
| Documented evals: metrics, test set, ≥1 regression case                        | ☐      | Required    |
| Deployment: public URL or 2–3 min video                                        | ☐      | Required    |
| Usable frontend for the main flow                                              | ☐      | Recommended |
| Basic CI/CD                                                                    | ☐      | Recommended |

Grading rubric: Architecture 25% · Functionality 25% · AI quality 20% · Production 20% · Documentation 10%.

## MVP scope

**Point suggestions:** "give me N options for [breakfast/lunch/dinner/snack] for this profile".

Input (`SuggestionRequest`):

- `allergies` — hard constraint, validated deterministically
- `likes` / `dislikes` — dislikes are a hard constraint (e.g. "no broths")
- `goal` — lose / gain / maintain weight
- `season` — winter / spring / summer / autumn; derived from the date if not sent, overridable
- `meal_type` and `n_options`

Output: structured list of options with ingredients, approximate quantities and a short
rationale (why it fits the profile and the season), in Spanish.

Season is a soft preference: winter favours warm dishes (stews, broths, soups), summer favours
fresh ones — **but dislikes always win** (winter + "no broths" → no broths).

**After the MVP (phase 5+):** draft of a **full weekly plan** reusing the same pieces.

## Phases

Estimates in working hours. Theory = recorded sessions at 1.25–1.5x + reading the session branch code.

### Phase 0 — Setup & data (~10–13 h) · theory: S6 (data analysis & normalization)

- [x] Create repo, `uv init`, FastAPI with `GET /health`, `.env.example`, `.gitignore` (incl. `data/menus/`)
- [x] Add `AGENTS.md`, `docs/PLAN.md`, `docs/DECISIONS.md`
- [x] ~~Export script from Metis~~ → replaced by a one-off local script over the nutritionist's weekly meal plans (Word documents) (not in the repo; it printed only counts, never names or text). Output: `data/menus/json/` (gitignored, D11, D20)
- [x] Review menus: 47 plans checked one by one with the nutritionist (tags vs. menu content, typos fixed keeping the original, generic template meals replaced with her approval)
- [x] Menu schema: plan (id, season, tags) → days → meals (`meal_type`, `text`, `free_choice`, `shared_all_week`, `row_note`, optional `text_original`) + `review_notes`
- [x] Create 15 synthetic personas (allergies, likes, dislikes, goal) in `data/personas/`
- [x] BEDCA: parse the 969 XML files into one table (id, Spanish/English name, LanguaL codes, scientific name, nutrients per 100 g); commit the script, not the raw XML
- [x] Allergen taxonomy: the **14 EU mandatory allergens** (Reg. 1169/2011, Annex II): gluten cereals, crustaceans, egg, fish, peanut, soy, milk, tree nuts, celery, mustard, sesame, sulphites, lupin, molluscs. Extendable with own families (e.g. Rosaceae fruits / LTP) if the nutritionist finds it useful
- [ ] "May contain" warnings: compound products that *can* carry an allergen but not always (granola, muesli, sliced bread, cold cuts, sauces, chocolate…) → option kept but flagged with a warning ("granola may contain tree nuts: check the label"), not rejected. Third state besides valid/rejected; decision stays with the nutritionist. Add as eval case (found in manual test: granola vs nut allergy)
- [x] Fix the provisional keyword map in `app/domain/validation.py`: add soy, celery, mustard, sesame, sulphites, lupin; peanut separate from tree nuts; split "marisco" into crustaceans and molluscs (as in the regulation); tofu/miso/edamame → soy, tahini/hummus → sesame. Keeps working as the safety net once the ingredient table exists
- [ ] README: explain the 14 are a labelling obligation, not a complete list — any recorded allergy is enforced (free text fallback); cross-reactivity decisions stay with the nutritionist

### Phase 1 — CAG walking skeleton, deployed (~8 h) · theory: review S1–S5

- [x] Pydantic models: `Profile`, `SuggestionRequest`, `Suggestion`
- [x] LiteLLM wrapper (OpenAI only for now) + Instructor for structured output
- [x] CAG: prompt `suggest_v2.j2` with real menu examples (3 approved plans in `data/examples/`, filtered by the profile's allergies/dislikes); v1 kept for comparison
- [x] `POST /suggestions` working locally
- [x] Deterministic allergen + dislike checks + pytest tests (provisional keywords; the ingredient table replaces them in phase 2)
- [x] Deploy to Vercel (public URL), protected with `X-API-Key` (Neon connection comes with RAG in phase 2)
- [x] Mini eval: 9 cases (added 2026-12-26: gluten-free bread, lactose intolerance, milk allergy) with independent `must_not_contain` checks + regression case "shellfish allergy → 0 shellfish" (`uv run python -m evals.run`)

✅ **Milestone:** public URL returning valid suggestions. Everything after this improves it.

### Phase 2 — RAG (~15–17 h) · theory: S7 (embeddings), S8 (vector DB), S9–S11 (RAG)

- [x] Ingredient table (D17): build script combining Open Food Facts taxonomy + LanguaL B codes from BEDCA + manual overrides → `data/ingredients/ingredients.json` with synonyms, allergens, source per allergen, BEDCA id, review status; export a spreadsheet of `needs_review` rows for the nutritionist — done 2026-12-22, updated 2026-12-26: 2,557 rows, 703 with allergens, 42 overrides, `allowed_free_from`, 15 rows sent for review
- [x] Ingredient lookup: exact synonym, then singular/plural variants (`find_ingredient`). Vague items or no match → `unknown`, checked with keywords, never silently passed
- [ ] Embeddings fallback for the lookup (with a similarity threshold), only if the RAG extraction leaves many unknowns
- [x] Allergen checker reads the table (keywords stay as safety net); known-gap eval cases (c04 soy/tofu, c06 sesame/hummus) keep passing (D23)
- [x] `free_from` field per ingredient in the LLM output (`{"name": "pan", "free_from": ["gluten"]}`), accepted only if the table row allows it (`allowed_free_from`) and only for safe restrictions (gluten/coeliac, lactose intolerance; never milk or wheat allergy). Prompt v3: the title names the version ("Tostada s/g", "Yogur sin lactosa") (D23)
- [x] Family vs. specific allergy: "frutos secos" rejects every tree nut, "pistacho" only pistachio and generic terms (D24)
- [x] CAG examples: a plan's reviewed tag covers its allergy ("Tostada s/g" from a gluten-free plan is a valid example for coeliac profiles) (D25)
- [ ] Allergen certainty per table row: `confirmed` / `possible` (depends on the recipe, e.g. hummus usually has tahini) / `unknown`
- [ ] Check the `rationale` too (it can suggest extra ingredients), once checks use structured data
- [ ] README: attribute Open Food Facts (ODbL) and list source versions

- [ ] Structural chunking (1 chunk = 1 meal of a menu, with metadata: meal type, goal, season, allergens). Ingredients and `free_from` extracted once per dish by an LLM at indexing time, reviewed. The extraction prompt explains her abbreviations (s/g = sin gluten, s/l = sin lactosa); ingredient lookup tries singular/plural variants (galletas -> galleta)
- [ ] Ingestion skips the held-out menus in `data/eval_holdout.json` (D22)
- [ ] Re-measure held-out vs development similarity with embeddings (text overlap gave 91% new dishes)
- [ ] Embeddings + pgvector table on Neon + idempotent ingestion script
- [ ] `POST /search` (retrieval with metadata filters: exclude allergens, prefer season)
- [ ] Replace the inlined menus in the prompt with retrieved ones (CAG → RAG)
- [ ] Each suggestion cites the menu chunk(s) it is based on; check cited ids were actually retrieved
- [ ] Abstention: if no retrieved chunk passes a relevance threshold, say so ("not enough similar menus") instead of inventing
- [ ] Retrieval eval: queries → expected menus, recall@k
- [x] Prompt `suggest_v2.j2` and v1 vs v2 comparison (evidence of iteration) — done with the CAG in phase 1

### Phase 3 — Agent (~12 h) · theory: S12 (agents), S13 (orchestration), S14 (multi-agent)

- [ ] Tools: `search_similar_meals`, `lookup_food` (BEDCA nutrients, used to justify suggestions), `check_allergens`
- [ ] (Optional) Tool `suggest_substitute`: nearest food in the same BEDCA group by nutrient profile, no LLM
- [ ] Agent loop with function calling
- [ ] Human-in-the-loop: suggestion stored as draft → `approve` / `reject` with comment
- [ ] (Optional) Critic that checks allergens, dislikes, goal and season before returning
- [ ] (Optional) Feedback memory: store reject comments; retrieve relevant past rejections as "lessons" in the prompt. Approved suggestions can be ingested back into the corpus
- [ ] Enable Claude fallback in LiteLLM

### Phase 4 — Evals (~8 h) · theory: S11 (quality), evals material

- [ ] Golden set of 15–20 cases (personas × meal type × season), plus cases built from the held-out menus (D22)
- [ ] Metrics: allergen violation rate (= 0), dislike violation rate (= 0), season fit, valid format, latency, cost
- [ ] Variety metrics: % of responses where every option uses a liked food (likes overuse), and number of distinct main ingredients across options
- [ ] (Optional) LLM-as-judge calibrated against the nutritionist's rating of ~15 cases
- [ ] Product metric: % of suggestions the nutritionist approves without changes, on a sample (plus review time if easy to note)
- [ ] **"Plain ChatGPT" baseline:** same model, simple prompt, no RAG, no deterministic checks. Run the same golden set through both and compare allergen/dislike violations, season fit and the nutritionist's preference ("which looks more like what I would do?"). Table in the README — this answers "why not just use ChatGPT?" with data
- [ ] Saved baseline + regression script comparing against it
- [ ] Error → eval case loop: script to turn a bad output into a new golden-set case (human decides the expected result), like the course's `eval/capture_case.py` (S16)
- [ ] GPT vs Claude comparison on the same suite (table for the README)

### Phase 5 — Production & delivery (~10 h) · theory: S15–S16 (production, LLMOps)

- [ ] Input guardrails (off-domain, prompt injection) and output guardrails
- [ ] Error handling, timeouts, rate limiting, cost logged per request
- [ ] Tracing: store each prompt and full LLM response (incl. rejected options) as JSON logs or with a tool like Langfuse
- [ ] (Optional) Exact-match cache in Postgres (see D12)
- [ ] CI with GitHub Actions: tests + quick evals
- [ ] Frontend: Next.js + CopilotKit (Gen UI) or Streamlit
- [ ] Full README with architecture diagram, decisions and limitations
- [ ] 2–3 min video of the main flow
- [ ] Branch `finalproject-CM`, tag `v1.0-final-CM`, send the URL

## Ideas for later (not in the MVP)

Collected while reviewing the real menus. Each one is optional; none blocks a deliverable.

- **Profile: allergy vs. intolerance vs. coeliac disease** (D21). Separate fields, plus specific foods
  ("no red pepper", "no peas", "no banana") that are not one of the EU 14. Lactose-free dairy is valid
  for lactose intolerance but not for milk allergy.
- **Exceptions in the profile:** e.g. "seafood intolerance, but tuna and prawns are fine".
- **Recurring patients:** later sessions where a food is reintroduced on purpose ("let's try ¼ cup of
  chickpeas"). The nutritionist does not assume an allergy without a clear diagnosis.
- **Nutritionist options** (her style, not the patient's): leave a "repeat the dinner you liked most"
  slot, suggest leftovers from previous days, include one free meal. Would split `free_choice` into
  `free_choice` / `repeat_previous`. Not needed for RAG now: both are excluded from the index.
- **Medical conditions as cases** (e.g. *H. pylori*, SIBO): only when the menu reflects a concrete diet
  (SIBO → low-FODMAP); the diagnosis itself is not used.
- **Regional synonyms for the ingredient table** (Dominican / Latin American Spanish): guineo (banana),
  habichuelas and frijoles (beans), ajicos (peppers), batata (sweet potato), zucchini (courgette),
  carne molida (minced meat), pastelón de plátano maduro.
- **Eval cases from the menus:** known keyword false positives — "nuez moscada" (nutmeg is not a tree
  nut), "yogur de coco" (plant yogurt, no milk); multi-restriction profile (no dairy, egg white, peas,
  red pepper, yeast).
- **Held-out menus back into the RAG** once the nutritionist uses the system for real (D22).
- **Variety helper for the nutritionist:** detect dishes she repeats across patients (embeddings) and
  suggest alternatives.
- **Supermarket products from Open Food Facts:** suggest real products for an idea ("gluten-free bread
  available at Mercadona"), filtered by store and labels; always "check the label".
- **The nutritionist's own product database with photos** (she already adds product pictures to her
  plans), possibly shared with Metis.
- **Questions for the nutritionist:** is lactose-free dairy always fine for lactose intolerance? Does
  she want her own list of allowed fruits for fructose intolerance? Does an allergy to one fish or
  shellfish species imply the whole family? Pine nuts: tree nut or not?

## Indicative calendar (not rigid)

| Week          | Focus                                            |
| ------------- | ------------------------------------------------ |
| 07–13 Dec     | Phase 0 + Phase 1                                |
| 14–20 Dec     | Phase 2                                          |
| 21–27 Dec     | Phase 2 (wrap-up) + Phase 3 (start) — short week |
| 28 Dec–03 Jan | Phase 3 — short week                             |
| 04–10 Jan     | Phase 4                                          |
| 11–14 Jan     | Phase 5                                          |
| 15–20 Jan     | Buffer, video, delivery                          |

## If we fall behind: what gets cut (in this order)

1. Custom frontend (keep Swagger or a minimal Streamlit)
2. LLM-as-judge
3. Critic / multi-agent
4. Cache
5. CI/CD
6. Full weekly plan

**Required deliverables are never cut.**

## Session log

| Date      | Done                                                                                     | Next                         |
| --------- | ---------------------------------------------------------------------------------------- | ---------------------------- |
| 13–15 Dec | Menu index, selection and extraction (47 plans to JSON), reviewed with the nutritionist  | Docs update, then CAG prompt |
| 16–18 Dec | CAG: prompt v2 with real examples. Eval v1 vs v2: both 6/6, v2 +25% cost, style closer to the nutritionist (judged by reading; not measured yet) | Phase 2: ingredient table |
| 18 Dec    | Dislike plurals fixed, allergen keyword audit (+ aliases), eval metrics and rejected details, 8 held-out menus (D22) | Phase 2: ingredient table |
| 22 Dec    | Ingredient table built (OFF + LanguaL + overrides, `allowed_free_from`), review list sent to the nutritionist, DATA_SOURCES.md | Ingredient lookup |
| 23–26 Dec | Validator on the ingredient table, `free_from`, family vs. specific allergies, prompt v3 (default), CAG examples by plan tag, 3 new eval cases | RAG: LLM ingredient extraction + chunking |
