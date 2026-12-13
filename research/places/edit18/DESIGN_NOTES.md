# EDIT-18 design notes: knob registry R0 (implements EDIT-16 DESIGN section 2.2 / 2.7 first step)

## Invariant and owner
Root invariant (EDIT-16 I1/Rule 3): every tunable the generator reads is DECLARED once, in data, with a type, default, bounds, scope, owner and status; a new tunable
cannot enter the code without a declaration. ONE mechanism: `compiler/rules/registry.py` (AST scan + check) over three data files; nothing replaced (R0 adds the
declaration layer, it does not yet resolve values; `Rules.get`/`rule.set` are R1).
Owners/readers/writers: data files are written only by hand edits (and the one-time `harvest.seed`); readers are the coverage test and `python -m compiler registry`.
Nothing under compile reads them: no import from the compile path, so no digested file changes and no release hash moves (DEDUCED, verified below).

## Files (compiler/rules/)
- registry.json: `{schema o3e.knob_registry/1, core:[knob], adapters:{name:[knob]}}`; knob = id, kind (param|constant), type, default, bounds ({min,max}|null), scope (region|class|zone),
  owner (module), doc, status (seeded|curated|deprecated), symbol (constants). Engine neutrality: core ids carry no engine name; adapter knobs live under `adapters.<name>` with ids
  `adapter.<name>.*`; the check fails if core code reads an adapter knob.
- constants.json: classification of every module-level tuning constant: `exempt` {file:NAME: invariant|format|math|unit} or `legacy` [file:NAME] (registered constants carry `symbol` in registry.json).
- ratchet.json: `legacy_count` (may only shrink). registry.pin: sha256 over canonical registry.json + constants.json (hash pin; `registry pin --write` after reviewed edit).

## What is scanned (AST only, no regex over source)
Scope: compiler/real and compiler/adapters, tests excluded.
Params: string literal key of `.get/.pop/.setdefault` or subscript on a params-like receiver (`P`, `self.P`, `sb.P`, `scene.P`, `region["params"]`, `region.get("params")`, `params`...),
`"k" in <params>`, helper calls `f(P, "k")` (kerb_osm.param), and the keys of module-level `DEFAULTS` dicts. A bare name that the enclosing function assigns from something that is not
params-like (`P = dict(...)`, `P = np...`) is a local variable. Two explicit exclusions where `P` is not region params (facade plan dict; bridges PARAMS table), listed in `NOT_REGION_P`.
Constants: module-level UPPER_CASE assignments whose value is a number or a tuple/list/set/dict containing numbers (pure literals/arithmetic, no calls or names).
Also checked: every key in every compiler/real/regions/*.json `params` must be registered. This closes the regex scan's 15 misses (kerb_corner_*, ramp_*, shore_band_mm ... read through
`param(P,k)`/DEFAULTS): all 88 region keys are now found by the AST scan (test asserts it).

## Seeding result (measured, LOCAL-MEASURED)
117 core knobs (116 param, 1 constant), 1 adapter knob (beamng), 453 tuning constants: 11 exempt (format/math/invariant by name), 2 promoted to registered knobs
(FACADE_BAY_MM core; facade CLEAR_ABOVE_GROUND_M adapter-scoped), 440 legacy-pending (ratchet 440). Param knobs are `seeded`: type from region values and code defaults, default set only when all
code defaults agree (else null and the doc says so, e.g. kerb_default_mm 150 in kerb_osm vs 83 in kerbs), bounds null (not curated yet). Curated bounds are the R1/R6 work.

## Failure cases handled
New param/constant without entry -> UNREGISTERED/UNCLASSIFIED; registry edited without re-pin -> PIN; legacy grows (also by smuggling a new constant into the legacy list) -> RATCHET;
legacy shrinks without lowering the ratchet -> RATCHET (must lower); stale classification of a removed constant; dead knob (no reader) unless deprecated; duplicate ids; default not
matching type/bounds; registered-constant default differing from the in-code value; adapter knob read by core; exempt with unknown reason.
Cross-platform: pure Python AST + canonical JSON (sorted keys, ASCII), no floats computed.

## Known limits (honest)
- Reads through non-literal keys, `getattr`, or params passed under another name are invisible to the scan; the region-file key check and (later, R1) the runtime `Rules.get` trace cover that.
- Nested sub-config keys (corridor_v1.*, markings params) are registered as params found by the scan; their semantics as nested dict members are not modelled yet.
- Exempt classification is name-heuristic only for the first 11; the rest is the legacy burn-down (R6).
- 76 s test runtime (full-tree copies for the mutants).

## Acceptance
check passes on repo; each planted mutant (8 read/constant forms, adapter, deleted entry, un-pinned edit, dead knob, ratchet up/down, smuggling, stale) fails; no behaviour change (identity run).
