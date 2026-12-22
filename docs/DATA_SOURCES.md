# DATA_SOURCES.md — Where the data comes from and how to rebuild it

The API only reads files committed in `data/`. The raw sources below are **not** committed (size,
licences); they are public downloads, so anyone can rebuild the derived files from scratch.

**What must never be lost** (human work, always committed): manual overrides and the nutritionist's
review of the ingredient table, `data/examples/`, `data/eval_holdout.json`, `data/personas/`.

## Sources

| Source | What we use | Version used | Licence | Where to get it |
|---|---|---|---|---|
| **BEDCA** — AESAN/BEDCA Base de Datos Española de Composición de Alimentos | One XML per food (969 files) + `index.json` | Downloaded 2026-11-05 | Reproduction allowed citing the source (D17) | https://www.bedca.net — public XML query service (`/bdpub/procquery.php`): one request for the food list (`index.json`) and one per food (`raw/<id>.xml`). The one-off download script was not kept; see note below |
| **LanguaL** | `LanguaL2017NumericalIndex.txt` (code → term), `LanguaL2017TREE.TXT` | LanguaL 2017 | Free to use, copyrighted, no open licence: raw files not committed | https://www.langual.org (downloads section) |
| **Open Food Facts** ingredients taxonomy | `taxonomies/ingredients.txt`, `taxonomies/allergens.txt` | Commit `80dd1a4` (2026-12-11) | ODbL: attribute, derived table published under ODbL | https://github.com/openfoodfacts/openfoodfacts-server/tree/main/taxonomies |

**Note on BEDCA:** the raw files were downloaded once with a throwaway script that was not saved. If they
are ever lost, the download must be rewritten against the same query service (planned as optional
`scripts/download_bedca.py`).

## Where to put them

Any folder outside the repo works; the scripts take paths as arguments. The current layout is:

```
<private folder>/
├── bedca_data/          index.json + raw/<id>.xml
├── langual/             LanguaL2017NumericalIndex.txt, LanguaL2017TREE.TXT
└── open_food_facts/     ingredients.txt, allergens.txt
```

## How to rebuild

```bash
# BEDCA foods table -> data/bedca/foods.json
uv run python -m scripts.build_bedca_table \
  --raw-dir "<private folder>/bedca_data/raw" \
  --langual-index "<private folder>/langual/LanguaL2017NumericalIndex.txt"

# Ingredient table (D17) -> data/ingredients/ingredients.json  (work in progress, phase 2)
uv run python -m scripts.build_ingredients \
  --off-ingredients "<private folder>/open_food_facts/ingredients.txt"
```

## Real menus (private, not rebuildable from this repo)

The nutritionist's menus (`data/menus/`, gitignored) were extracted once from her own documents by a
local script that is not in the repo (D11, D20). They are her professional work and are never
published, except the 3 plans in `data/examples/`, used with her permission.
