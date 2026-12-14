# Changelog

## [Unreleased]

## [1.33.5] - 2026-12-14

### Fixed - `jdatamunch-mcp --version` prints the version

`jdatamunch-mcp --version` exited with code 2, because the command line knew
no such flag. `--version` and `-V` now print `jdatamunch-mcp <version>` and
exit 0, the same form as `jcodemunch-mcp` and `jdocmunch-mcp`. The version is
the one the server reports in `serverInfo`. Reported in issue #23.

## [1.33.4] - 2026-11-25

### Fixed - a trimmed `get_rows` or `sample_rows` reply carries data again

Under a tight budget, row replies could keep only `_row_id`. The trimmer cut
rows to 4/3 of the budget, which left the reply over budget, so it then halved
the columns: three columns (`_row_id`, `id`, `payload`) became one. On a
600-row file with 400-character payloads, `get_rows` sent 103 rows of
`_row_id` alone.

The trimmer for `get_rows`, `sample_rows` and `join_datasets` now works in
this order, each step only when the one before cannot fit:

1. Cut rows to the budget itself, so when one row fits, every column ships.
   The same file now sends 77 full rows.
2. Drop trailing columns, never past the first data column.
3. Cut long string values to the longest length that fits, each marked with a
   trailing `...` and named in `truncated.details`.

After a column or value cut, rows are cut again from the full list, so the
freed room goes to more rows. The counts fixed for issue #18 stay correct.

## [1.33.3] - 2026-11-24

### Fixed - counts in a trimmed reply now match what is sent

When the token-budget trimmer shortened a reply, the counts beside the data
kept their pre-trim values. `returned` on `run_sql`, `get_rows`,
`sample_rows`, `join_datasets` and `aggregate` gave the requested count, not
the sent one (on a 600-row file, `get_rows` sent 103 rows and said 500), so a
caller paging `get_rows` by `offset + returned` skipped every row that was cut.
`get_rows` `columns_projected` and `describe_dataset(detail="full")`
`column_pagination.returned` had the same fault for columns.

The trimmer now recounts after it trims: `returned`, `columns_projected`, and
`column_pagination` (`returned`, `truncated`, and `remaining_column_names`,
which now lists the cut columns first so paging by `columns_offset` reaches
every column). A per-row column trim also updates `join_datasets`
`columns_a`/`columns_b` and `_meta.column_truncation`. Totals
(`total_matching`, `total_groups`, `total_columns`) were already right and are
unchanged. Reported in issue #18 by @rknighton, with a repro and the fix.

## [1.33.2] - 2026-11-23

### Changed - jDataMunch-only licenses are no longer sold

The jDataMunch-only Builder ($39), Studio ($149) and Platform ($499) licenses
are retired. Every commercial license now covers jCodeMunch, jDocMunch and
jDataMunch: Builder $99 (1 developer), Studio $449 (up to 5 developers) and
Platform $2,499 (org-wide internal deployment), one-time.

A new Freelance license, $9.99 one-time, covers one individual's own freelance
work and side projects that brought in under $10,000 in the preceding 12
months. It does not cover work for an employer. `LICENSE` gains the Freelance
section and the new price list, and its purchase link moves to
`https://jcodemunch.com/descriptions.php`.

Every jDataMunch-only license already sold stays valid. The license header and
the `LicenseRef-jDataMunch-Dual-Use` identifier are unchanged.

## [1.33.1] - 2026-11-21

### Changed - the `mcp` dependency floor is now 1.30.0

`pyproject.toml` declared `mcp>=1.10.0,<2.0.0`. mcp releases before 1.30.0
carry one high and four medium security advisories, and 1.30.0 is the first
release with them fixed. The floor is now `mcp>=1.30.0,<2.0.0`; the upper bound
is unchanged. No code changed, and the suite passes against mcp 1.30.0.

An environment pinned below mcp 1.30.0 can no longer install this version.

## [1.33.0] - 2026-11-04

### Changed - `describe_column` returns a compact profile by default

On the LAPD crime file, `describe_column` for a date column was 867 tokens on
the MCP wire (cl100k) to answer a range question. 558 of them were 20 top values
written as `{"value", "count", "pct"}` objects. The default is now
`detail="compact"`:
- counts, distinct count (`~N` when estimated), and the range or numeric stats;
- top values as `[value, count]` pairs under `top_values_fields`, default
  `top_n` 10, with `top_values_complete` saying whether every value is listed;
- no derived `id`, sample values, per-value percentages or prose summary.

The same call is now **289 tokens** on the wire. `detail="full"` returns the old
shape, with `top_n` still defaulting to 20.

⚠⚠ **Behavior change.** Callers reading `value_distribution` or
`top_values[i]["value"]` must pass `detail="full"`.

### Fixed - `describe_column` percentages on high-cardinality columns

`top_values[].pct` divided by the sum of the stored top values, not by the
column's rows. On LAPD `DATE OCC` the most common date read 2.49% when it is
0.12% of 1,004,894 rows. It now divides by the column's non-null count.
`value_distribution` (low-cardinality columns) was already right.

### Changed - `get_rows` returns rows as arrays

Rows now come back as `fields` (the column names, once) plus one array per row.
`row_format="objects"` returns the old dicts. On a 28-column table, 50 rows
used to repeat every column name 50 times. A single row costs about the same
either way. The form is the same for any row count, so a caller never has to
check which one it got.

⚠⚠ **Behavior change.** Callers reading `rows[i]["col"]` must zip `fields` with
each row or pass `row_format="objects"`. `sample_rows` and `join_datasets` are
unchanged.

### Changed - per-call `_meta` no longer carries cost figures

Every `aggregate`, `describe_column`, `describe_dataset`, `get_rows`,
`sample_rows`, `join_datasets` and `get_data_hotspots` response carried
`total_tokens_saved` plus eight dollar figures (`cost_avoided` and
`total_cost_avoided` for four models): about 85 to 100 tokens per call.
`get_session_stats` reports the same totals. Set `JDATAMUNCH_META_COSTS=1` to
restore them per call. `tokens_saved` stays on every response.

⚠ **This does not change what a default MCP agent pays.** The server already
strips `_meta` unless `JDATAMUNCH_META_FIELDS` is set. It is a saving for
Python callers and for clients that turn `_meta` on, and it is stated that way.

### Fixed - the budget trimmer could cut a header without its rows

When a response stayed over `JDATAMUNCH_MAX_RESPONSE_TOKENS` after the
tool-specific trims, the generic fallback shortened the longest list fields
one at a time. With array rows, that could shorten `fields` and leave the rows
whole, so every value after the cut sat under the wrong name. It affected
`describe_dataset`'s compact view and the new array rows. Headers
(`fields`, `top_values_fields`) are never trimmed on their own now.

## [1.32.0] - 2026-11-04

### Changed - `describe_dataset` returns a compact orientation by default

A realistic-agent benchmark on the LAPD crime file (1,004,894 rows, 28
columns) found that `describe_dataset` cost more than an agent reading the
file's header plus 20 rows: 4,870 tokens against 2,274 (cl100k). The wire cost
was higher still: the server sent every response with `indent=2`, and the same
result is 6,878 tokens that way.

The default is now `detail="compact"`: one array per column under a `fields`
header (`name`, `type`, `null_pct`, `distinct`, `range_or_top_values`), plus
`unique` columns and `datetime_formats`. Numbers and dates carry their range.
Text columns carry their most frequent values, every value when there are 10
or fewer, each cut to 40 characters. On the LAPD file that is **852 tokens on
the wire**, against 2,274 for the head and 4,758 for the full view. The
cut-offs depend only on column type and distinct count; nothing in them is
keyed to a file or a question.

⚠⚠ **Behavior change, and the tradeoff is named.** A caller that reads
`result.columns[i]["name"]` now gets arrays. Pass `detail="full"` for the old
shape, which is unchanged. Means, medians, samples, counts and the per-column
summaries leave the default; `detail="full"` or `describe_column` gets them.
Listed text values go through the default redaction, as in `describe_column`.

⚠ For a column whose distinct count is estimated (`~N`), the "most frequent"
values are counted over the first 5,000 distinct values seen, so the order is
approximate.

⚠ It is not a win on every file. Its cost is about 20 to 35 tokens per column
whatever the row width, so on a narrow file of short values `head -n 21` can
cost about the same.

### Changed - the MCP wire sends compact JSON

`call_tool` serialized every result with `indent=2`. It now uses
`separators=(",", ":")`. Any JSON parser reads both the same; every tool's
responses cost fewer tokens (about 30% on `describe_dataset`'s full view).

### Fixed - datetime min/max compared text, not dates

`datetime_min` / `datetime_max` kept the smallest and largest TEXT. For US
dates text order is not date order: on the LAPD file `DATE OCC` reported a
latest date of 12/31/2023 while the file runs to 12/30/2024, and `Date Rptd`
reported 12/31/2024 while it runs to 03/28/2025. The range now compares a
parsed date and keeps the original text. The 12-hour AM/PM pattern now comes
before the unanchored 24-hour one, so `datetime_format` reads
`%m/%d/%Y %I:%M:%S %p` for such data instead of `%H`.

⚠ **Existing indexes are re-profiled, not patched.** A new
`profile_version` (2) is stored in `index.json`; `needs_reindex()` returns True
for anything profiled under older rules, so `index_local(incremental=True)` on
an unchanged file re-profiles it once. Legacy indexes read as version 1.

### Fixed - "-" and "." in a text column are values, not nulls

`"-"`, `"."`, `"none"`, `"na"`, `"n.a."` and `"N.A."` were null in every
column, and the row store wrote NULL for them, so a value the file holds could
not be seen through any tool. On the LAPD file one `Vict Sex` of "-" was
counted with the 144,631 empty cells. They are now null only in integer, float
and datetime columns, where a value cannot be text, and are kept as values in
text columns. The tokens still null everywhere are the pandas default NA
strings we already used, plus Excel's `#NULL!`. Placeholders still take no
part in type inference, so a numeric column that uses "-" for missing stays
numeric.

⚠⚠ **Tradeoff.** A text column's `null_count` and `null_pct` drop by its
placeholder count; the placeholder appears in `distinct`, top values and
group-by results; an `IS NULL` filter no longer matches it. Numeric and datetime
columns are unchanged. To find them, profiles now carry `null_tokens`, the
non-empty tokens counted as null (`{"N/A": 12}`), shown by `describe_column`.

### Fixed - a local sdist shipped `CLAUDE.local.md`

A per-developer file ignored by a global gitignore, so CI never has it, and a
local build (the one an upload uses) put it at the sdist root.
`test_sdist_exclusions` caught it. It is in the sdist `exclude` now.

### Fixed - the Sonnet rate was written for a date that never arrived

`storage/token_tracker.PRICING` carried `claude_sonnet` at **$3.00 / 1M input
tokens**. Sonnet 5 is **$2.00**. It launched at $2 as introductory pricing with
an increase to $3 scheduled for **2026-09-01**, and Anthropic cancelled that
increase before it applied; $3 is the superseded Sonnet 4.6's rate. The rate is
now 2.00, verified against the Base Input Tokens column of
<https://platform.claude.com/docs/en/about-claude/pricing>, which carries the
note that the scheduled increase "will not occur".

The value is emitted in the `cost_avoided` / `total_cost_avoided` blocks on
`describe_dataset`, `describe_column`, `get_rows`, `sample_rows`, `aggregate`,
`join_datasets`, `get_data_hotspots` and `get_session_stats`, so every one of
those responses overstated the Sonnet figure by 50%.

⚠⚠ **A constant written for a FUTURE date is wrong for the whole interval
before it, and reads identically to a stale one.** The table's header said "As
of 2026-06-24", which makes a value look checked. It was wrong on that date too.

⚠ **The key name is unchanged.** `claude_sonnet` is emitted verbatim on the
wire, so renaming it would break anything parsing those blocks. The model
identity moved into the comment instead, and each line now names exactly one
model -- a key that names a family inherits whichever member's price someone
last looked at, which is the whole defect in one sentence.

### Added - a value pin on `PRICING`

This repo had **no test referencing `PRICING` at all**, not even a key-presence
check. Nothing here would have noticed any of the four rates changing, in either
direction. `tests/test_pricing.py` (7) restates the rates as literals sourced
from the pricing page and asserts the table matches, plus a `cost_avoided()`
round trip. ⚠ The restatement is the point: a pin that imports the value it
checks asserts nothing. Verified by putting 3.00 back -- 3 tests go red.

⚠ `claude_opus` ($5.00) and `claude_haiku` ($1.00) were **already correct** and
are untouched; both were re-checked against the same page.

⚠ **`gpt5_latest` is untouched and unverified.** It is not an Anthropic model
and no source was consulted for it. The pin fixes its current value so it cannot
drift unnoticed; that is not a claim that $10.00 is right.

Suite 888 -> **895 passed / 2 skipped** under CI's `uv run pytest tests/`; skip
count unchanged.

## [1.31.13] - 2026-08-31

### Fixed - `schema_tokens_avoided` was published with no time basis

`get_session_stats` -> `tool_surface` reports `schema_tokens_visible`,
`schema_tokens_catalog` and `schema_tokens_avoided`. A bare token count carries
no time basis, and a reader supplies the wrong one: **per request**.

That reading is wrong, and jcodemunch measured how wrong. The tool-schema block
is stable across requests, so it is paid at full rate roughly **once** per cache
lifetime and at cache-read rates thereafter. Its `benchmarks/codex_surface/`
measured **86% of baseline input cached** (1,938,176 of 2,247,575 tokens), and
says in its own words that any framing of "N tokens in every request" is wrong
-- *and that the repository said exactly that before measuring*. So the number
overstated the dollar impact by roughly an order of magnitude, in the direction
that flatters us.

Every count now ships beside `schema_tokens_basis` and
`schema_tokens_basis_note`.

⚠ **The arithmetic is unchanged, deliberately.** The count answers a real
question -- how much payload the tool surface carries -- and a silently
discounted one answers neither that nor the cost question. The fix is a label.

⚠⚠ The two constants live in one new module, `schema_token_basis.py`, and are
imported. A second copy that agrees today is exactly what makes a later
divergence invisible; a test fails if the literal appears in a second module.

⚠ **jdocmunch-mcp still shipped this field unbased as of 2026-08-30.** Named
here, not fixed from here.

### Added - the tool tiers are measured, and `standard` is barely a lever

`JDATAMUNCH_TOOL_PROFILE` has offered three tiers since v1.23.0 and **nobody had
ever measured what any of them moves.** New regenerable harness
`benchmarks/harness/run_tier_surface.py` + committed artifact
`benchmarks/tier_surface.json`:

| Tier | Tools sent | Schema tokens | % of `full` |
|------|-----------:|--------------:|------------:|
| `core` | 11 | 3,032 | 34.2% |
| `standard` | 36 | 8,380 | 94.4% |
| `full` | 39 | 8,878 | 100% |

⚠ **`standard` drops three tools and 5.6% of the payload.** Offered as a token
lever it moves almost nothing, and the config surface implied otherwise. It is
kept -- it is a coherent capability bundle, dropping the runtime-ingest and
forensic tools -- but the tier table in `server.py` now says plainly that it is
not a way to save tokens. **A setting that implies a saving it does not deliver
is the same defect class as an unstated basis**, so it is documented rather than
quietly deleted. `core` is the tier that moves the number.

⚠⚠ The harness weighs what a client **actually receives**, via
`server._filter_tools`, not the raw catalog filtered by the tier bundle. Those
differ by the force-included `_ALWAYS_PRESENT_TOOLS`; jcodemunch's first attempt
did the latter and was wrong by three tools in every tier. It imports
`server._schema_weight` rather than reimplementing it, and a test asserts the
harness and the shipped receipt agree tier by tier.

### Added - a ratchet on the defect this server does not have

jcodemunch v1.108.311 refuses a mid-session tool-tier switch that cannot repay
the prompt cache it invalidates. **That machinery is deliberately NOT ported**:
this server resolves `JDATAMUNCH_TOOL_PROFILE` at startup and never re-publishes
its tool list, so there is no invalidation to price. That is a property of the
tree, not a law. `tests/test_schema_token_basis.py` fails if
`send_tool_list_changed` or `notifications/tools/list_changed` appears in `src/`
without a switch-cost helper beside it -- verified in both directions against a
temporarily reintroduced call.

### Fixed - the release instructions in our own brief named a command that cannot run here

`CLAUDE.md`'s `## Releasing` section told a maintainer to publish with
`python -m build` + `twine upload`. Both halves fail on this box, and the
failure already cost a release: it stopped jdocmunch-mcp 1.132.0 mid-publish on
2026-08-12, and that release's notes named this repo as the next victim, because
jdata builds with hatchling too.

Measured here on 2026-08-29: `uv run python -m build` dies with *No module named
build* -- `build` is not in the project venv at all, so the documented FIRST step
of a release cannot be run as written. The global twine validates metadata with
the global `packaging`, which accepts `Metadata-Version` up to **2.3**, while an
always-latest hatchling fetched into `build`'s isolated env emits 2.5.

⚠⚠ **`pip install -U packaging` is the wrong fix**, which is the part worth
writing down. That interpreter is shared, and two installed packages pin
`packaging<25` (`langchain-core`, `streamlit`) -- upgrading breaks working
packages to satisfy a release tool. `uvx` resolves twine and its `packaging` in
a throwaway env, leaves the global alone, and does not rot when metadata 2.6
arrives.

⚠ **The `twine check` line is the load-bearing one, not the upload.** Without it
a metadata failure surfaces DURING upload, possibly after the wheel is on PyPI
and the sdist is not. A half-published version cannot be re-uploaded.

⚠ The neighbouring `python -m build` in the `release.yml` bullet is **correct and
untouched**: CI installs `build` and `twine` fresh in a clean runner, where none
of this applies. The defect was only ever in the instruction aimed at a human.

### Added - two release lessons that lived only in a gitignored skill, and a binding test

Both existed in jcm's release skill, which is gitignored and therefore
machine-local; neither had ever reached a suite brief. **A lesson stored where
only one checkout can read it propagates to nobody.**

- **Read CI before the irreversible step.** Four consecutive jcm releases
  (.259-.262) were published, tagged and uploaded on a RED build because nobody
  read the check. jdata's shape is its own: the GitHub release is gated on Tests
  passing, **but PyPI is manual**, so a human can still upload against red. The
  brief now names the `gh run list` command and says to read it before the
  upload.
- **The MCP registry's nested-row trap.** Each row is
  `{server: {...}, _meta: {...}}` (schema 2025-12-11); `name`/`version`/
  `packages[]` live under `server`, `isLatest`/`publishedAt` under
  `_meta["io.modelcontextprotocol.registry/official"]`. **A flat `row["name"]`
  read returns ZERO rows on a publish that completely succeeded** -- measured at
  0 of 45 on a confirmed-good publish. It is a second false negative on top of
  the known paging trap and, unlike that one, it **survives `&limit=100`**, so
  the documented remedy does not help and the symptom is indistinguishable from
  a failed publish. **Never re-publish on a zero-row read.** jdata has been in
  the registry since 2026-08-06 and had no warning written down.

`tests/test_release_tooling_binding.py` (11) binds each documented command to the
thing it must agree with, so the next drift fails CI instead of failing a
release. ⚠ It asserts on the **fenced commands** of the manual-PyPI bullet, not
on its prose -- the prose legitimately names `python -m build` to say it does not
work, and the first draft of the guard flagged exactly that. It also pins the
CI-workflow bullet's `python -m build` as CORRECT, so a future over-broad "fix"
of both lines goes red. ⚠ Every assertion was watched fail first: 9 against the
unedited file, and the remaining 2 against a reintroduced defect each
(`python -m twine` written back into the command block; the workflow bullet
rewritten to uvx).

### Added - the sdist ROOT ALLOWLIST, the half 1.31.12 did not have

1.31.12 added a credential canary: it proves that NAMED bad paths are absent
from the sdist. ⚠⚠ **A scratch file has no name to plant a canary under**, which
is how jcodemunch-mcp 1.108.305 shipped `relnotes.md` -- a copy of its release
notes, swept up by a `git add -A` in the release commit -- inside a published
sdist. The allowlist that fixed it there found a second instance (`suite.log`)
minutes later. **An allowlist catches the class; a denylist catches the
instance.**

`tests/test_sdist_exclusions.py` builds a real sdist and asserts every root file
is on a written-down list, in BOTH directions: an entry naming a file that no
longer ships makes the list stop describing the artifact, and that reverse
assertion is what catches a wholesale copy of a sibling repo's list. Plus a
per-member size budget -- jdocmunch-mcp shipped a 5.9 MB image in `tests/` as
87% of its own source distribution until its 1.123.2, as a TRACKED file that
exclusion rules and untracked-file scans were both blind to.

⚠ Found by porting from jdocmunch-mcp 1.138.0, where the same gap existed. All
three servers carried the same `.claude/`-only exclude and only jcm had the
guard: **a setting fixed in one repo of a suite is fixed in one repo.** Both
halves proven by putting each defect back.


## [1.31.12] - 2026-08-24 - The sdist credential guard

### Added - the sdist credential guard, ported by intent from jcodemunch-mcp

Test-only. `tests/test_build.py` (8) — jcm has had this since its own leak
(v0.2.0-0.2.5 shipped inline tokens from `.claude/settings.local.json` to PyPI
and were yanked); this repo carried the `pyproject.toml` exclude with **no test
behind it**.

⚠⚠ **Ported by INTENT, not verbatim, and copying it would have failed on the
first run.** jcm asserts `.claude/` appears in the repo `.gitignore`. Here that
is FALSE: the file is ignored through the developer's GLOBAL gitignore, so
`git status` never shows it, a fresh clone never has it, and **a CI guard that
greps the checked-out tree cannot fire.** The pyproject exclude is not one of
two defences here, it is the only one — which this repo's own exclude comment
already said, and which is why the guard now inspects a real artifact instead
of a config file. It builds the sdist with `uv build` (1.3 s; neither `build`
nor `hatchling` is in this venv, and `uv` already is).

⚠ **Non-vacuity is the specific hazard.** `.claude/settings.local.json` must
exist in the working tree when the test runs, or an sdist omitting it proves
nothing — absence of output would merely reflect absence of input. The
precondition is asserted and skips VISIBLY when it does not hold, rather than
passing quietly.

⚠⚠ **Two defects in the guard itself, both caught by running it against the
reintroduced leak rather than only against a clean tree.** (1) A substring
check on `.claude` flagged `.claude-plugin/plugin.json`, a legitimately shipped
MCP manifest — **a guard with false positives is one nobody believes**, and the
broad path pattern already had it right by matching the separators. (2) The
config test asserted `".claude/" in text` and **PASSED with `exclude` emptied
to `[]`**, because `.claude/` also appears in the explanatory COMMENT three
lines above the setting; it parses the TOML now. **A text-scanning ratchet a
comment satisfies reads as coverage while asserting nothing.**

With the exclude removed, 3 tests go red. Also scans artifact CONTENT, not only
paths — a token pasted into an innocently named file passes a path check.
`AKIAIOSFODNN7EXAMPLE` is exempted by value: it is AWS's own documentation
placeholder and a required fixture in `tests/test_redact.py`.


## [1.31.11] - 2026-08-24 - Two guards in the absence path, one tripped by our own write

### Fixed - two guards in the absence-verdict path, one tripped by our own write

Found by sweeping this repo for the four defect classes jcodemunch-mcp hit in
its 1.108.296. Neither had a symptom anyone could report: both produced a
verdict that merely READ as cautious.

**(1) The index-rewritten probe was tripped by jData's own write.**
`index_changed_since_load` was sampled AFTER the scan, and `_semantic_scores`
lazily embeds any column with no vector yet and PERSISTS it
(`set_many`/`set_meta`) into the same `data.sqlite` the probe stats. So the
FIRST semantic search of every dataset reported the dataset as rewritten
underneath itself.

⚠⚠ **Measured, same query and same data, zero rows both times: the first
search returned `degraded` ("absence is NOT proven") and the second returned
`absent` ("strong evidence no such column/value is present"). `index_changed`
was the ONLY differing input to `build_verdict`** — `semantic_available` was
True in both. The wrong verdict is the one that fires on every dataset's first
search, and it withdraws the absence claim this product exists to make.

⚠ Sampled before any channel runs now. That does not weaken the guard: an mtime
is a PROXY for "rows were rewritten by someone else", and our own write is a
known false positive for it, so excluding it repairs the proxy. A rebuild
already in flight when the scan starts is still caught; one that begins
mid-scan is not, and `_meta.rewrite_probe` says so rather than leaving a reader
to assume the probe covers the whole call.

⚠ A pure `get_all()` does NOT move the mtime despite `_connect()` running
PRAGMA and `executescript` on every connection — measured, delta 0. Only the
lazy-embed write does. The first reading of this was wrong in the direction of
overstating it.

**(2) The `degraded` note named a cause that was not the cause.** `_NOTES` is
keyed on STATE, and two conditions produce `degraded`. An index-rewritten
degrade was therefore served the semantic-channel text — "the embedding channel
was unavailable ... Configure an embedding provider (or run embed_dataset)" —
in calls where `semantic_available` was True and the channel had just been used
successfully. ⚠⚠ **It did not merely omit the cause, it asserted a different
one and prescribed a fix for a problem the caller did not have.** `_note_for`
keys on the cause; the semantic wording is unchanged and still reached by its
own path. ⚠ An unrecognised cause falls back to the state note, so a future
third cause is UNSPECIFIC rather than wrong — a gap, never a false statement.

`tests/test_verdict_self_tripped_probe.py` (11). Each fix was run against the
reintroduced defect, and each revert turns exactly its own tests red. The
lazy-embed write is separately asserted to still happen, so the regression
cannot start passing because the precondition quietly disappeared.


## [1.31.10] - 2026-08-23 - A skipped module hid how many tests it held

### Fixed - a skipped module hid how many tests it held

`tests/test_excel_parser.py` reported as **one** `1 skipped` line while holding
**29 tests, 19 of which pass on an ordinary dev box.** The suite summary read
`817 passed, 2 skipped` and would have read exactly the same if those 19 had
run. Test-only change; nothing user-facing moves.

⚠⚠ **The mechanism: `pytest.importorskip` at MODULE scope raises during
IMPORT**, so the whole file collapses to a single line however many tests are
in it. Three sites did this - both classes in the excel module and the parquet
module's `pytestmark`.

⚠ **The construct was inert on its own terms as well**, which is why nobody
read it twice:

    not pytest.importorskip("xlrd", reason="...") or False

`importorskip` returns the MODULE, so `not module` is False and `False or
False` is False. **The `skipif` condition never fired.** Every skip came from
the import side effect - the part that hides the count.

Replaced with `importlib.util.find_spec(...) is None`, which asks the same
question without raising: the module imports, every test is collected, and only
the tests needing the absent package report as skipped.

⚠⚠ **Found by comparing TOTALS across interpreters, not passed counts:**
819 local against 839 under `uv run --python 3.13`. From `N passed` alone an
absent module looks like nothing at all. The two now agree at 841.

⚠ `tests/test_optional_dep_skips_are_visible.py` bans module-scope
`importorskip` across the suite and separately asserts both modules yield real
test items - the outcome as well as the mechanism, so a future rewrite that
hides them another way still fails. Verified by reintroducing the pattern.
Inside a fixture or test body `importorskip` stays correct and visible;
`conftest.py` uses it that way deliberately.

## [1.31.9] - 2026-08-23 - The one string that survives tool deferral

### Added - the one string that survives tool deferral

The MCP `initialize` response now carries an `instructions` string. It did not
before: the transport called `create_initialization_options()` bare, so the
field went out empty and nothing anywhere said so.

The cost is invisible in a normal session and concentrated in a deferred one. A
host over its schema budget sends tool NAMES and withholds the JSONSchemas until
a `ToolSearch`-style lookup fetches them. That is 39 bare strings here,
with none of the descriptions. The spec delivers `instructions` on a separate
track from the tool list, so it arrives whole - in a plain MCP client with no
hooks and no skill listing it is the entire steering budget this server gets.

It does two things, in this order: load the working set in ONE lookup, a round
trip for the session instead of two calls per use, then a decision rule per tool
rather than a feature summary. 897 characters against a 1,000 cap; nothing
proves a longer string survives un-truncated.

### Fixed - `serverInfo` named the SDK's version, not ours

`Server("jdatamunch-mcp")` was constructed with no `version=`, so the SDK filled the
field with its own package version. Every host that displays a server version
displayed the mcp package number instead of 1.31.8.

⚠⚠ **Green tests do not prove the wire carries a real number.**
`__version__` falls back to `"unknown"` when distribution metadata is absent,
which is every `PYTHONPATH=src` run. That fallback is deliberate and older than
this fix: `"unknown"` is an honest could-not-establish, where the SDK's number
was a confident answer about a different package.

### The tests

`tests/test_mcp_instructions.py` binds the prose to the catalog, because prose
is what rots. It fails when the string names a tool the server does not
dispatch, when the `select:` query and the bullet list disagree about what to
load, and - parsing the dispatcher's own AST - when `server.run()` goes back to
a bare `create_initialization_options()`.

⚠⚠ **A handshake that sends nothing raises no error and serves every
request normally, so the only witness is a test.** Each of the three guards was
verified by reintroducing the defect it names and watching it fail, not only by
watching it pass.

⚠ Ported from jcodemunch-mcp v1.108.292. **A setting fixed in one repo of
a suite is fixed in one repo** - both defects were present here, unchanged,
and neither had a symptom anyone could have reported.

## [1.31.8] - 2026-08-20 - The licence became something you can point at

A licensing release, no behaviour change. PyPI published neither `info.license`
nor `info.license_expression` for this package, so an organisation with a
commercial licence had nothing to allowlist — not a wrong identifier, no
identifier. It has one from this version.

### The aside came out of the LICENSE

`He's kinda full of himself.` sat inside condition 2, in the middle of the
derivation-and-attribution obligation. It stays in jCodeMunch's README, where it
reads as the author's voice; a licence is the document a customer's counsel reads
before allowlisting, and a joke inside an operative clause makes a reader stop
and work out whether it is operative.

⚠ **Editorial, and deliberately so.** It grants and removes nothing, so the
licence version and the identifier are untouched — a downstream allowlist on
this identifier is not churned. jcodemunch-mcp #521 pins that distinction with a
digest; these files state no licence version yet, so the same routing is a
convention here rather than a check.

### PyPI published no license identifier at all (#4, @marcelruhf)

`pyproject.toml` had no `license` key, so PyPI left `info.license` and
`info.license_expression` empty and a commercial user could not allowlist us
by identifier. Packaging metadata is PEP 639 now:
`license = "LicenseRef-jDataMunch-Dual-Use"` plus
`license-files = ["LICENSE"]`.

The LICENSE file still ships, at `dist-info/licenses/LICENSE` in the wheel.

⚠ **PyPI metadata is immutable per version, so 1.31.8 is where this starts.**
Every version up to and including 1.31.7 keeps empty licence fields, permanently.

⚠⚠ **The report named one surface and the licence is declared on three.**
`.claude-plugin/plugin.json` and the mcpb manifest both said
`LicenseRef-Dual-Use` — no product prefix — so an allowlist keyed on the
identifier still needed two entries. That is the reported defect one surface
over, and fixing only what was reported would have left it. Both now name the
same identifier, and the mcpb generator DERIVES it from `pyproject.toml` rather
than carrying its own copy, which is how the two spellings drifted apart to
begin with.

⚠ **LICENSE has no Version line, so the identifier has no version suffix.**
jcodemunch-mcp #518 pins the suffix to LICENSE's `Version X.Y` so 1.2 cannot
ship under 1.1's identifier. The same ratchet is here: if a Version line
appears without a matching suffix (or the reverse), the build fails.
`tests/test_license_identifier_agreement.py` is that pin.

## [1.31.7] - 2026-08-16 - Eleven tools that graded something without saying what they did not grade

Suite-wide pass against the tool-description rubric in
[arXiv:2602.14878](https://arxiv.org/abs/2602.14878); method and numbers in
jcodemunch-mcp `benchmarks/description_smells/`. jdatamunch carried the Unstated
Limitation smell on 20 tools, 11 of which were real gaps.

The health and suggestion tools were the worst of it, and in the way that matters
most for a data tool: they graded something without saying what they were not
grading. `get_dataset_health` now says it grades structure and completeness, not
whether the values are right. `validate_index` says it checks the integrity of the
index, never the correctness of the underlying data. `suggest_keys` says its
candidates come from profile statistics and should be confirmed against the source
system before anyone treats one as the key.

`list_datasets` was one sentence and is now three.

## [1.31.6] - 2026-08-09 - JSON-RPC gets a private stdout

Suite parity with jdocmunch-mcp 1.129.0 ([jdoc#110](https://github.com/jgravelle/jdocmunch-mcp/issues/110)).
Found by auditing the siblings after fixing it there, not by a report.

The MCP stdio transport writes framed JSON to stdout, so any other write to
that stream breaks a response.

⚠⚠ `contextlib.redirect_stdout` never closed this. It rebinds `sys.stdout` and
nothing more, so it does not cover a C extension calling `write(1, ...)`
(tqdm, tokenizers, torch), a subprocess that inherited fd 1, or another thread.
`embeddings.py:93` builds a `SentenceTransformer` **inside `embed_dataset`**,
so a first embed on a machine without the model cached downloads it mid-request
and its native progress output goes straight at the JSON-RPC stream. jdatamunch
has no startup warmup, so nothing pulled that load off the request path.

`stdio_guard.claim_stdout()` duplicates the real stdout, points fd 1 at stderr,
and hands the duplicate to `stdio_server(stdout=...)`, which already accepts
one. Afterwards fd 1 **is** stderr for the whole process and the framed stream
is reachable only through the transport's handle.

⚠ Chatter written by a launcher *before* this process starts is already in the
pipe and cannot be retracted after exec. This closes everything written from
our own process onward.

⚠ Fails open under pythonw or a replaced `sys.stderr`: the swap is skipped, the
server starts as before, and says so on stderr.

`tests/test_stdio_guard.py`, 8 tests, driven through real subprocesses — an
in-process test of a descriptor-level swap would be testing the mock.

## [1.31.5] - 2026-08-07 - The lint gate actually runs

v1.31.4 added a lint job that could not execute. Two defects in it, both found by
CI rather than locally, and the second is the interesting one.

**1. `ruff` was not in the dev group.** The job ran `uv sync --group dev` and then
`uv run ruff check src/`, which failed with `Failed to spawn: ruff`. Locally
`uv run ruff` fetches it on demand, which is exactly why its absence was
invisible: the command that "worked" on my machine could not work in CI.

**2. The rule set was whatever ruff shipped that week.** With `ignore`-only
config, ruff applies its DEFAULT selection, and that default is not stable across
versions. Reproducing CI in a clean environment:

```
config unchanged, ruff 0.16.2  ->  446 findings (YTT/ASYNC/S/BLE/B/UP/I)
intended rule set              ->   10 findings
```

jcodemunch-mcp never saw this because it tracks `uv.lock`, which pins ruff. This
repo gitignores its lock by design, so an unpinned `ignore`-only config means the
gate's strictness changes underneath it on someone else's release schedule.

`[tool.ruff.lint]` now declares `select = ["E4", "E7", "E9", "F"]` explicitly:
pycodestyle's correctness subset plus pyflakes. Widening it becomes a decision
someone makes, not something a ruff upgrade does to you. Applied to all three
servers in the suite, including jcm, which was exposed the moment anyone re-locked.

v1.31.4's package was sound: all eight test matrix jobs passed, and the source is
unchanged here apart from this configuration. Only its new lint job was broken.

## [1.31.4] - 2026-08-07 - A lint gate

CI had no lint job. It has one now, added alongside jdocmunch-mcp.

`ruff check src/` runs once on Linux, outside the test matrix, with rule
selection and grandfathered ignores in `[tool.ruff.lint]`.

### What it found here

Nothing dangerous, which is worth saying plainly rather than implying the gate
rescued this repo. **jdata was already clean on F821 (undefined names)** -- the
rule that represents a runtime crash. jdocmunch-mcp was not, and had shipped one
inside an `except` block, which is what prompted adding gates to both.

Fixed while making the gate green: 9 unused imports, 3 f-strings with no
placeholders, and one `== None` that should be `is None` (a plain dict `.get()`,
not a pandas elementwise comparison -- checked before changing it). All
mechanical; the suite is unchanged at 794 passed.

Grandfathered with counts and reasons, not silently excluded: `E702` (8 terse
one-line guards) and `F841` (2 dead locals).

### One thing deliberately not copied from jcm

jcodemunch-mcp's lint job runs `uv sync --locked`. That would **fail here**:
`uv.lock` is gitignored in this repo, so there is no lock to honour. The job uses
plain `uv sync --group dev`, matching this repo's own test job.

Second time in two releases that copying a sibling's step verbatim would have
broken something. Copy the intent, not the step.

## [1.31.3] - 2026-08-07 - Text-mode IO and CLI output declare their encoding

Suite parity with jcodemunch-mcp, which swept three directions of the same cp1252
hazard. This repo was scanned separately; nothing about a defect living in one
server implies it lives in its siblings, and nothing implies it does not.

| Direction | Found here |
|-----------|------------|
| subprocess **input** | 0, already clean since the 2026-08-03 sweep |
| our own **output** | 0 |
| **file IO** | 7 sites |

### File IO

`open()`, `Path.read_text()` and `Path.write_text()` use the platform default
when no encoding is given, which is cp1252 on Windows. Reading a UTF-8 file then
raises on the five bytes cp1252 leaves undefined (`81 8D 8F 90 9D`) and silently
mangles everything else. Fixed at the savings tracker (4) and the repo-SHA markers (3).

⚠ Every one of these holds ASCII-only content today (JSON with ASCII keys, and git SHAs), so nothing
was corrupt. The exposure is a future non-ASCII value landing in one of them.
Stated plainly rather than dressed up as a bug fix.

### Output

Nothing non-ASCII is emitted here today, so nothing is broken. `_force_utf8_stdio()`
is added anyway, at the top of `main()`, because the defect arrives with the next
character someone adds and it arrives as a crash on a user's machine that nobody
can reproduce interactively -- jcm shipped exactly that for an unknown number of
releases, since it only appears through a pipe. The tests assert the mechanism
rather than a repaired symptom, and say so.

### Guards

Two AST guards ported from jcodemunch-mcp, each with an **empty ratchet**: a new
unencoded call fails, and a listed exemption that gets fixed must be deleted so
the set cannot decay into a permanent excuse.

The file-IO scanner matches the file mode **by value** rather than by argument
position, because `open(file, mode)`, `path.open(mode)` and `wave.open(file,
mode)` put it in three different slots -- and two earlier position-based versions
each produced a different class of false positive. It is tested in both
directions: correct code must not be flagged, broken code must be. A guard with
false positives is one nobody believes, and a ratchet nobody believes collects
exemptions.

⚠ The non-vacuity floor is sized to THIS repo's tree (60+ files), not copied
from jcm. A floor larger than the tree fails forever; a floor of 1 passes over a
scan that collapsed to nothing.

### A finding that turned out not to be one

While bumping version pins I noticed `uv.lock` recording an older version than
`pyproject.toml`, and started writing it up as drift that jcodemunch-mcp's
`test_lockfile_version_sync.py` gate would have caught.

It is not drift. **`uv.lock` is gitignored in this repo, deliberately** -- CI runs
plain `uv sync`, not `uv sync --locked`, so a committed lock would silently change
dependency resolution. The file is a local artifact and cannot drift across
releases because it was never in a release.

Recorded here because the near-miss is the useful part: porting jcm's lockfile
gate would have shipped a test that fails on a fresh clone, where no `uv.lock`
exists. jcm tracks its lock and this repo does not, and that asymmetry is a
decision, not an oversight. Suite parity is for behaviour contracts, not for
whatever the other repo happens to have in `tests/`.

## [1.31.2] - 2026-08-07 - a truncated response said so in a field the default config deletes

`enforce_budget` trims rows and columns to fit the response token budget and
records what it dropped in `_meta.truncation`. This server strips `_meta`
entirely by default (`get_meta_fields()` returns `[]` unless
`JDATAMUNCH_META_FIELDS` is set), so the notice was deleted before any caller
saw it.

Measured on a 600-row fixture: trimmed to 104 rows, disclosure gone, and the
response is indistinguishable from a complete one.

**A silently shortened answer is worse than a refused one, because the caller
cannot tell the difference.** An agent reading 104 rows as the full result will
draw conclusions about data that was never shown to it -- which for a tabular
retrieval server is the failure mode that matters most.

The truncation record is now captured before `meta_fields` filtering and
re-attached TOP-LEVEL afterwards, as `truncated` plus a `truncated_note` that
states the response is not complete and names `JDATAMUNCH_MAX_RESPONSE_TOKENS`.
That is the same treatment the absence ref (v1.26.0), the budget block
(v1.21.0) and the `empty`/`hint` keys (v1.28.0) already get, for the same
reason: a token the default config deletes is a token the agent never reads.

Truncation behaviour itself is unchanged. Omitted when nothing was trimmed.

Found while checking whether the four defects fixed in jdocmunch 1.124.0 had
siblings here. Two of the four did not (`lstrip("./")` does not appear in this
tree, and the argument contract has been present since the jcm v1.108.175
port). This one is jData's own variant of the same class.

Tests: `tests/test_truncation_disclosure.py` (10), including an end-to-end run
on a real indexed CSV asserting a caller receives `truncated` under the DEFAULT
config, and an omit-when-empty control.

## [1.31.1] - 2026-08-05 - README rewritten as a landing page; SECURITY.md added; benchmark figures corrected

- README restructured and reduced 656 -> 200 lines, with a new Limitations section. Corrected two commands that did not exist: jdatamunch-mcp has no CLI subcommands, so `index-local` and `--version` were wrong.
- SECURITY.md added. The README linked a security policy and none existed. Documents the four network destinations, the security.py validators, and every JDATAMUNCH_* variable affecting data movement.
- benchmarks: reduction was published as `100.0%`; the true values are 99.9957-99.9965%. run_benchmark.py rounded to 1dp, which asserts total elimination. Fixed in the harness so a regeneration cannot reintroduce it.
- benchmarks: the grand total assumed the file is re-read for every task, multiplying the headline saving 5x. Both totals now published side by side with the assumption stated.
- benchmarks: METHODOLOGY claimed cl100k_base agrees with Claude estimates within ~5%. Claude 4.7+ uses a newer tokenizer producing ~30% more tokens; the claim is corrected.
- No code change to the server. Docs and benchmark harness only.

## [1.31.0] - 2026-08-04 - offloadable-work annotation, off by default

`describe_column` can now tell you whether the work its payload enables is
grunt-work a cheaper model can do. Set `JMUNCH_OFFLOADABLE=1` (or
`JDATAMUNCH_OFFLOADABLE=1` for this server alone) and the reply carries an
advisory `_meta.offloadable` block. Off by default.

**We label. We never route, execute, or hold model credentials.** No new
process, no network call, no new tool, no model of ours runs.

Routers classify the *prompt*. This sits downstream of retrieval and classifies
*the evidence just assembled*: whether the profile is actually in the payload,
how many datasets it spans, and whether the source-file reading came back
unknown. Tri-state, reason-coded, fails closed.

⚠ **A default call is refused, and that is correct rather than a gap.** jData
does not assert index freshness it cannot back, so the cheap reading answers
`unknown` and the criterion refuses on it. Pass `verify_source=True` — which
re-hashes the source file and is the only thing that actually establishes
currency — and a clean profile is labelled `offloadable`. `verify_with` points
at exactly that call. **The annotation is only ever as strong as the evidence
behind it, and here you can see the difference the evidence makes.**

Identical field contract in jcodemunch-mcp (symbols/files) and jdocmunch-mcp
(sections/documents): the vocabulary is *units* and *containers*, and a pinned
`CONTRACT_DIGEST` plus a generated contract test fails the build in any of the
three that drifts.

Additive: one new `_meta` key, emitted only when gated on. No tool-count, schema
or `INDEX_VERSION` change. Tests `tests/test_offload_contract.py` (23).

## [1.30.0] - 2026-08-04 - describe_column discloses whether its source still matches

A column profile is a claim about data on disk. `describe_column` returned that
profile with no indication of whether the file it describes had changed, or been
deleted, since indexing — so a caller could not tell a current profile from one
describing a file that no longer exists. It now emits `_meta.freshness` and
`_meta.verdict`.

⚠ **`fresh` is reachable ONLY through the new opt-in `verify_source=True`, and
that is the design rather than a limitation.** jData's standing product call
(2026-07-24) is that a permanent `index: "fresh"` asserts currency this product
cannot back, which is why the index channel appears only as a positive
detection. This change keeps that rule exactly:

* the cheap default reading proves `stale` or `missing_source` with a `stat`,
  and otherwise says `unknown` — it never asserts `fresh`, and it emits no index
  channel at all when it has proven nothing;
* `verify_source=True` re-hashes the source file, which is the only thing that
  actually establishes currency. Opt-in, because a source can be hundreds of
  megabytes and this runs on ordinary read calls.

A matching size does NOT prove matching content, and the `unknown` reading says
so in its own `reason` rather than leaving a caller to infer it. An in-place
edit that preserves the byte count is invisible to the cheap path and caught by
the hash — there is a test for exactly that, and it is why the two readings
exist separately.

New `DataStore.source_freshness` and `DataStore.verify_source`. A test pins that
`source_freshness` can never return `fresh`, so a later caller cannot obtain
that answer cheaply.

Additive: new `_meta` keys and one defaulted kwarg. No tool-count, schema or
INDEX_VERSION change. Tests `tests/test_source_freshness.py` (13); suite 725
passed / 1 skipped.

## [1.29.0] - 2026-07-25 - an ignored argument cannot prove absence

### Fixed

- **A misspelled parameter no longer produces a citable absence proof.** Suite
  parity with jcodemunch-mcp v1.108.175, where the defect was found live: a
  `search_text` call passed `regex=true` when the parameter is `is_regex`. Every
  tool in all three servers reads its arguments key-by-key
  (`arguments.get("limit", 20)`), so the flag was dropped in silence, the call
  that ran was not the call that was asked for, and the response still reached
  `state: "absent"` and minted a citable absence ref.
- `call_tool` now compares each call's arguments against the tool's published
  `inputSchema` and, when keys were discarded, downgrades an `absent` verdict to
  `degraded` and discloses the ignored keys.

### Notes

- **Disclose on every state, refuse only the absence CLAIM.** Rows an `ok` scan
  returned were really in the dataset and are still the best available answer;
  only the claim that nothing exists is unfounded. Because the refusal is
  expressed as a downgrade, `handoff.absence_refusal` does the refusing and
  there is no second rule to keep in sync.
- ⚠ **jData difference from jcm: the disclosure rides TOP-LEVEL
  (`ignored_arguments` + `ignored_arguments_note`), not under `_meta`.** This
  server strips `_meta` entirely by default (`get_meta_fields()` returns `[]`),
  so a notice placed there would be deleted before the agent ever saw it — the
  same trap that forced the top-level `empty`/`hint` keys in v1.28.0 and the
  post-filter re-attach of the absence ref in v1.26.0. The verdict downgrade
  runs BEFORE filtering (while `_meta.verdict` exists); the disclosure is
  attached AFTER.
- **Deliberately never rejects the call.** Under the 1.x zero-surprise contract
  an unknown key has always been accepted, so a client sending a harmless extra
  must not start erroring.
- **An unknown schema accuses nobody** — an unreadable declaration returns
  nothing rather than guessing, so the check can never manufacture a warning
  about a legitimate key.
- New `tests/test_v1_29_0.py` (15). No schema or INDEX_VERSION change.

## [1.28.0] - 2026-07-25 - an empty index says so

### Added

- **`list_datasets` reports an empty store instead of returning a bare `[]`.**
  Suite parity; raised in correspondence on
  [jcodemunch-mcp#375](https://github.com/jgravelle/jcodemunch-mcp/issues/375).
  A user ran this server for months holding **zero datasets** and only found out
  by going looking: `list_datasets` returned `[]`, which reads identically to
  "installed and broken". Their words: "we would have fed both tools months
  ago."

  When nothing is indexed, the response now carries `empty: true` and a `hint`
  naming `index_local` and saying why it matters, so an empty search is not
  mistaken for evidence of absence.

  ⚠ Top-level rather than under `_meta`: `get_meta_fields()` returns `[]` by
  default here, so a nudge placed in `_meta` would be stripped before the agent
  ever saw it. Same key names as jcodemunch-mcp and jdocmunch-mcp.

  Additive and silent once anything is indexed. New `tests/test_v1_28_0.py` (4).
  Suite parity: jcodemunch-mcp v1.108.174. NO tool, schema, or INDEX_VERSION
  change.

## [1.27.0] - 2026-07-24 - a rewrite underneath a scan cannot prove absence (5th refusal rule)

Suite parity with jcodemunch-mcp v1.108.168 / jdocmunch-mcp v1.119.0 — but this
one is **enforced here, not merely disclosed**.

### Fixed

- **Absence evidence could be minted over a dataset that was being rewritten.**
  v1.26.0 shipped the absence contract with the rules jData's verdict can
  actually back: only `absent` proves absence, and a truncated row walk does
  not. Index freshness is *disclosed as untracked* rather than gated, because
  this product models none — a rule that reads as enforced and isn't would be
  worse than an honest limitation.

  A rewrite is different. "Was this rewritten while I read it" is a filesystem
  fact, not a freshness model, so unlike the stale gate it can be backed for
  real — the same way the truncation gate is real here. Zero results plus a
  detected rewrite now yields `degraded` instead of `absent`, and because
  `degraded` already cannot prove absence, the rule falls out of the existing
  "only `absent` proves absence" check.

- **`channels.index: "rebuilding"` appears only as a positive detection.** The
  siblings carry a permanent `fresh`/`stale` channel; jData does not, and adding
  one would assert currency this product cannot verify. The key is present when
  a rewrite is detected and absent otherwise: we can prove the dataset **is**
  being rewritten, we cannot prove it is current. The v1.26.0 disclosure
  ("index freshness: not tracked by this product") stands unchanged — this rule
  adds to it, never replaces it.

### Notes

- The dataset mtime deliberately spans **`data.sqlite` and its WAL**, not just
  `index.json`: the rows a search scans live in the SQLite store, so a reindex
  that rewrites rows must register even when the metadata monolith is untouched.
  A guard watching only `index.json` would have missed the common case.
- **Unknown is not changed**: an index with no stamped provenance, or one whose
  files are no longer readable, reports unchanged rather than degrading every
  verdict.
- Byte-identical for existing callers when nothing is being rewritten. NO new
  tool, NO tool-count or `INDEX_VERSION` change. New `tests/test_v1_27_0.py`
  (15).

## [1.26.0] - 2026-07-24 - absence evidence: cite a zero-result scan as proof (handoff/v2 phase 3, suite parity)

Absence evidence, suite parity with jcodemunch-mcp v1.108.166 / jdocmunch-mcp
v1.117.0 (jcodemunch-mcp#377 phase 3, design by @mightydanp). A zero-result
`search_data` could not be cited under v1 or v2: nothing was served, so there
was no id to reference. But "we searched the dataset and no such column/value
is there" is exactly the claim a data audit most needs attested, and the one
agents most often assert with no proof at all.

No new retrieval machinery. `verdict.build_verdict` already reports a state
(`ok` / `absent` / `degraded`), per-channel status, index coverage, and a
scorer pin. `handoff.note_absence` records those verdicts under a deterministic
ref (`absent:<sha256[:12]>` over `(tool, dataset, query, scope)`) and lets a
claim cite the scan itself. A `search_data` whose verdict is `absent` now
carries `_meta.absence_evidence.ref`; passing that ref to `finalize_handoff`
attests the absence. The ref is re-attached after the default `meta_fields`
strip, so it survives the token-efficient default.

**The refusal rules are the feature and they are strict.** Only `absent`
proves absence. `degraded` does not, because a keyword-only fallback is a
partial scan. A truncated row walk (`coverage.walk == "truncated"`) does not,
because the target may sit in the rows the ingest pass dropped. A refused scan
is still recorded, so citing one returns the reason (`refused_absence`, or
`refused_absence_claims` naming the claim) rather than a bare unknown-ref
error; an `absent`-but-not-citable live response says so in band via
`absence_evidence.citable: false` and `blocked_by`.

**Honest divergence from jcm/jdoc, disclosed in every rendered proof.** jData's
index does not model freshness: its verdict has no `index` channel, so the
stale-index refusal its siblings enforce cannot fire here. Rather than ship a
guarantee that reads enforced and isn't, every jData absence proof states
`index freshness: not tracked by this product` in the body. Absence stays
citable; the reader is told exactly what was and was not checked. Unknown
coverage renders as "not recorded for this index (scope unknown)" and is never
presented as a complete scope. The detail renders once, under its claim when it
has one, else in the global Evidence index.

Refs are content-addressed, so the same scan in the same scope is the same
proof and a narrowed scope is a different one. Session-scoped and in-memory,
capped, never written to disk. Receipt gains `absence_attested` when an absence
ref is cited, omitted otherwise. New `tests/test_v1_26_0.py` (25, incl. a live
`call_tool` chokepoint e2e). No new tool, no schema or tool-count change, no
`INDEX_VERSION` bump. Suite 644.

#377 stays open: phase 2 (evidence receipts) and phase 4 (caller-declared
requirement matching) remain deferred.

## [1.25.0] - 2026-07-23 - claim-scoped evidence (handoff/v2 phase 1, suite parity)

Claim-scoped evidence, suite parity with jcodemunch-mcp v1.108.165
(jcodemunch-mcp#377 phase 1, design by @mightydanp). A handoff section may now
carry caller-authored `claims`, each with its own `evidence_refs`. v1 proved a
cited ref was retrieved this session but never bound it to a sentence: refs
landed in one global block at the end of the body.

New `_validate_claims` takes `{id, statement, evidence_refs, classification?}`.
Ids are unique across the WHOLE handoff, not per section, since the id is the
citation anchor and two sections owning one id would make a citation ambiguous.
Statements and classifications are preserved verbatim; the server never
rewrites one. Each claim's refs are attested separately through the unchanged
`_validate_evidence`, so an unknown ref returns `invalid_claims:
[{claim_id, unknown_refs}]` and names the claim that cited it instead of
vanishing into one global failure list. `render_handoff` prints the claim as a
`###` heading with its evidence indented beneath.

Three decisions carried from the jcm implementation:

- The input picks the contract. No claims anywhere means the schema string
  stays `jdatamunch.handoff/v1` and the body is byte-identical to what v1 rendered;
  `claims_attested` is omitted from the receipt rather than reported as `0`.
  Any claim promotes the handoff to `jdatamunch.handoff/v2`.
- Claims can satisfy `evidence_refs`: the top-level list may be empty when
  claims carry refs, so a caller who scoped everything to claims need not
  restate it. Strictly more permissive; no existing call changes.
- Claim refs join the canonical evidence index, caller order first, so a v1
  consumer reading a v2 handoff still sees every reference where it expects.

Section `content` becomes optional only for a section carrying claims.
Additive/1.x, no INDEX_VERSION or tool-count change.

Known limit, disclosed on the tracking issue before anyone builds against it:
phase 1 does not narrow what counts as a match. Attestation still accepts a
broader reference than the claim, so citing a whole dataset attests
even when only one unrelated member of it was served. Narrowing that is phase
2 (evidence receipts), which is deferred.

Tests `tests/test_v1_25_0.py` (18, incl. the byte-identical v1 guard); suite 598.

## [1.24.0] - 2026-07-23 - canonical handoff contract: finalize_handoff + munch://handoff/<id> (suite parity, jcodemunch-mcp #374)

New tool `finalize_handoff` (`jdatamunch.handoff/v1`) + resource
`munch://handoff/<id>` — suite parity with jcodemunch-mcp v1.108.162 and
jdocmunch-mcp v1.114.2. A multi-step data audit ends with one authoritative,
server-owned Markdown handoff: the assistant authors the analysis; the server
deterministically assembles the caller's sections plus optional named
appendices (each exactly once, duplicates rejected), validates every
`evidence_refs` entry against the session's actual retrieval record (column
ids `<dataset>::<column>#column` and dataset names served by `search_data` /
`describe_dataset` / `describe_column`, recorded at the response chokepoint;
unknown refs fail closed with an `unknown_refs` list), persists session-scoped
in memory, and returns a compact receipt `{handoff_id, resource_uri, sha256,
length, canonical: true}`. The resource serves the immutable body with
byte-identical repeated reads; `canonical: true` is advisory metadata only.
No character limit; never writes to your data; standard tier;
`readOnlyHint: false`. Tool count 38 → 39. Additive/1.x, no INDEX_VERSION
bump. Tests `tests/test_v1_24_0.py` (15); full suite 580.

## [1.23.1] - 2026-07-23 - BM25 tokenizer: Unicode word splitting + CJK character bigrams

`bm25.tokenize` used `[A-Za-z0-9_]+`, so every non-ASCII character acted as a
separator: CJK column names, summaries, and sample values produced zero
tokens — `search_data`'s keyword ranking contributed nothing for those
datasets — and accented Latin was mangled (`café` → `caf`). The tokenizer now
splits on Unicode word boundaries (`\w+`, underscore still kept inside tokens
so `user_id` stays whole) and expands CJK runs (Hangul, Hiragana/Katakana,
Han) into overlapping character bigrams, applied identically at index and
query time so bigram overlap is the match signal. Pure-ASCII tokenization is
unchanged. Suite parity with jdocmunch-mcp v1.114.1 (#91 there) and
jcodemunch-mcp v1.108.161. No reindex needed — tokenization happens at
search time.

## [1.23.0] - 2026-07-21 - tool-surface schema receipt in session stats (suite parity, jcodemunch-mcp v1.108.153)

`get_session_stats` now carries an advisory `tool_surface` block inside
`result`: visible vs catalog tool counts (after `JDATAMUNCH_TOOL_PROFILE` +
`JDATAMUNCH_DISABLED_TOOLS` filtering), estimated schema tokens for each,
`schema_tokens_avoided` by the active profile, and the top-15 heaviest tool
schemas. Estimated at the meter's bytes/4 scale over the `{name, description,
inputSchema}` serialization. jData has no Counter surface, so the block
carries `profile` but no `surface` key. Read-only, computed inline on the
stats call only, nothing persisted; a probe failure omits the block rather
than failing the call. Additive/1.x — no new tool, no schema change, no
INDEX_VERSION bump. Tests: `tests/test_v1_23_0.py` (5).

## [1.22.0] - 2026-07-21 - runtime identity resource (suite parity, jcodemunch-mcp#371)

New MCP resource `munch://runtime/identity` — a read-only
`munch.runtime.identity/v1` JSON document giving multi-agent harnesses process
provenance for this server instance: `schema`, `product`, `version`,
`transport`, `pid`, `process_start {value, source}`, `instance_id`, and an
optional `launch_id` echo. `process_start` is OS-derived when obtainable
(Windows `GetProcessTimes`; Linux `/proc/self/stat` starttime + btime) with
`source: "os"`; when the OS probe is unavailable the value is the module's own
first-read clock, disclosed as `source: "self_recorded"` — never presented as
OS evidence. `instance_id` is a uuid4 minted once per process lifetime, so a
restart (even with a reused PID) yields a new identity. `launch_id` echoes
`JDATAMUNCH_LAUNCH_ID` (fallback `MUNCH_LAUNCH_ID`) and is omitted when unset.
Deliberately excluded: command lines, env, cwd, hostnames, dataset paths, task
data. Delivered as a resource, not a tool — no tool-count or schema change and
zero cost when unused; on-demand read only, no background or network behavior.
Additive/1.x. New module `runtime_identity.py`; tests `tests/test_v1_22_0.py`
(11). Same contract ships in jcodemunch-mcp v1.108.152 and jdocmunch-mcp
v1.111.0.

## [1.21.0] - 2026-07-19 - advisory session token budget

Suite parity with jcodemunch-mcp v1.108.146 / jdocmunch-mcp v1.104.0. Set
`JDATAMUNCH_SESSION_TOKEN_BUDGET` to an advisory ceiling over response
tokens served (counted at the response chokepoint, bytes/4 — the savings
meter's scale). Once the session crosses 80% of the limit, every response
carries `_meta.budget = {limit, spent, state}` (`approaching` at >=80%,
`over` at >=100%) — attached AFTER meta_fields filtering so the warning
survives the token-efficient default that strips `_meta`.
`get_session_stats` gains `session_response_tokens` and, when configured,
the `budget` block in all three states. Never blocks, throttles, or
truncates (distinct from the existing per-response `enforce_budget`
truncator, which bounds a single response's size; this tracks cumulative
session spend and only ever warns). Unset/`0` disables; wire is
byte-identical. Additive/1.x; inline compute, no new background or network
behavior, no INDEX_VERSION bump. Tests: `tests/test_v1_21_0.py` (9).

## [1.20.0] - 2026-07-19 - coverage contract on absence claims

Suite parity with the sibling code MCP's coverage contract, prompted by
community feedback on the retrieval-verdict article: an `absent` verdict backed
only by scan counts lies by omission when data was excluded at index time.

### Added

- **Index-time coverage block persisted in `index.json`.** Every `index_local`
  ingest records `coverage`: `walk` (`full` or `truncated`), `rows_indexed`,
  `skip_counts` by reason (nonzero only), and `recorded_at` (UTC). Skip reasons
  currently tallied: `malformed_rows` (JSONL lines that fail to parse or
  aren't objects) and `rows_over_cap` (rows beyond `JDATAMUNCH_MAX_ROWS`,
  drain-counted exactly). In `depth="shallow"` mode the truncation is recorded
  without a count rather than fabricating one, since draining the remainder
  would defeat the shallow speed tradeoff. The incremental fast path leaves the
  block untouched; a full re-ingest overwrites it (self-heals). Additive field
  with a None default, so no `INDEX_VERSION` bump; legacy indexes load fine.
- **`index_repo` discovery skip counts.** Files excluded at repo discovery are
  tallied by reason (`unsupported_extension`, `skipped_path`, `oversize`,
  `over_file_limit`, `download_failed`, `index_error`) and returned in a
  repo-level `coverage` block (`walk`, `datasets_indexed`, `skip_counts`,
  `recorded_at`), persisted as a `.repo-coverage-<owner>--<repo>.json` sidecar
  next to the existing `.repo-sha` marker.
- **Query-time coverage disclosure on non-ok verdicts.** `search_data`'s
  `_meta.verdict` now attaches a `coverage` block to `absent` / `degraded`
  states only: `generation` (`indexed_at`, `index_version`), `rows_indexed`,
  and `excluded` (nonzero skip reasons). `ok` verdicts stay lean. When the
  index predates the contract the block is omitted entirely; empty means
  unknown and is never fabricated. Empty fields are omitted.
- **`scorer` version pin on `_meta.verdict`** (integer, starts at 1). Bumps
  when the score semantics or the verdict state machine change, so an agent
  can tell "the data changed" apart from "the scorer changed".

All additive and 1.x wire-compatible. Tests: `tests/test_v1_20_0.py`.

## [1.19.1] - 2026-07-16 - docs only

Documentation wording only. No code, wire-format, or behavior change from 1.19.0.

## [1.19.0] - 2026-07-16 - update model price constants to current Anthropic pricing

Updates the model input-price constants used by the `cost_avoided` dollar
estimate to Anthropic's current published rates: Opus $5/MTok, Sonnet $3/MTok,
Haiku $1/MTok. Anthropic has reduced input pricing across the Opus line since
these models launched, so the constants now track current pricing.

Token savings are measured in tokens and valued at the applicable model rate,
so the underlying savings are unchanged; only the price constants now reflect
current pricing.

### Changed
- `claude_opus` input rate set to the current $5/MTok (comment cites the dated
  source, anthropic.com/pricing 2026-06-24).

### Added
- `claude_sonnet` ($3/MTok) and `claude_haiku` ($1/MTok) entries, so
  `cost_avoided` / `total_cost_avoided` show the full current model set (parity
  with the sibling code MCP's price table). Additive keys only; the existing
  `claude_opus` and `gpt5_latest` keys are unchanged in name, so the wire shape
  stays 1.x-compatible.

`cost_avoided` does not touch the public token counter (which stores tokens and
values them at display time). No INDEX_VERSION bump, no tool add/rename. Suite
parity: jcm v1.108.130 (receipt table) + jdoc v1.97.0 (same constants).

## [1.18.0] - 2026-07-10 - suite-parity retrieval verdict (`_meta.verdict` on search_data)

### Added

- **`search_data` now emits `_meta.verdict`** — the same agent-facing honesty
  contract the sibling code and doc MCPs ship on their search tools. An empty
  column search is positive, token-saving evidence: the index can attest "no
  column matches this" instead of leaving the agent to reformulate. Taxonomy:
  `ok` / `absent` / `degraded`.
- **`degraded`** fires when semantic search is requested but the embedding
  channel falls back to keyword-only, so absence is not proven. It takes
  precedence over `absent`.
- **`absent`** carries a `did_you_mean` list of column names containing a query
  term, so a miss redirects the agent instead of repeating the same empty query.

Honest divergence from the sibling search tools: jData scores are rank-normalized
(top hit always 1.0), so there is no calibrated confidence signal — `search_data`
emits no `low_confidence` state (it would be fabricated). Clean-room jData
implementation (new top-level `verdict.py`); only the wire shape is shared — no
cross-suite import. Additive and 1.x-compatible: `_meta.verdict` is a new key,
every existing response field is unchanged, no `INDEX_VERSION` bump, inline
compute. Tests: `tests/test_v1_18_0.py` (9).

## [1.17.0] - 2026-07-07 - MCP readOnlyHint annotations (suite parity with jcodemunch PR #361)

### Added

- **Every tool advertises `ToolAnnotations(readOnlyHint=...)`.** MCP clients that
  gate execution (Claude Code plan mode) prompted for approval on every jData
  call because tools carried no annotations. Read tools are now
  `readOnlyHint=True` (plan mode runs them silently) and the write-set is
  `False`. Applied at the `list_tools` chokepoint via a non-mutating
  `model_copy`. The write-set (`index_local`, `index_repo`, `summarize_dataset`,
  `delete_dataset`, `embed_dataset`, `ingest_sql_log`, `tune_weights`,
  `check_embedding_drift`) is any tool that can mutate persistent state under any
  argument — biased conservative, since mislabeling a writer as read-only is the
  harmful direction. Suite parity with jcodemunch-mcp (PR #361) and
  jdocmunch-mcp. Additive, 1.x-compatible (new `tools/list` field only). Tests:
  `tests/test_v1_17_0.py` (4).

## [1.16.0] - 2026-06-16 - `analyze_perf`: per-tool latency + cache-hit telemetry

Completes the sibling-parity trio (jcodemunch-mcp and jdocmunch-mcp both ship
`analyze_perf`). jData previously had no latency telemetry and an uninstrumented
result cache; this adds both, then surfaces them.

- New `perf.py`: an in-memory per-tool latency ring (always populated when
  `call_tool` fires; 500 samples/tool) plus an optional persistent SQLite sink
  at `<index_path>/perf_telemetry.db`, gated by `JDATAMUNCH_PERF_TELEMETRY=1`
  (FIFO-capped by `JDATAMUNCH_PERF_TELEMETRY_MAX_ROWS`, default 100000).
  Recording is best-effort and never breaks a tool call.
- `server.py` records each dispatch's wall-clock latency and ok/error flag.
- `storage/result_cache.py` gained per-tool hit/miss counters (`cache_stats()`);
  `get()` takes an optional `tool` so `aggregate` / `get_correlations` /
  `get_data_hotspots` attribute their cache hits.
- New `analyze_perf` tool: `window=session` reads the in-memory ring;
  `window=1h|24h|7d|all` reads the persistent sink. Returns per-tool
  p50/p95/max/error_rate, the slowest tools by p95, and result-cache hit rates
  (totals + coldest-by-tool). `tool=` narrows to one tool; `top=` caps the
  rankings.

Tool count 37 -> 38. **jData now has full agent-facing tool parity with its
siblings.** 12 new tests (`tests/test_v1_16_0.py`).

## [1.15.0] - 2026-06-16 - `check_embedding_drift`: detect silent embedding-provider drift

Column embeddings power semantic `search_data` and `find_similar_columns`. If
the embedding provider's model changes underneath a stored index (a model
revision bump, a reweight under the same name, a swapped local
sentence-transformers model), the vectors saved at index time stop matching what
the live query encoder produces and semantic ranking quietly degrades. The new
`check_embedding_drift` tool catches that, closing a sibling-parity gap
(jcodemunch-mcp and jdocmunch-mcp both ship one).

- New `embed_drift.py` pins a 16-string **canary** — deterministic strings
  spanning tabular / column semantics (identifiers, money, dates, geo,
  categories, free text), tailored to the domain jData embeds rather than code
  tokens — embedded with the active provider and stored in
  `<index_path>/embed_canary.json` (`{provider, model, dim, captured_at,
  strings, vectors}`).
- New `check_embedding_drift` tool: `force=true` re-embeds and re-pins the
  baseline; otherwise it recomputes the canary and reports `max_drift` /
  `mean_drift` / per-canary cosine, raising `alarm` when the worst canary drifts
  past `threshold` (cosine distance, default 0.05). A provider swap is reported
  even when the cosine comparison still runs.
- Reuses jData's own `embeddings.detect_provider` / `embed_texts` /
  `cosine_similarity` so the canary never drifts from the live encoder.

Tool count 36 -> 37. 9 new tests (`tests/test_v1_15_0.py`).

## [1.14.0] - 2026-06-16 - `tune_weights`: tunable search_data ranking weights

`search_data` ranks columns with a small weight vector (name / value / type
match weights plus the BM25 and semantic blend scales). Until now those weights
were hardcoded module constants and there was no way to adjust them. The new
`tune_weights` tool makes the vector tunable and persistable, closing a
sibling-parity gap (jcodemunch-mcp and jdocmunch-mcp both ship a `tune_weights`
tool over their ranker).

- New `tuning.py` holds `DEFAULT_WEIGHTS` (single source of truth for the
  vector) and `load_effective_weights()`, which resolves defaults < global
  overrides < per-dataset overrides. Overrides persist in
  `<index_path>/ranking_tuning.json` (atomic write; a corrupt file degrades to
  defaults).
- New `tune_weights` tool: omit all args to inspect the effective weights and
  their source; pass `set_weights` (a `{weight: number}` object) to override;
  pass `reset=true` to clear. Scope with `dataset`. Overrides are validated
  (unknown names / non-numeric values rejected) and clamped to each weight's
  bounds.
- `search_data` resolves the effective weights once per query and now honors a
  tuned `default_semantic_weight` when the caller omits `semantic_weight`.
  Default behavior is unchanged when no overrides exist.
- Honest divergence from the siblings: jdatamunch-mcp keeps no ranking-events
  ledger (`call_tracker` is ephemeral loop-detection), so weights are tuned
  explicitly here rather than learned from usage.

Tunable weights: `name_exact`, `name_substr`, `name_word`, `ai_summary_word`,
`value_exact`, `value_substr`, `type_boost`, `bm25_scale`, `semantic_scale`,
`default_semantic_weight`. Tool count 35 -> 36. 14 new tests
(`tests/test_v1_14_0.py`); full suite 498 passed / 10 skipped.

## [1.13.1] - 2026-06-10 - disclose the community savings meter in README

Docs-only patch. The anonymous community savings meter (random install ID +
tokens-saved counter POSTed to j.gravelle.us, default on, opt out with
`JDATAMUNCH_SHARE_SAVINGS=0`) was implemented and opt-out-able but never
described in the README. Added a "Community savings meter" disclosure to the
Token savings telemetry section, mirroring jdocmunch-mcp's README. Prompted by
PyPI's quarantine-exit guidance on the sibling package: long-term or
out-of-band operations must be disclosed in the README. No code change.

## [1.13.0] - 2026-05-14 - `tool_profile` + `disabled_tools` config (#297)

Reported by @AlexJ-StL in jcm#297: Google Antigravity caps MCP-server
tool counts at 50, and the full munch suite ships 81 + 60 + 35 = 176
tools. Sibling-parity gap with jcm. jdata now ships the same knobs
that jdoc gained in v1.64.0:

- `JDATAMUNCH_TOOL_PROFILE=core|standard|full` (default `full`).
  - `core` (10 tools): index + describe + the row-retrieval essentials.
  - `standard` (~30 tools): core + analysis tools.
  - `full` (35 tools): everything, current behavior.
- `JDATAMUNCH_DISABLED_TOOLS=tool1,tool2,...` removes named tools from
  both the listed schema and the call dispatcher.

Filtering enforced in `list_tools()` AND `call_tool()` so cached
schemas get a clear error. `jdatamunch_guide` survives tier filtering
but honors `disabled_tools` (documentation, not a control surface).

Antigravity users running all three munches can now do:

```jsonc
"jdatamunch": { "env": { "JDATAMUNCH_TOOL_PROFILE": "core" } }
"jdocmunch":  { "env": { "JDOCMUNCH_TOOL_PROFILE":  "core" } }
"jcodemunch": { "env": { "JCM_TOOL_PROFILE":        "core" } }  // or tool_profile in .jcodemunch.jsonc
```

Suite total drops to 10 + 13 + 17 = 40 tools, comfortably under 50.

## [1.12.2] - 2026-05-13 - `jdatamunch_guide` sibling-parity tool

Adds `jdatamunch_guide`, the data-MCP sibling of `jcodemunch_guide` (in
jcm since v1.84.0) and `jdocmunch_guide` (in jdoc v1.63.3). Returns the
version-current CLAUDE.md / AGENT.md policy snippet for jdatamunch-mcp
so an agent can keep a one-line CLAUDE.md (`"Call jdatamunch_guide and
strictly follow its instructions."`) instead of pasting a static block
that drifts from the installed version.

Backstory: GitHub issue #296 (Codex Desktop compatibility report on
jcodemunch-mcp) flagged the parity gap in the doc-MCP. Once jdoc shipped
its guide, jdata was the only suite member still missing one. Tool surface
is grouped into 11 categories with a quick-start path (list_datasets ->
index_local -> describe_dataset -> describe_column -> run_sql).

Tool count 35 -> 36. No tool, schema, or wire-format change for existing
tools. 465 tests pass, 1 skipped (459 baseline + 6 new in `test_v1_12_2.py`).

## [1.12.1] - 2026-05-12 - drift-proof __version__ via importlib.metadata

`src/jdatamunch_mcp/__init__.py` now derives `__version__` from
`importlib.metadata.version("jdatamunch-mcp")` instead of a hardcoded
literal. pyproject.toml is the single source of truth; the wheel's
metadata is read at import time, so the runtime version string and
the packaging version string cannot disagree by construction.

Mirrors the jcodemunch-mcp pattern (in place since v1.84.0) and
jdocmunch-mcp v1.63.2.

Backstory: v1.12.0 shipped with `__version__` hardcoded at 1.9.0,
three minors stale. Nothing failed because the runtime version string
is rarely consulted; the bug would have surfaced as wrong telemetry
labels or wrong baseline filenames in future work that branched on it.

Source-checkout callers without `pip install` see
`__version__ = "unknown"`.

No tool, schema, or wire-format changes.

## [1.12.0] — 2026-05-12 — `find_similar_columns` (Phase-2 jData COMPLETE)

Multi-signal cross-dataset column consolidation tool. Mirrors jcm's
`find_similar_symbols` and jdoc's `find_similar_sections` — fuses
several similarity signals into a composite score, clusters via
union-find, classifies each cluster into a verdict tier.

### Signal fusion

| Signal      | Source                                                    |
|-------------|-----------------------------------------------------------|
| name        | Token-overlap Jaccard (snake + camel split + lowercase)   |
| type        | 1.0 same type, 0.5 same numeric family, 0.0 otherwise     |
| value       | Jaccard on top_values when both columns are low-cardinality |
| cardinality | 1 - abs(ratio_a - ratio_b) where ratio = card/row_count   |
| embedding   | Cosine on column embeddings (when present on both sides)  |

Weighting:

- with embeddings:    `emb 0.50 + name 0.20 + value 0.15 + type 0.10 + card 0.05`
- without embeddings: `name 0.45 + value 0.30 + type 0.15 + card 0.10`

### Verdict tiers

- `near_duplicate`      — composite ≥ 0.85 and types match
- `naming_drift`        — composite ≥ 0.70 and name_sim < 0.5
- `parallel_definition` — composite ≥ 0.70 and name_sim ≥ 0.7
- `overlapping_topic`   — composite ≥ 0.50

### Use cases

- Find duplicate columns to consolidate before a migration.
- Surface naming drift across teams (`email` vs `email_address`).
- Detect the same conceptual column spread across multiple datasets
  (`users.email` and `customers.email`) that probably wants one source
  of truth.

`differs_by` breakdown per pair calls out which signals fired weakly so
the verdict is auditable. Returns full clusters with members + pairs +
per-cluster strongest verdict.

### Stats

- Tool count: 35 (`find_similar_columns` new)
- Tests: 470 passed, 10 skipped (+15 new — 7 pure-function + 8 integration)

This completes Phase 2 for jData. Remaining Phase-2 work: jDoc's
`doc_health_radar` + `diff_doc_health_radar` and `get_doc_pr_risk_profile`.

---

## [1.11.0] — 2026-05-12 — `data_health_radar` + `diff_data_health_radar`

Six-axis health radar for tabular datasets, plus a pure-function diff
helper for snapshot-to-snapshot comparisons. Mirrors jcm's
`health_radar.py` shape (six-axis + optional seventh runtime axis +
A-F grade + axis-by-axis diff).

### New: `data_health_radar` MCP tool

Composes per-column signals from index.json + history snapshots into a
0-100 score across six axes plus a composite + letter grade:

| Axis              | Source                                          |
|-------------------|-------------------------------------------------|
| null_health       | 100 − mean(null_pct) across columns             |
| type_confidence   | mean(type_confidence) × 100                     |
| cardinality_health| linear penalty per constant column              |
| pk_presence       | has PK candidate → 100, else 50                 |
| semantic_coverage | semantic_type detected / typeable candidates    |
| schema_stability  | drift-free between first/last history snapshot  |
| runtime_coverage  | (optional) % of columns with traffic in window  |

`schema_stability` is omitted when fewer than two history snapshots
exist. `runtime_coverage` is omitted when no runtime traces are
ingested or `include_runtime=False`. Omitted axes appear in the
`omitted_axes` list, never silently — they don't count toward the
composite so radars stay comparable across datasets with different
ingest states.

### New: `diff_data_health_radar` MCP tool

Pure function: takes two radar payloads and returns per-axis deltas,
composite delta, grade change, lists of regressions and improvements
(threshold: 3 points), and a one-line verdict. No I/O — pass radar
payloads from disk, CI artifacts, or two consecutive
`data_health_radar` calls.

### Stats

- Tool count: 34 (+ `data_health_radar`, `diff_data_health_radar`)
- Tests: 455 passed, 10 skipped (+13 new across the two tools)

---

## [1.10.0] — 2026-05-12 — `get_redaction_log` + `get_data_hotspots` v2 (Phase-2 opener)

First Phase-2 release. Two thin tools bundled because both are reads off
already-populated tables with no behavior to bake individually.

### New: `get_redaction_log` MCP tool

Forensic accounting of PII redactions per dataset. Reads
`runtime_redaction_log` (populated by `ingest_sql_log` with
`redact=True`, the default) and surfaces per-pattern counts so operators
can verify the redaction chokepoint is actually firing on production
traffic.

- Filters by `source` (today: `sql_log`) and `since_days` window.
- Returns `{dataset, sources, since_iso, patterns[], total_redactions}`.
- Empty patterns list is **not** an error — it's a valid "nothing
  scrubbed yet" state, distinguished from invalid-source / unknown-
  dataset refusals which return structured `reason` codes.
- Mirrors jcodemunch-mcp's `get_redaction_log` (Phase 6) but keyed on
  `dataset_id` and reads jData's `(pattern, count, source, last_seen)`
  table shape.

### Enhanced: `get_data_hotspots` v2 (runtime traffic fusion)

Adds a 4th signal — **runtime traffic** — when traces have been
ingested. Score becomes
`null(0.30) + cardinality(0.20) + outlier(0.20) + traffic(0.30)`. The
traffic axis is normalised by the most-called column in the dataset,
amplifying risk on heavily-queried problematic columns. A 100%-null
column nobody queries is now correctly less urgent than a 30%-null
column queried 10k times a day.

When `include_runtime=True` (default) but no traces are ingested, the
response carries an **honest-hint caveat** in `_meta.runtime_caveat`
rather than silently falling back to v1 scoring without disclosure.
`runtime_data_present` is surfaced on every response. v1 scoring is
preserved bit-for-bit when traces are absent or `include_runtime=False`.
Honest-hint pattern lifted from `check_column_drop_safe` v1.8.0 and
jcm's `check_delete_safe` v1.108.6.

### Stats

- Tool count: 32 (1.10.0 adds `get_redaction_log`)
- Tests: 442 passed, 10 skipped (+ 8 new across the two tools)

---

## [1.9.0] — 2026-05-12 — `get_schema_impact` (Phase-1 COMPLETE)

Fourth and final Phase-1 sibling-parity tool. Walks the inferred FK
graph to surface transitive impact of a column-level schema change.
Inspired by jcodemunch-mcp's `get_blast_radius`, ported to jData's
FK-graph + runtime-traffic shape.

### New: `get_schema_impact` MCP tool

Three change kinds:

- **`drop_column`** (default) — surface every dataset / runtime query
  that *might* reference this column.
- **`rename_column`** — same surfaces; `recommended_action` references
  `new_name` for cascade planning.
- **`retype_column`** — additionally checks `new_type` compatibility
  against each FK-related column's type. Cross-family changes (e.g.
  `integer` → `string`) surface in `summary.type_mismatches`.

### Output

- `direct_impact` (depth 1) — fk_source, fk_target,
  cross_dataset_name_match, runtime_traffic entries.
- `transitive_impact` (depth ≥ 2) — BFS through the FK graph,
  capped at `_MAX_IMPACT_ITEMS = 50`.
- `summary` — `datasets_affected`, `fk_edges_broken`,
  `runtime_calls_in_window`, `type_mismatches`,
  `cross_dataset_name_matches`.
- `blast_score` ∈ [0, 1] — soft-normalised against index size so a
  5-edge impact in a 50-dataset warehouse scores higher than the same
  5 in a 500-dataset one.
- `recommended_action` — verb tracks the change kind ("drop" / "rename
  to X" / "retype to Y").

### Stats

- Tool count: 30 → 31
- Tests: 418 → 434 (+16 new)

### Phase-1 sibling-parity batch complete

| Tool | Version |
|---|---|
| `ingest_sql_log` (foundational runtime primitive) | v1.6.0 |
| `find_unused_columns` | v1.7.0 |
| `check_column_drop_safe` (killer feature) | v1.8.0 |
| `get_schema_impact` | v1.9.0 |

Phase 2 (deferred until user signal): `data_health_radar`,
`find_similar_columns`, `data_pr_risk_profile`, `get_redaction_log`.

Inspired by `get_blast_radius` in jcodemunch-mcp (see
`C:/MCPs/PRD_sibling_parity_v1.md` §5.3).

## [1.8.0] — 2026-05-12 — `check_column_drop_safe` (Phase-1 #3 — killer feature)

The killer feature of the Phase-1 sibling-parity batch. Composite
preflight that fuses four channels — PK status, FK heuristics, cross-
dataset name match, and runtime traffic — into a single verdict plus
ranked blockers and a one-line `recommended_action`.

### New: `check_column_drop_safe` MCP tool

Verdict tiers (highest-severity-first):

- **`pk_blocking`** — column is a primary-key candidate
- **`fk_blocking`** — likely foreign-key participation (source or target)
- **`runtime_observed`** — `runtime_query_calls` in last 30 days (window configurable)
- **`cross_dataset_blocking`** — another indexed dataset has a same-named column
- **`safe_to_drop`** — none of the above

### Channels

1. **PK status** — `is_primary_key_candidate` from the static profile.
2. **FK source** — heuristic name-match (`user_id` → dataset `users` with PK `id`) plus direct PK name-match across other indexed datasets. Cheap structural check; no value-containment scan.
3. **FK target** — mirror of #2: this column is a PK and other datasets carry plausible FK-shaped columns (`<self>_id` / `<singular>_id`).
4. **Runtime traffic** — sum of `calls` in `runtime_query_calls` over `window_days` (default 30).
5. **Cross-dataset name match** — case-insensitive same-name lookup across `list_datasets()`. Capped at 10 hits.

### Honest hint when runtime data is absent

When no `ingest_sql_log` has run against the dataset, `safe_to_drop`
verdicts carry an explicit caveat in `recommended_action` pointing the
operator at `ingest_sql_log`. The static channels alone can prove
*risk*, but not *safety*.

### Stats

- Tool count: 29 → 30
- Tests: 406 → 418 (+12 new)

Inspired by `check_delete_safe` in jcodemunch-mcp (see
`C:/MCPs/PRD_sibling_parity_v1.md` §5.2).

## [1.7.0] — 2026-05-12 — `find_unused_columns` (Phase-1 #2)

Second Phase-1 tool from the sibling-parity PRD. The first consumer of
the `runtime_query_calls` table populated by `ingest_sql_log` (v1.6.0).
Answers: *which columns in this dataset have no recent query traffic?*

### New: `find_unused_columns` MCP tool

Surfaces columns with zero or stale runtime reads over a configurable
window. Three reason classifications:

- **`zero_hits`** — column never appeared in any query, in or out of window
- **`stale`** — column has appeared at some point, but never within the requested window
- **`below_min_calls`** — column has hits in window but fewer than `min_calls`

### Refusal-by-design

When the dataset has zero rows in `runtime_query_calls`, the tool
**refuses** with an explicit `refused_no_runtime_data` error rather
than silently flagging every column. The hint directs the operator at
`ingest_sql_log`. Mirrors the same guard in jcodemunch-mcp's
`find_unused_paths`.

### Defaults

- **`exclude_pk`** (default true) — skips columns flagged as
  `is_primary_key_candidate` by the static profiler. PKs are almost
  always read by JOINs but may not always surface in extracted column
  tokens.
- **`exclude_audit`** (default true) — skips `created_at`,
  `updated_at`, `_dbt_*`, `etl_*`, and other scaffolding patterns.
- **`window_days=30`**, **`min_calls=0`** — single observed call counts
  as used.

### Stats

- Tool count: 28 → 29
- Tests: 392 → 406 (+14 new)

Inspired by `find_unused_paths` in jcodemunch-mcp (see
`C:/MCPs/PRD_sibling_parity_v1.md` §5.4).

## [1.6.0] — 2026-05-12 — Runtime SQL-log ingest (Phase-1 sibling-parity foundation)

First Phase-1 deliverable from the sibling-parity PRD. Adds the
foundational runtime-traffic primitive that downstream tools
(`find_unused_columns`, `check_column_drop_safe`, `data_health_radar`)
will read from. Inspired by jcodemunch-mcp's `runtime/` pipeline but
written fresh against jData's per-dataset SQLite shape.

### New: `ingest_sql_log` MCP tool

Ingests a SQL log file (pg_stat_statements CSV or generic JSON-Lines,
`.gz` transparent) into the per-dataset runtime tables. Each query is:

1. **Parsed** — table + column refs extracted via regex over SELECT /
   WHERE / ON / GROUP BY / ORDER BY / HAVING clauses. Schema-qualified
   names and quoted identifiers (double-quote, backtick, bracket) all
   normalise to the trailing identifier.
2. **Redacted** at the chokepoint — string literals → `'?'`, numeric
   literals → `?`, plus the cell-PII registry on any residual text.
   `redact=False` opt-out for synthetic data only.
3. **Resolved** — for each (table, column) tuple, find the indexed
   dataset whose name matches the table (case-insensitive, exact). Over-
   emitted column tokens that aren't in the dataset's schema drop out.
4. **Upserted** — `ON CONFLICT(query_fingerprint, table_ref,
   column_ref, source)` accumulates `calls` and `total_time_ms` and
   refreshes `last_seen`. Per-pattern redaction counts persist to
   `runtime_redaction_log` so operators can verify the chokepoint
   actually fires on production traffic.

Unmapped queries (tables that don't match any indexed dataset) count
toward the response's `unmapped_queries` but aren't persisted.

### New: `redact_sql_query_text` and `redact_trace_message` public helpers

Trace-level extensions of the cell-PII redaction module shipped in
v1.5.0:

- `redact_sql_query_text(query, ...)` — strips string + numeric literals
  (so query fingerprints survive but values don't), then applies the
  cell registry. `credit_card` is off by default for SQL text — Luhn-
  valid 13–19 digit sequences inside arbitrary tokens are nearly always
  false positives once literals are scrubbed.
- `redact_trace_message(text, ...)` — IPv4 sweep plus the cell registry,
  for free-form trace / log message bodies.

### Schema migration

`INDEX_VERSION` bumped 2 → 3. The migration is **additive only** — no
profile recompute, no forced reindex. Legacy v2 indexes gain empty
runtime tables on first `ingest_sql_log` call.

### What's NOT in this release

The dependent tools (`find_unused_columns`, `check_column_drop_safe`,
`get_schema_impact`) ship in the **next** Phase-1 batch — they need
`ingest_sql_log` to bake first.

### Stats

- Tool count: 27 → 28
- Tests: 351 → 392 (+41 new across redact + parser + ingest)
- New module: `jdatamunch_mcp/runtime/` (sql_log, ingest, tables)

Inspired by `import_runtime_signal` in jcodemunch-mcp (see
`C:/MCPs/PRD_sibling_parity_v1.md` §5.1).

## [1.5.0] — Cell-level redaction on the output side

Tabular tools now scrub PII and credentials from cells before returning
them to MCP clients. CSV / Excel / Parquet / JSONL data routinely carry
emails, SSNs, credit-card numbers, API keys, and PEM bodies in raw
columns — those cells would otherwise flow straight into LLM context
where they may be cached, logged, or reflected to a tool downstream.
The default policy is ON; callers opt out per call.

### New
- **`src/jdatamunch_mcp/redact.py`** — single-chokepoint redaction module.
  Built-in patterns: `email`, `ssn` (SSA-rule validated), `credit_card`
  (Luhn-checked post-match), `jwt`, `private_key` (full PEM blocks),
  `aws_access_key`, `github_pat`, `slack_token`, `api_key_prefixed`
  (Stripe `sk_live_…` / `sk_test_…` / `rk_…`), `api_key_openai` (`sk-…`).
  Numeric cells are never scrubbed — agents rarely treat numbers as PII.
- **`redact`, `redact_patterns`, `redact_skip_columns`** params on
  `get_rows`, `sample_rows`, `run_sql`, `aggregate`, and `describe_column`.
  `redact=True` by default. `redact_patterns` layers additional Python
  regex onto the built-in set; invalid patterns are silently skipped and
  surfaced via `_meta.redaction.invalid_custom_patterns`.
  `redact_skip_columns` exempts named columns (e.g. an `email_hashed`
  column where the email pattern would false-positive).
- **`_meta.redaction`** block on every wired tool response —
  `{"applied": bool, "cells_redacted": int, "patterns_matched": {kind: count}}`.
  Surfaced even when `applied=False` so the absence of redaction is
  auditable from the wire.
- **34 new tests** (`test_redact.py` + `test_redaction_e2e.py`).
  351 passed, 1 skipped — fully backward-compatible.

### Notes
- `aggregate` caches the raw, un-redacted result; the redaction policy
  is enforced at read time so flipping `redact=False` on a cache hit
  still returns raw cells.
- `describe_column` redacts `value_distribution`, `top_values`, and
  `sample_values`. Numeric stats (min / max / mean / median / histogram)
  are never altered.
- `search_data` is deliberately not wired — the user is explicitly
  searching, so redacting matches would defeat the search.

---

## [1.4.0] — Phase C (optional post-V1 polish)

Closes the Phase C list in `todo.md`. 317 tests passing. Fully backward-compatible.

### Aggregation
- **`aggregate(approximate=True)`** (C1) — new approximate-mode path. Routes
  `count_distinct` → HyperLogLog (~2% standard error), `median` → t-digest
  (~1% accuracy at extreme quantiles), `sum`/`avg` → sampled estimator with
  95% confidence-interval half-width reported in `result.confidence`.
  Whole-dataset only (no group_by/having/order_by). Useful for very large
  joined datasets where exact aggregations are expensive.

### Index metadata
- **Dataset content fingerprint** (C2) — `index.json` now carries
  `fingerprint = sha256(sorted(column_names) + first_1000_row_hash)`.
  Independent of filename / path: two physically distinct files with
  identical logical content share the same fingerprint. Surfaced in
  `list_datasets`.
- **Per-dataset learned null tokens** (C3) — new `profiler/null_learner.py`
  scans completed profiles for sentinel-looking tokens that recur across
  multiple columns at non-trivial frequency (e.g. `TBD`, `999`, `----`,
  `UNKNOWN`). Surfaced as `index.learned_null_tokens` so agents can decide
  whether to treat them as nulls in downstream filters. Informational only —
  profiling behavior is unchanged.

### Summarization
- **Coarse domain classification** (C4) — `summarize_dataset` now appends a
  `Likely domain: …` line when evidence supports it: `geo`, `financial`,
  `log`, `event`, or `temporal`. Driven by column-name tokens + semantic
  types. Conservative — emits nothing when evidence is weak.

### Telemetry
- **Per-tool token-savings attribution** (C5) — `_savings.json` now records
  `per_tool[<tool>] = {tokens_saved, calls}`. Surfaced via
  `get_session_stats.result.per_tool` sorted by tokens saved descending.
  Lets you see which tools contribute most to the savings number.

### Cache
- **Cross-session aggregate cache** (C6) — formalized: the result cache
  shipped in 1.1.0 (`storage/result_cache.py`) already persists across
  sessions as JSON files under `~/.data-index/{dataset}/_cache/`, keyed on
  `(tool, source_hash, normalized_args)`. Re-indexing invalidates.

### Migrations
- **v1 → v2 migration extended** to populate `fingerprint` (None) and
  `learned_null_tokens` ([]) on legacy indexes. Idempotent. No behavior
  change for indexes already at v2.

### Tests
- 16 new tests across `test_fingerprint`, `test_per_tool_savings`,
  `test_domain_classification`, `test_null_learner`,
  `test_approximate_aggregate`. Total: **317 passing**.

## [1.1.0] — Phase B (recommended polish)

Adds the eight Phase-B items from `todo.md`. 301 tests passing. Fully
backward-compatible — every new capability is additive.

### New tools (B1, B3, B4, B5, B8)
- **`run_sql`** — read-only sandboxed SQL escape hatch. Accepts a single
  `SELECT` (or `WITH … SELECT`) over one or more datasets, ATTACHed under
  schema names. `PRAGMA query_only=1`, 10 s budget, 500-row cap, forbidden-
  keyword guard. The supported way to express HAVING / window functions /
  CTEs / multi-way joins that the structured tools don't cover.
- **`plan_query`** — natural-language intent → ranked tool-call sequence.
  Pure routing; no LLM call. Built-in intents: summarize, anomalies,
  compare, join, filter, trend, correlate.
- **`get_dataset_health`** — composite quality grade (A–F) combining null
  severity, type-confidence, constant-column count, primary-key presence,
  semantic-typing coverage, and drift history.
- **`suggest_keys`** — ranks primary-key candidates with confidence scores
  and reasons (integer column, UUID format, no nulls, exact-count unique).
- **`suggest_joins`** — discovers FK candidates by sampling 500 distinct
  values from each non-PK column and scanning up to 20 other indexed
  datasets' PK candidates for ≥ 95% containment.
- **`get_distribution`** — unified bin-counts: numeric → equal-width bins,
  datetime → time-bucket bins, categorical → top-n + 'other'.

### Existing-tool extensions
- **`aggregate(having=[…])`** (B11) — post-aggregation filters on aggregation
  aliases. Supports eq/neq/gt/gte/lt/lte/in/between/is_null. Substitutes
  the aggregate expression into HAVING so it works even when an alias
  collides with a source column name.
- **`get_correlations(method='pearson'|'spearman')`** (B10) — Spearman
  uses rank-transformed values via SQL window functions, robust to
  outliers and monotonic non-linear relationships.
- **`search_data`** (B9) — keyword scoring upgraded to BM25 in the default
  `all` scope. Documents include column name + ai_summary + value index +
  semantic_type. Existing schema-only and values-only paths preserved.
- **`index_local(depth='shallow'|'standard'|'deep')`** (B7) — shallow caps
  profiling at 100k rows for fast first-look; deep additionally pre-warms
  the correlation cache.

### Performance / infrastructure
- **Aggregate result cache** (B2) — `aggregate`, `get_correlations`, and
  `get_data_hotspots` cache results under `~/.data-index/{dataset}/_cache/`
  keyed on `(tool, source_hash, normalized_args)`. Invalidated on every
  re-index. `_meta.cache_hit` reports hit/miss.
- **Parquet schema pushdown** (B6) — Parquet parser now exposes per-column
  logical types via `metadata['column_types']`. `index_local` skips the
  10k-row sample-based type inference when the source already carries
  authoritative type metadata.
- **MEMORY journal during ingest** — bulk-load uses `PRAGMA
  journal_mode=MEMORY` instead of WAL. The tmp file is disposable on crash
  (A4 invariant), so no on-disk journal is needed; this also clears the
  Windows rename race that prior WAL sidecars caused.

### Tests
- 35 new tests across `test_having`, `test_spearman`, `test_bm25`,
  `test_health_keys_joins`, `test_distribution`, `test_plan_query`,
  `test_aggregate_cache`, `test_run_sql`, `test_depth`. Total: **301 passing**.

## [1.0.0] — Phase A complete (V1 closure)

This release completes the Phase A roadmap that earns a stable 1.x.x. The full
plan and rationale lives in `todo.md`. Headline guarantees added in this release:

### Statistical correctness
- **Welford online mean + Neumaier-compensated sum** (A1) — replaces the naive
  `num_sum += num` accumulator. Mean stays accurate at 1e-9 relative error
  across 1e-6..1e6 mixed magnitudes.
- **t-digest streaming quantiles** (A2) — every numeric column now exposes
  `p01 / p25 / p50 / p75 / p95 / p99` in addition to min/max/mean/median, plus
  `std_dev` and `variance` from Welford. Bounded ~3 KB/column regardless of
  row count. Replaces the order-biased 10k reservoir.
- **HyperLogLog approximate cardinality** (A3) — once the 5,000-distinct
  exact-count cap is hit, columns now report `cardinality_approx` from a
  2,048-register HLL (~2% standard error). `cardinality_estimated: true` flags
  the difference.

### Schema intelligence
- **Semantic column types** (A6) — 13 detectors (`email`, `url`, `uuid`,
  `iso_currency`, `phone_e164`, `ipv4`, `ipv6`, `iso_country`, `lat`, `lon`,
  `zip_us`, `boolean_text`, `percentage`) populate `semantic_type` +
  `semantic_confidence` on each column profile.
- **Type-inference confidence + violation samples** (A7) — every column carries
  `type_confidence` (fraction of values matching the dominant type) and up to
  five `type_violation_samples` so agents can spot mixed-type columns.

### Crash safety
- **Atomic ingest** (A4) — `data.sqlite` is written to `data.sqlite.tmp` first
  and renamed only after profiles compute successfully. `index.json` gets a
  sidecar `index.json.sha256`. A `_lock` file marks in-progress runs;
  `index_local` auto-recovers from prior crashes by cleaning stale tmp files.
  WAL + `synchronous=NORMAL` replace the previous `synchronous=OFF`.
- **`validate_index` tool** (A5) — runs `PRAGMA integrity_check`, cross-checks
  row count and schema against `index.json`, verifies the checksum sidecar,
  and reports stale-lock state. Returns `overall_status: ok | warning | error`.

### Reproducibility & freshness
- **`get_dataset_history` tool + profile snapshots** (A8) — every successful
  `index_local` appends a compact snapshot (timestamp, source hash, schema
  digest) to `_history.jsonl`. Bounded to the last 50 snapshots. Use this to
  observe drift across re-ingests of the same dataset.
- **Deterministic random sampling** (A9) — `sample_rows` accepts a `seed`
  parameter (when `method='random'`) for reproducible selection.
- **Cross-parser normalization contract** (A10) — `parser/normalize.py`
  funnels all native-typed cells (JSONL / Parquet / Excel) through one path,
  guaranteeing CSV / JSONL / Parquet produce identical column profiles for
  the same logical data.

### Schema versioning
- **Index migration framework** (A11) — `INDEX_VERSION` bumped to 2. Indexes
  written under v1 are now upgraded in place via a registered migration
  rather than silently triggering a full re-index. Future bumps register a
  new migration in `storage/migrations.py`.

### Test infrastructure (A12)
- New test modules: `test_welford`, `test_tdigest`, `test_hll`,
  `test_semantic_types`, `test_crash_safety`, `test_validate_index`,
  `test_dataset_history`, `test_migrations`, `test_determinism`,
  `test_normalize`, `test_aggregate_correctness`. Test count: **266 passing**.

### Stability guarantees declared as of 1.0.0
- Profile fields documented above are part of the public on-disk schema.
- New fields will be added under additive migrations only.
- Crash semantics: a kill at any point during `index_local` leaves the
  dataset in one of two states — fully indexed or absent. Never partial.
- `validate_index` is the canonical recovery flow; if it returns `ok`, the
  dataset is consistent.

## [0.8.4] — 2026-04-15

### Documentation
- **Hermes Agent integration** — added "Works with" section to README with Hermes Agent config example; submitted optional skill PR to [NousResearch/hermes-agent#10413](https://github.com/NousResearch/hermes-agent/pull/10413)

## [0.8.3] — 2026-04-09

### New features

- **`meta_fields` support** — control which `_meta` fields appear in tool responses via `JDATAMUNCH_META_FIELDS` env var. Matches jcodemunch-mcp's `meta_fields` affordance. Values: unset/`[]` = strip `_meta` entirely (default, maximum token savings), `null`/`all`/`*` = include all fields, comma-separated list = include only those fields (e.g. `timing_ms,powered_by`).

### Tests

- 11 new tests for meta_fields config parsing and filtering (228 total, 10 skipped for optional deps)

## [0.8.2] — 2026-04-08

### Documentation

- **README.md rewrite** — added documentation index, file format table, all 18 tools organized by category (indexing, exploration, querying, analysis, management), semantic search, cross-dataset joins, correlations, NL summaries, data quality tools, built-in guardrails, full configuration reference
- **QUICKSTART.md** — new beginner-friendly guide: install, connect, index, query in three steps. Plain-English examples throughout.
- **USER-MANUAL.md** — comprehensive manual for non-developer users (analysts, finance, ops). Covers all 18 tools with plain-language explanations, real-world "ask your AI" examples, tips, best practices, and troubleshooting.

## [0.8.1] — 2026-04-08

### New features

- **`list_repos()` tool** — list GitHub repositories indexed via `index_repo`. Shows repo name, HEAD SHA (truncated to 12 chars), dataset count, total rows, total size, and dataset names for each repo.

### Tests

- 8 new tests (217 total, 10 skipped for optional deps)

## [0.8.0] — 2026-04-08

### New features

- **Semantic / embedding search** — `search_data` now supports `semantic=true` for embedding-based column search. Queries like "where did the crime happen" match `AREA NAME` even without keyword overlap. Three new parameters: `semantic` (enable), `semantic_weight` (blend ratio, default 0.5), `semantic_only` (skip keyword scoring). Lazily embeds columns on first semantic query; embeddings cached persistently in SQLite.
- **`embed_dataset(dataset)` tool** — precompute column embeddings for a dataset. Optional warm-up so the first `search_data` semantic query returns immediately. Supports `force=true` to recompute.
- **Three embedding providers** (first configured wins): sentence-transformers (local, free via `JDATAMUNCH_EMBED_MODEL`), Gemini (`GOOGLE_API_KEY` + `GOOGLE_EMBED_MODEL`), OpenAI (`OPENAI_API_KEY` + `OPENAI_EMBED_MODEL`). All imports are lazy — zero impact when semantic search is not used.
- **`[semantic]` optional dependency** — `pip install jdatamunch-mcp[semantic]` installs sentence-transformers

### Tests

- 32 new tests (209 total, 10 skipped for optional deps)

## [0.7.1] — 2026-04-08

### New features

- **`delete_dataset(dataset)` tool** — remove an indexed dataset and its SQLite store, freeing disk space. Returns rows/columns removed and bytes freed.
- **`join_datasets(dataset_a, dataset_b, join_column_a, join_column_b)` tool** — SQL JOIN across two indexed datasets via SQLite `ATTACH DATABASE`. Supports `inner`, `left`, `right`, and `cross` join types. Column projection (`columns_a`/`columns_b`), per-side filters (`filters_a`/`filters_b`), ordering, and pagination. Handles column-name collisions with `__b` suffix. Row limit capped at 500, 30 columns per side. Right joins emulated via table swap (SQLite limitation).

### Bug fixes

- Fixed unclosed SQLite connections in `create_table` and `create_indexes` that caused `PermissionError` on Windows when deleting datasets (WAL file locks)

### Tests

- 26 new tests (177 total, 10 skipped for optional deps)

## [0.6.0] — 2026-04-08

### New features

- **`get_correlations(dataset)` tool** — compute pairwise Pearson correlations between all numeric columns via SQLite. Returns pairs sorted by |r| descending with strength labels (`very strong`, `strong`, `moderate`, `weak`, `negligible`), direction, and pair counts. Configurable `min_abs_correlation` threshold (default 0.3), optional column filter, `top_n` cap (default 20, max 200). Caps at 50 numeric columns to avoid O(n^2) blowup.

### Tests

- 13 new tests (151 total, 10 skipped for optional deps)

## [0.5.0] — 2026-04-08

### New features

- **`index_repo(url)` tool** — index data files directly from a GitHub repository. Discovers CSV, Excel, Parquet, and JSONL files via the GitHub Trees API, downloads each to a temp directory, and indexes via the existing `index_local` pipeline. Datasets are named `{owner}--{repo}--{filename}`.
  - Incremental: caches HEAD SHA to skip entirely when repo is unchanged
  - Limits: 50 MB per file, 20 files per repo
  - Concurrent downloads (semaphore-limited to 5)
  - Supports `GITHUB_TOKEN` env var for private repos and rate limits

### Tests

- 18 new tests for index_repo (138 total, 10 skipped for optional deps)

## [0.4.0] — 2026-04-08

### New features

- **Natural-language summaries** — every `index_local` call now auto-generates a dataset-level summary and per-column summaries from profiled statistics. Summaries describe data shape, types, ranges, cardinality, quality issues, and temporal spans — no external API calls needed.
- **`summarize_dataset(dataset)` tool** — regenerate summaries for an already-indexed dataset without re-parsing the source file. Useful after schema or profile changes.

### Improvements

- `describe_dataset` now includes `dataset_summary` and per-column `ai_summary` fields in responses
- Column summaries surface cardinality labels (unique identifier, categorical, binary, constant, etc.), null-rate warnings, and value previews for low-cardinality columns

### Tests

- 18 new tests (120 total, 10 skipped for optional deps)

## [0.3.0] — 2026-04-01

### New tools

- **`get_schema_drift(dataset_a, dataset_b)`** — compare schema metadata between two indexed datasets: detects added/removed columns, type changes, and null-rate shifts (≥1% delta). Assessment: `identical` | `additive` | `breaking`. Pure in-memory comparison of indexed profiles — no re-reading source files.
- **`get_data_hotspots(dataset, top_n=10)`** — rank columns by composite data-quality risk combining null rate, cardinality anomalies, and numeric outlier spread (coefficient of variation). Per-column `assessment: low|medium|high`. Top-N capped at 50. Analogous to jcodemunch's `get_hotspots`.

### Tests

- 23 new tests (91 total, 1 skipped for optional deps)

## [0.2.1] — 2026-03-31

### Housekeeping

- Added `LICENSE` file (dual-use: free for non-commercial, paid for commercial)

## [0.2.0] — 2026-03-31

### New features

- **Parquet support** — `.parquet` files indexed and queried via `pyarrow`
- **JSONL/NDJSON support** — `.jsonl` and `.ndjson` files parsed line-by-line; schema inferred from first N rows
- **Token budget enforcement** (`budget.py`) — every tool response is capped at a configurable token limit (`JDATAMUNCH_MAX_RESPONSE_TOKENS`, default 8 000); falls back to generic list-field trimming when needed
- **Anti-loop call tracker** (`call_tracker.py`) — detects and warns when an LLM agent is paginating through a dataset row-by-row in a tight loop
- **Wide-table pagination** — `describe_dataset` auto-paginates at 60 columns; new `columns_offset` parameter lets callers page through remaining columns

### Improvements

- Hard caps added for all tool parameters: `top_n` ≤ 200, `histogram_bins` ≤ 50, `search_data` max_results ≤ 50, `aggregate` limit ≤ 1 000
- `get_rows` / `sample_rows` auto-project to 30 columns on wide tables; caller can override with explicit `columns` list
- `describe_dataset` tool description updated to document pagination behaviour
- `describe_column` and `search_data` tool descriptions document their caps
- Improved test fixtures (`tests/conftest.py`)

### Housekeeping

- Added `LICENSE` file (dual-use: free for non-commercial, paid for commercial)
- `index_local` description updated to list all supported formats

## [0.1.2] — 2026-03-27

### Performance

- Bulk SQLite insert, string fast-path, corrected `is_unique` detection for high-cardinality columns

## [0.1.1] — 2026-03-26

### Bug fixes

- Fixed token cost calculations in benchmark results (were off by 1 000×)

## [0.1.0] — 2026-03-25

### Initial release

- CSV and Excel (.xlsx/.xls) indexing via SQLite
- Tools: `index_local`, `list_datasets`, `describe_dataset`, `describe_column`, `search_data`, `get_rows`, `sample_rows`, `aggregate`, `get_session_stats`
- jMRI-Full compliant
