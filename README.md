# MunchStats — README.md

> **Live:** https://munchstats.com
> **Repo:** https://github.com/PizzaTimeJoshua/munchstats

## Overview
**MunchStats** is a fast, single-page style Flask app that presents Pokémon Showdown usage statistics by format. Pick a ladder (e.g., VGC 2026, OU), then dive into Pokémon detail pages with usage %, common moves, items, abilities, EV spreads, and usage trends. Also features an integrated damage calculator, VGC tournament stats, a searchable team repository, and a replay search engine. Available in English and Spanish, with a selectable site theme.

## Key Features

### Usage Statistics
- Format selector across all generations and metagames (70+ formats)
- Pokémon detail pages (usage %, moves, items, abilities, EVs, natures, teammates, checks & counters)
- Rating threshold controls (e.g., 0/1500/1630/1760)
- Usage trend line chart showing 12 months of historical usage data
- Trend direction indicators (up/down/same) in the Pokémon sidebar list
- Month selector to browse historical stats from any available Smogon month
- On-demand fetching of historical months from Smogon with LRU caching
- Per-Pokémon JSON splitting for fast page loads (~5-50KB per request vs 2-13MB)
- Showdown set export with move/item/ability/spread selection
- EV distribution graph with cumulative toggle
- Tera Type display for Gen 9 formats
- Champions format mod support (custom moves/abilities)

### Damage Calculator
- Integrated Smogon damage calculator at `/calc/`
- Usage-based move, item, and ability suggestions
- IV/EV stat overrides
- Form & type selectors
- Field condition support (weather, terrain, screens)
- Stat boost/reduction controls

### Tournament Stats
- Merged tournament hub at `/tournaments/` with two data sources: official (RK9.gg) events and online (Limitless) events
- **Official (RK9.gg):** per-tournament usage stats with day-based filtering (Day 1, Day 2, Top 16, Top 8), player standings with team compositions, and per-Pokémon win rates
  - Mega forms are resolved from held stones here too (Champions-regulation events), at scrape/aggregation time; `python scripts/scrape_tournaments.py --reaggregate` rebuilds saved tournaments through the current aggregation logic without re-scraping
- **Online (Limitless):** aggregated usage stats from recent Limitless online VGC tournaments (data from [Limitless TCG](https://play.limitlesstcg.com/)), deep-linkable at `/limitless/`
  - Mega forms are resolved from held stones at the decklist level (a Charizard holding Charizardite Y counts as Charizard-Mega-Y), so usage stats, win rates, teams, and archetypes all track each forme separately — matching the Showdown ladder's native form listings
  - Rolling 30-day window per regulation format; only formats with recent events and public team data are offered
  - Tournament-size segments (25+/50+/100+/200+ players) to filter for more competitive events
  - Placement-cut filter (`?cut=` — Top 32 / Top 16 / Top 8) to restrict stats, teams, and standings to top finishers
  - Per-Pokémon usage %, win rates, moves, items, abilities, Tera types, natures, and teammates
  - Team results view grouping identical 6-Pokémon teams into archetypes ranked by usage, with combined win rates and slot-scoped comma-group search (`kingambit focus sash, garchomp` = a Kingambit *holding* Focus Sash alongside a Garchomp; terms also match player/tournament metadata); deep-linkable via `?view=results&q=`
  - Best-performing teams per Pokémon across all events, ranked by Swiss points
- **Individual Limitless events:** per-event pages at `/limitless/event/<id>/` with that tournament's own usage stats, teams, standings, and team archetypes (also cut-filterable)
- **Stage analysis:** "Top Usage by Stage" overview — per-stage top-10 usage with usage-share deltas vs the previous stage (Day 1 / Day 2 / Top Cut on official events; All Teams / Top 32 / Top 16 / Top 8 on single Limitless events) — plus a "Biggest Movers" list of the largest usage shifts between stages
- **Official-event team archetypes:** the Team Results grouping (identical 6-Pokémon teams, combined win rates, comma-group search) is also available for RK9 events, filterable by day
- Top tournament teams shown on Pokémon detail pages — merges RK9 majors with Limitless online events, ranked by Swiss points, then tournament size, then placement
- BO3 format support

### Team Search (VGCPastes)
- Searchable team repository at `/teams/` — team data from the [VGCPastes Repository](https://twitter.com/VGCPastes) (public Google Sheet)
- Repository selector (Champions M-C/M-B/M-A, SV Regulation I)
- Slot-scoped comma-group search: within a comma group, every term must match the same team slot (Pokémon + held item) or the team's metadata; `mode=any` matches any group instead of all
- Filters: has EV spreads, has rental/replica code, has tournament report; sort by newest/oldest/random
- Team cards with Pokémon and item sprites, player/event/rank metadata, and source/report links
- In-site team viewer: the raw Showdown paste, from the published copy (Pokepaste itself only for a team newer than it)
- Reads the copy `scripts/publish_teams.py` publishes to the `teams-data` branch every 6 hours (see Data Pipeline), re-read hourly, with the sheet and Pokepaste as fallback

### Meta Insights
- Analysis page at `/insights/` combining the site's data sources into three reports per VGC regulation:
  - **Tournament Conversion:** highest/lowest win rates from online tournament records (min-games floor so one-off runs don't rank), with usage rank alongside — surfaces overrated and underrated picks; Mega forms resolved from held stones
  - **Tournament Momentum:** usage movement between the rolling window's earlier and recent halves — a fresher rising/falling signal than the monthly ladder stats
  - **Cores:** 2–6 Pokémon cores (6 = full team) with pooled tournament records, sortable by best win rate (with a usage floor), most common (what to prepare for), or best synergy (combined win rate beats every member's solo rate); Mega forms are resolved from held stones, each core deep-links into the Team Results search showing the actual teams, and switching size/sort swaps the table in place without a page reload
  - **Ladder vs Tournament:** biggest gaps between Showdown ladder usage and online tournament usage; tournament Mega forms are resolved from held stones so both sources count each forme separately, matching the ladder's native form listings
  - **Top-Cut Conversion:** all-teams vs top-cut usage across the window's online tournaments, with a selectable cut size (`?cut=` — Top 8/16/32) — what actually converts to top finishes
  - **Rising & Falling:** biggest month-over-month ladder usage movers (hidden for formats in their first tracked month)
- Filters: tournament-size tier (`?min=`) and ladder rating cutoff (`?rating=`)
- Built entirely from data the other pages already load (Limitless aggregate, Smogon index, trend files) — no extra fetching or caching

### Replay Search
- Searchable replay database at `/replays/`
- Filter by format, Pokémon, player, rating, and wins
- Team usage rankings
- Embedded replay viewer
- BO3 replay selector
- Replay data auto-updated ~4×/day by a scheduled GitHub Actions workflow that publishes to the `replay-data` branch; the app pulls it at runtime with ETag caching — no redeploy needed (see Data Pipeline)

### Localization, Themes & Sharing
- **i18n:** full Spanish translation via Flask-Babel — auto-detected from `Accept-Language`, overridable with `?lang=` or the cookie-backed EN/ES picker in the nav; Pokémon, move, item, and ability names intentionally stay in English (competitive lingua franca)
- **Themes:** theme picker with 8 presets (classic dark, light, and Pokémon-inspired themes like Rayquaza, Umbreon, Gengar, Sylveon, Munchlax) — `theme-boot.js` applies the saved theme before first paint, and charts/the replay viewer restyle live on change
- **OG stat cards:** server-rendered Open Graph images (1200×630 PNG via Pillow) so shared Pokémon deep links preview with actual usage stats — covers ladder, RK9, Limitless (rolling window + single events), and Champions pages
- `robots.txt` served at the root

### Contact
- Contact form at `/contact/` (bug reports, feature requests, translation feedback) delivered via Gmail SMTP
- Spam protection layers: Cloudflare Turnstile captcha, hidden honeypot field, minimum message length, and per-IP rate limiting (3/hour)
- Hidden unless all four contact env vars are set (see Deployment)

### Tools
Three sub-tabs at `/tools/`:
- **Extensions** — the Pokémon Showdown browser extensions (VGC Replay Analyzer, VGC Practice Extension)
- **Draft Scout** (`/tools/draft/`) — scout a draft-league opponent's whole roster at once instead of checking Pokémon one at a time. Two rosters (yours and theirs), and two questions answered across all of them
  - **Move coverage:** who has Fake Out, priority, speed control, screens, redirection, hazards…? Curated preset groups plus free-text search over every move and ability. **A preset expands into moves *and* abilities together** where both answer the same question — Weather brings Drought, Drizzle, Sand Stream and Snow Warning alongside Sunny Day, so asking "who sets sun" finds Torkoal, which no move list would. Priority pulls in Prankster/Gale Wings/Triage, Redirection pulls in Lightning Rod and Storm Drain, and Terrain pulls in the surge abilities; a preset carrying abilities is marked with a dot. Results are a **list, not a matrix** — only matches are printed, with everything that matched nothing collapsed onto one line at the end. A twelve-ability preset against ten Pokémon is a 120-cell grid that is almost entirely blank; the same query as a list is usually two or three lines. Groupable by move ("who has Fake Out") or by Pokémon ("what does this bring"), with the old grid still available via `?view=grid`. The Priority group is *derived* from `moves.json` (`priority > 0`) rather than hand-listed, so it cannot fall behind a new generation; moves whose priority is conditional (Grassy Glide) are folded back in explicitly, since the static field reads 0 for them
  - **Usage overlay:** each hit shows how often that Pokémon *actually runs* the move on the selected ladder, not just whether it can learn it — Garchomp, Landorus-T and Rillaboom all learn Earthquake, but at 95%/73%/3% those are three different facts. A Pokémon with no usage row reads as unknown, never as 0%
  - **Speed investment:** for each of your Pokémon, every Speed EV amount that actually raises the stat and which opposing benchmarks it newly beats — plus where investment *stops paying*, so you can put the rest into bulk instead of buying nothing. Speed ties are reported as ties, never rounded up into wins. The Trick Room direction (max EVs while staying slower) is reported alongside
  - **"What it takes to outspeed":** nature is an *output*, not an input. For every Pokémon on their side, the grid reports the least investment that gets past it under a neutral nature and under a +Speed nature separately — whether that nature slot is affordable depends on what else it is doing for damage, which is the player's call. Optional modifiers (Choice Scarf, Tailwind, +1/+2, −1/−2, paralysis) can be switched on **for either side** to have those lines costed too — the drops cover Icy Wind, Electroweb, Sticky Web and Cotton Spore, and are as useful on their side (what your Icy Wind buys) as on yours (what surviving one costs). The four stage changes are mutually exclusive, since they all name one stat stage. The held-item rule applies to *both* sides: their Mega Gengar cannot be given a Choice Scarf either, and assuming one there is the more dangerous error — it invents a threat that cannot exist and would have you over-invest to beat it. A stat drop is not an item, so those still apply to a Mega. Each configuration also gets a one-line **"run N EVs"** summary — the least investment that beats everything that configuration can beat, which is the number that actually goes on the spread ("Scarf Gallade, +Speed: run 172 EVs → 201 Speed, clears the roster, 80 EVs spare"). Within a nature the recommendation ranks by what an option costs to *arrange* — self-contained first (a Scarf is a set slot; Tailwind needs an ally's turn and expires), so Scarf-at-44-EVs beats Tailwind-at-0
  - **Speed abilities are costed automatically**, on both sides and in the ladder: Swift Swim, Chlorophyll, Sand Rush, Slush Rush, Surge Surfer, Unburden, Quick Feet, Slow Start (which halves), and the Booster abilities. They are offered only to Pokémon that actually have them, and every row is labelled with its condition — a doubled Speed that needs rain on the field is a different claim from an unconditional one, so an ability row also ranks below an unconditional answer rather than being treated as a free win. Protosynthesis and Quark Drive apply only where Speed is the species' highest base stat, since they boost whichever stat is highest: Iron Bundle gets the 1.3x, Flutter Mane (highest Special Attack) does not
  - **Megas are costed as two rows**, the Mega and its pre-Mega forme, because Mega Evolution happens mid-battle and the slower turn is real. Held-item modifiers are excluded from **every** column of a Mega's card, the pre-Mega row included: drafting a Mega spends the item slot on its stone for the whole set, so the base forme is already holding it on turn one. "Mega Gengar + Choice Scarf" is an impossible set at any point in the turn, not just after evolving. Wanting a Scarf on the base forme is a different draft pick and is available as one — adding plain Gengar yields a single base row with every item option open, which is also where the real trade-off shows up: Scarf Gengar (110 base × 1.5 = 214) outruns Mega Gengar (130 base, no item, 193)
  - Opponent Speed is shown at three benchmarks (uninvested / max neutral / max +nature) because their real spread is unknown; a Showdown paste pins it where you do know it
  - Rosters accept typed names, bulk lists, or a full Showdown export, and live in the URL so a scouting link can be shared
  - **Saved comparisons:** a whole query — both rosters, presets, modifiers, format, hidden ladder rows — can be named and kept in the browser (`localStorage`), so a league you scout every week is not retyped. Independent of the URL, which stays the sharing mechanism
  - **Ladder rows can be hidden** individually and restored with one click, for benchmarks that are just clutter in a given matchup. Hiding is display-only and says so: the row is still counted in the outspeed maths, because a benchmark you stopped looking at is still one you can lose to
  - **Name tolerance:** draft documents never agree on forme names, so resolution is form-aware rather than purely fuzzy — a qualifier may sit before or after the base name and be spelled either way (`Hisuian Zoroark` / `Zoroark-Hisui` / `Zoroark Hisuian` / `Zoroark-Hisuian` / `H-Zoroark`), Mega orderings all work (`Mega Charizard X` / `Charizard-Mega-X` / `M-Charizard X`), qualifier order is permuted (`Tauros-Paldea-Aqua` / `Tauros Aqua Paldean`), and spoken-only words are dropped (`Shadow Rider Calyrex`, `Zacian Crowned Sword`). Form matching runs *before* fuzzy matching on purpose: fuzzy matching will happily call "Hisuian Zoroark" a good-enough match for plain Zoroark, and silently swapping a forme for its base is worse than admitting ignorance. A trailing `(F)` is treated as a forme where gender is one (Indeedee, Meowstic, Basculegion, Oinkologne — Indeedee-F gets Follow Me and Indeedee-M does not) and as cosmetic everywhere else
  - **Megas** are included with their own stats, typing and ability, movepool inherited from the base forme (marked †). Showdown flags them `isNonstandard: Past` since SV has no Mega Evolution, but draft leagues draft them and the site's default format is a Champions regulation where they are legal via held stones
  - **The roster follows the selected format**, because the three rule sets disagree about which Pokémon exist at all. Runerigus and Mr. Rime are absent from Scarlet/Violet but present in both National Dex and Champions; Rillaboom and Flutter Mane are in the first two and not in Champions. `draft_tools.dex_for_format()` maps a format code to one of `gen9` (983 species) / `natdex` (1377) / `champions` (315, including 77 Megas), and the species picker reloads from `/tools/api/draft/species` when the format implies a different one
  - **Champions is a different stat system, not just a different roster.** It spends 66 stat points (max 32 per stat, step 1, no IVs) through `floor((base + points + 20) * nature)` rather than 508 EVs through the cartridge formula, so its Speed panel is measured in SP with a 0–32 axis. `draft_tools.speed_stat(..., system="champions")` is checked against `app.py`'s own `calculate_champions_stat_value()` so the two cannot drift. The +75 HP / +20 elsewhere in `champions_index_static.json` are the **in-game display stats, not base stats** — feeding them to the formula would apply the bonus twice, so base stats are recovered by removing the bonus. That also picks up the documented Floette override for free (Champions battles it as Floette-Eternal, 92 Speed rather than 52) instead of duplicating the table
  - Deliberately **not** a team builder: it reports data and leaves the decisions to the player
- **Spread Solver** (`/tools/spread-solver/`) — reverse-engineers EV spreads from what a battle showed. Enter two or more teams (Open Team Sheets are the point: species, item, ability, Tera and nature but no EVs), log every damage roll and speed order, and it keeps only the spreads that could have produced all of them
  - Damage rolls are calculated **in the browser** with the same bundled @smogon/calc the site's calculator uses; the server only supplies base stats and priors
  - Interactions carry the context that moves a calc: crits, spread vs. single-target hits, Helping Hand, screens, Friend Guard, Tera, weather/terrain, stat stages, item/ability/status overrides, multi-hit and base-power overrides. Hits on your own ally (a spread Earthquake) are logged the same way
  - Damage can be entered as HP % (with a tolerance, since Showdown rounds), exact HP numbers (which pin max HP outright), or a % range; a KO is matched as "at least the remaining HP"
  - Speed order constrains Speed EVs, with Tailwind, paralysis, stat stages, Choice Scarf / Booster Energy / weather abilities, Trick Room, and speed ties
  - **Scoring:** each candidate spread is scored by *fit* — the probability its damage rolls produce every number logged, so a spread needing the maximum roll four times running is discounted — times a *prior* built from ladder spread usage, published EV spreads (VGCPastes teams that reported EVs), and a penalty for EVs that buy no stat point. The prior is flattened (`p^0.5`) before it competes: raw ladder odds are far too confident to weigh against a damage roll, and the teams this tool is pointed at are exactly the ones that deviate from the ladder
  - **Reading error is modelled.** A percentage read off an HP bar is not exact, so the tolerance is one standard deviation of a Gaussian rather than a hard window; rolls only stop counting past 3σ, where a genuine contradiction begins. A hard box makes the likelihood badly overconfident — a roll 0.99% out counts fully and one 1.01% out counts as impossible — and across a top-cut's worth of interactions those cliffs compound until they overrule a prior that is right. Exact HP, explicit ranges and KOs stay hard, because those are assertions rather than reads
  - Where both sides of an interaction are unknown they resolve each other: one marginal pass, then a **joint refinement** that pins every Pokémon to one concrete spread and re-picks each against the others as they actually stand. A spread that satisfies every logged interaction always outranks one that does not, whatever usage says. (A *second* marginal pass looks like it should help and measurably does not — it re-estimates from point guesses and the errors compound. The joint pass does the same job against concrete spreads and converges instead of drifting.)
  - Candidates are enumerated in ascending EV order so the budget check can break rather than skip, which makes a large search space cheap to walk; anything more than 16 log-units below the best fit is discarded unstored, since it carries ~1e-7 of the leader's posterior weight. Both exist to avoid trimming, which measurement showed was the single biggest source of wrong answers
  - When the search space has to be trimmed, it is trimmed on **evidence only, never on the prior** — a value the rolls rule out is genuinely gone, but a value that is merely uncommon has to survive to be ranked, or the search quietly deletes exactly the unusual spreads the tool exists to find
  - **Consistency check:** after solving, every interaction is re-run against the final spreads and reported. Anything the answer cannot reproduce is flagged as unexplained rather than buried — the headline, the per-Pokémon evidence table and the exported paste all read from that same joint answer, so they cannot disagree with each other
  - **Team output:** a complete, legal set for every Pokémon — solved where the rolls settled it, given where you pinned it, inferred everywhere else — as a table and a ready-to-paste Showdown export. EVs are filled by a knapsack over the remaining budget, so a set is always legal and always spends the full 508 (or 66 stat points). Pokémon with no usage data at all are inferred from nature, moves, item and base stats
  - Cases are stored in the browser only (localStorage), with JSON export/import

### Other
- Privacy policy at `/privacy/` (covers the site and the Android app; linked from About and required by the Play listing)
- No analytics, no ads, no affiliate links, no third-party tracking scripts — removed September 2026 so the site needs no cookie-consent banner
- Shared page chrome (nav tabs, theme/language pickers, meta tags) in `base.html` + `_tabs.html`, extended by every page template

## Tech Stack
- **Backend:** Python 3 · Flask · Flask-Babel (i18n) · Pillow (OG stat cards)
- **Templating:** Jinja2 (`base.html` + `_tabs.html` shared chrome)
- **Frontend:** HTML/CSS/JavaScript · jQuery 3.7.1 · `theme-boot.js` theme engine · shared `style.css`
- **Charts:** Chart.js (EV distribution bar chart, usage trend line chart)
- **Damage Calc:** @smogon/calc 0.11.0 (bundled with esbuild)
- **Process management:** Gunicorn (Procfile; worker recycled via `--max-requests` to cap memory growth)
- **Data:** Per-Pokémon JSON files in `stats/`, trend data in `stats/trends/`, tournament data in `stats/tournaments/`, Limitless data from the `limitless-data` branch cached in `cache/limitless/`, VGCPastes teams from the `teams-data` branch cached in `cache/vgcpastes/`, replay-data cache in `cache/replays/`
- **Automation:** GitHub Actions, all running from `main` only — replay stats to the `replay-data` branch (4×/day), Limitless data to `limitless-data` (every 2 h), VGCPastes teams to `teams-data` (every 6 h), and the mobile app's in-game (hourly check) and official tournament packs (on commit) to `mobile-packs`

## Data Files
- **Per-Pokémon stats:** `stats/{YYYY-MM}/{format}/{rating}/{Pokemon}.json`
- **Index files:** `stats/{YYYY-MM}/{format}/{rating}/_index.json` (Pokémon list + usage + raw count)
- **Trend data:** `stats/trends/{format}/{rating}.json` (12 months of usage % per Pokémon)
- **Tournament data:** `stats/tournaments/{tournament_id}/` (metadata, players, aggregated stats, and pairings — every round's matches)
- **Limitless cache:** `cache/limitless/` (formats, tournament list, per-tournament standings and pairings) — copied from the `limitless-data` branch at runtime, safe to delete
- **VGCPastes cache:** `cache/vgcpastes/` (sheet tabs, Pokepaste texts newer than the published copy) — copied from the `teams-data` branch at runtime, safe to delete
- **Replay-data cache:** `cache/replays/` (replay JSONs pulled from the `replay-data` branch, with `.etag` sidecars) — fetched lazily at runtime, safe to delete
- **EV corpus cache:** `cache/ev_corpus/` (per-species EV spreads parsed out of VGCPastes pokepastes for the Spread Solver, 12h TTL) — fetched lazily at runtime, safe to delete
- **Translations:** `translations/es/LC_MESSAGES/messages.po` (+ compiled `.mo`, committed), `translations/messages.pot` template, `babel.cfg`
- **Metadata:** `stats/pokedex.json`, `stats/moves.json`, `stats/items.json`, `stats/abilities.json`, `stats/forms_index.json`, `stats/meta_names.json`
- **Learnsets:** `stats/learnsets_gen9.json` (SV dex, Gen 9 sources only — 983 Pokémon, ~610KB) and `stats/learnsets_natdex.json` (National Dex: every species, moves from any generation, each labelled with the newest generation it came from — 1377 Pokémon, ~1.3MB). Champions uses its own movepools from `champions_index_static.json`, plus 77 Megas grafted on: that index is built from the Champions mod's learnsets, where Mega Evolution is a held stone rather than a species, so it lists only base formes — a Mega is added when its base forme is on the roster, taking the base's movepool and the Mega's own stats, typing and ability (this picks up the Champions-only Megas such as Mega Raichu and Mega Victreebel too). Without them "Mega Charizard Y" resolved to plain Charizard, which is the silently-wrong-forme failure the resolver exists to avoid. Two files rather than one with per-move generation tags: a draft is played under one rule set at a time, so the useful thing is an index that is internally consistent and can be named in the UI. Built by `buildLearnsets()` from Showdown's `learnsets.json`, keeping only sources tagged for this gen so transfer-only moves cannot leak in. Move ids are interned into a shared list and referenced by index. Two inheritance rules apply: evolutions keep their pre-evolutions' moves (Incineroar's Fake Out is an egg move on Litten — its own entry is a Gen 7 event and is correctly dropped), and a forme with no Gen 9 movepool of its own falls back to its base forme (every Therian forme has an entry carrying only pre-Gen-9 sources). The fallback does not *merge*, which is what keeps Wicked Blow and Surging Strikes on separate Urshifu formes — and it takes the base's **fully resolved** pool, not just its own entry, or a Mega would silently lose the moves its base inherits from pre-evolutions. Megas and Primals are kept despite their `Past` flag (see Draft Scout); `inheritsMovepool` lists the formes whose pool came from another forme
- **Champions mod:** `stats/champions_moves.json`, `stats/champions_abilities.json`

## Routes (Flask)

### Pages
- `GET /` → home/index (default format)
- `GET /<format_code>/` → format landing
- `GET /<format_code>/<rating>/` → format with specific rating
- `GET /<format_code>/<rating>/<pokemon_name>` → Pokémon detail page
- `GET /calc/` → damage calculator (also `/calc/<format_code>/` and `/calc/<format_code>/<rating>/`)
- `GET /champions/` → Champions format stats (also `/champions/<fmt>/` and `/champions/<fmt>/<pokemon_name>`)
- `GET /tournaments/` → tournament hub, official RK9 source (also `/tournaments/<id>/`, `/tournaments/<id>/<day_filter>/`, `/tournaments/<id>/<day_filter>/<pokemon_name>`)
- `GET /limitless/` → tournament hub, online Limitless source (also `/limitless/<format_id>/`, `/limitless/<format_id>/<segment>/`, `/limitless/<format_id>/<segment>/<pokemon_name>`; all accept `?cut=8|16|32`)
- `GET /limitless/event/<tournament_id>/` → single online tournament's stats (also `/<pokemon_name>`, `?cut=`)
- `GET /teams/` → VGCPastes team search (also `/teams/<repo_id>/`)
- `GET /insights/` → meta insight reports (also `/insights/<format_id>/`; `?min=` size tier, `?rating=` ladder cutoff, `?cores=` core size 2–6, `?sort=` core sort wr/usage/lift, `?cut=` top-cut size 8/16/32)
- `GET /replays/` → replay search (also `/replays/<format_code>/`)
- `GET /replays/watch/<replay_id>` → replay viewer
- `GET /tools/` → tools page (Extensions sub-tab)
- `GET /tools/spread-solver/` → Spread Solver (also `/tools/spread-solver/<format_code>/`)
- `GET /tools/draft/` → Draft Scout (also `/tools/draft/<format_code>/`; rosters and query carried in `?mine=`/`?theirs=`/`?moves=`/`?presets=`/`?abilities=`)
- `GET /about/` → about page
- `GET|POST /contact/` → contact form (hidden unless contact env vars are set)
- `GET /robots.txt` → robots file
- All pages accept `?lang=en|es` to switch language (also persisted via a `lang` cookie)

### API
- `POST /search_pokemon` → fuzzy search redirect
- `GET /api/<format_code>/<rating>/<pokemon_name>` → Pokémon data JSON
- `GET /api/<format_code>/<rating>/` → format index JSON
- `GET /api/<format_code>/<rating>/calc/<pokemon_name>` → calc data JSON
- `GET /api/moves/search` → move autocomplete
- `GET /api/tools/spread-context/<format_code>/<rating>/<pokemon_name>` → Spread Solver priors for one species: base stats, the format's EV rules, ladder spread usage, and published EV spreads scraped from VGCPastes pokepastes (`?community=0` skips the paste corpus, the only slow half)
- `GET /tools/api/draft/scout` → Draft Scout coverage + Speed plans + outspeed-requirement grid for two rosters (`?mine=`, `?theirs=`, `?moves=`, `?presets=`, `?abilities=`, `?fmt=`, `?rating=`, `?my_mods=`, `?their_mods=`). `my_mods`/`their_mods` name modifiers to *enumerate* (scarf, tailwind, boost1, boost2, para), not to assume — each adds a costed column rather than changing one answer
- `GET /tools/api/draft/resolve` → resolve pasted roster text (list or Showdown export) to species, without loading usage (`?dex=`)
- `GET /tools/api/draft/lookup` → move + ability autocomplete for the Draft Scout query box
- `GET /tools/api/draft/species?dex=gen9|natdex|champions` → the species one rule set allows (served rather than embedded; the three together are ~2600 entries)
- `GET /api/pokemon-teams/<format_code>/<pokemon_name>` → top tournament teams using Pokémon
- `GET /api/pokemon-replays/<format_code>/<pokemon_name>` → related replay links
- `GET /tournaments/api/<tournament_id>/<day_filter>/` → tournament data JSON
- `GET /tournaments/api/<tournament_id>/teams/<pokemon_name>` → teams using Pokémon
- `GET /tournaments/api/<tournament_id>/standings` → player standings
- `GET /tournaments/api/<tournament_id>/results/` → official-event team archetypes (`?day=` filter, `?q=` comma-group search)
- `GET /limitless/api/<format_id>/<segment>/` → Limitless usage stats JSON (also `/<pokemon_name>`; `?cut=` placement filter)
- `GET /limitless/api/<format_id>/teams/<pokemon_name>` → best teams using Pokémon (`?min=` tournament size, `?cut=` placement)
- `GET /limitless/api/<format_id>/results/` → team archetypes (`?q=` slot-scoped comma-group search, `?min=` size, `?cut=` placement)
- `GET /limitless/api/event/<tournament_id>/` → single-event usage stats JSON (also `/<pokemon_name>`; `?cut=`)
- `GET /limitless/api/event/<tournament_id>/teams/<pokemon_name>` → one event's teams using Pokémon (`?cut=`)
- `GET /limitless/api/event/<tournament_id>/standings` → one event's standings (`?cut=`)
- `GET /limitless/api/event/<tournament_id>/results/` → one event's team archetypes (`?q=`, `?cut=`)
- `GET /teams/api/<repo_id>/` → VGCPastes team search (`?q=` comma-group search, `?evs=`/`?code=`/`?report=` filters, `?sort=newest|oldest|random`, `?mode=any`, paged via `offset`/`limit`)
- `GET /teams/api/<repo_id>/paste/<team_id>` → raw Showdown text of a team's Pokepaste
- `GET /replays/api/search` → replay search with filters
- `GET /replays/api/default` → default replay listing
- `GET /replays/api/rankings` → team usage rankings

### Mobile API v1 (`munchstats/mobile_api.py`)
Versioned, offline-oriented endpoints for the Android app (repo: `munchstats-app`).
Shaping and revision rules live in `munchstats/mobile_api.py`; the routes are in `app.py`.

- `GET /api/v1/meta` → months, formats and rating cutoffs the app may request
- `GET /api/v1/sync/manifest?month=` → a content-derived `revision` per format/rating dataset, plus one covering the whole month
- `GET /api/v1/index/<format_code>/<rating>/?month=` → the ranked species list for one dataset
- `GET /api/v1/pokemon/<format_code>/<rating>/<pokemon_name>?month=` → one Pokémon, without the page chrome (`?graph=1` adds the stat-distribution histogram — see below)
- `GET /api/v1/pack/manifest?month=` → what precomputed detail packs exist, with sizes and revisions
- `GET /api/v1/pack/<format_code>/<rating>/?month=` → **every Pokémon's full detail** for one dataset, served as the precomputed gzipped file (`Content-Encoding: gzip`, no decompress-recompress). This is what makes a format usable offline rather than merely browsable
- `GET /api/v1/pack/indexes?month=` → **every** dataset's species list in one response (252 datasets, 72k rows, 2.4 MB raw / 0.54 MB gzipped). What the app downloads on first run and at a month boundary; memoised like the manifest (~4 s cold, ~60 ms warm)
- `GET /api/v1/champions/<format_code>/` → species list for an in-game Champions format
- `GET /api/v1/champions/<format_code>/<pokemon_name>` → one in-game Pokémon

Formats are tagged with a `category` (`in_game` or `showdown`) so the app can
build its In-Game / Showdown tabs without pattern-matching format codes, and
every species payload carries a `value_kind` (`usage` or `rank`): the ladder
ranks by usage share, the in-game feed publishes a placing, and a client that
assumed one would render `#1` as `1%`. Trend series carry the same distinction —
usage trends climb as a Pokémon gets popular, rank trends fall.

Three things differ from the web `/api/` endpoints, and each is deliberate:

**Chrome is hoisted out.** A web detail response is 78–80% data that is identical
for every Pokémon in the format — the ~850-entry species list, the format list,
the month list. Caching a whole format on a phone costs 39 MB that way and 16 MB
here. Passing `include_species_list=False` to `compile_page_data()` also skips
*building* that list, which is ~2x faster per request.

**Revisions are content-derived, never mtimes.** A revision is hashed from the
battle count, species count and index size in `_index.json`. A Heroku redeploy
rewrites every file's mtime without changing any data, and an mtime-keyed
revision would tell every installed app to re-download all ~250 datasets because
a slug was rebuilt.

**Local months only, and no fuzzy matching.** These endpoints never fall back to
`fetch_remote_format_data()` — it parses a 17–40 MB document, and a phone walking
formats could pin several at once on a 512 MB dyno. Unknown months, formats and
ratings 404. Unlike the web pages, a misspelled Pokémon name 404s instead of
resolving to the nearest match, because the app caches responses under the name
it asked for and would otherwise file one species' data under another's.

Everything is ETagged and answers `If-None-Match` with a `304`, so an app launch
that finds nothing new costs headers and no body. Manifests are memoised on a
stat-only signature of the month's directories (building one opens ~250 files:
1000 ms cold, 6 ms warm).

**Detail packs are precomputed, not built on request.** A 300-species format
takes ~13 s to assemble; the dyno runs one worker with eight threads and also
serves the website, so that is not a request. `scripts/build_packs.py` writes one
gzipped file per format/rating into `stats/<month>/_packs/` plus a manifest.
Run it after `scripts/update_all_data.py`; packs are a pure function of the split stats.
Files are written with `mtime=0`, so rebuilding unchanged data produces
byte-identical output rather than looking like a change to everything downstream.

**Packs are served from GitHub, not from the dyno.** They are published to the
`mobile-packs` branch and fetched by the app directly from
`raw.githubusercontent.com` — the same arrangement as the `replay-data` branch,
for the same two reasons: a data branch triggers no Heroku redeploy, and tens of
megabytes per install has no business crossing a 512 MB dyno that is also
serving the website. `stats/*/_packs/` is gitignored on main so they never reach
the slug. The API's only part is `/api/v1/pack/manifest`, which names the base
URL; `/api/v1/pack/<format>/<rating>/` remains as a local fallback for
development, where nothing is published yet (`PACK_BASE_URL=""` forces it).

Publishing a month is part of the monthly update: once the stats are split,
`scripts/update_all_data.py` builds the month's packs (`scripts/build_packs.py`) and publishes
them to `mobile-packs` (`scripts/publish_packs.py`, in a temporary worktree that checks
out only that month's folder, rebasing onto the workflows' own pushes if they
land first):

```bash
python scripts/update_all_data.py                # ... ends by building and publishing the packs
python scripts/update_all_data.py --no-publish   # build them, publish later:
python scripts/publish_packs.py --month <month>  #   (--dry-run commits without pushing)
python scripts/update_all_data.py --no-packs     # neither
```

Then commit the month's stats to `main` and deploy: the app changes month when
the site's `/api/v1/meta` names the new one, and downloads its packs from
`mobile-packs` then.

The rest publishes itself, from `main` only — a working branch carrying the
workflow files never repeats a job main already does:

| Workflow | When | Publishes |
| --- | --- | --- |
| `update-champions-packs.yml` | hourly check; builds only when the scraper has pushed `champions-data` since the last build | in-game packs → `mobile-packs:stats/champions/` |
| `update-builder-rules.yml` | daily and when the builder changes; compiles Showdown's current Champions legality tables | teambuilder rules → `mobile-packs:stats/builder/champions-rules.json` |
| `update-tournament-packs.yml` | a commit touching `stats/tournaments/` | official event packs → `mobile-packs:stats/tournaments/_packs/` |
| `update-limitless.yml` | every 2 hours | Limitless data and packs → `limitless-data` |
| `update-teams.yml` | every 6 hours | VGCPastes teams and pastes, and the app's team packs → `teams-data` |
| `update-replay-stats.yml` | 4×/day | replay lists and team rankings, and the app's replay files and coded battles (`app/`) → `replay-data` |

`scripts/build_builder_rules.mjs` resolves one Showdown commit and compiles its
Champions format definitions, tiers, learnsets, moves, items, abilities, and
rulesets into data-only JSON. The app bundles a snapshot and checks the
published copy when Champions rules are needed. Run
`node scripts/build_builder_rules.mjs --ref <Showdown SHA>` to reproduce a snapshot.

Tournament packs (`munchstats/tournament_packs.py`, shared by both builders) carry each
event's numbers exactly as the tournament pages compute them — the builders
call the same functions — with every cut, the standings with team sheets, and
every round's pairings. Text shared across Pokémon (move tooltips, item
descriptions and icons, sprites, types, base stats) is stored once per pack
rather than per entry, and lists are kept to their top entries. Official
events come to about 3.4 MB for 33; a Limitless regulation's 30-day pack is
about 360 KB.

Both builders also write one file per regulation of every run's team
(`teams/<format>.json.gz`, `tournament_packs.TeamRuns`) for the app's Teams
tab, which groups them into archetypes. Each distinct set is stored once and
runs refer to it by position — players copy sets, and a month of M-C events
had 42,000 slots but 15,000 distinct sets — so a regulation's online month is
about 330 KB and an official regulation 30–350 KB.

The Teams tab's VGCPastes packs come from `scripts/publish_teams.py` on `teams-data`:
one per repository (`app/<repo>.json.gz`, listed in `app/index.json`), each
team with its paste parsed into sets by the calc import's own helpers — about
250 bytes a team gzipped, roughly 1 MB for all four repositories.

**`graph_data` is opt-in.** It was 6.3 KB of a 13.4 KB species payload (47%) and
most of the build time, because the histogram walks every recorded spread across
six stats. The usage lists beside it are already capped at their top 10–15
entries by `compile_top_data`, so trimming *those* tails saves ~1% — this single
field is where a payload's weight actually was. Omitting it by default took a
species from 4.63 KB to 1.55 KB gzipped and 125 ms to 47 ms to build (−67% / −63%),
which is what makes a whole-format offline pack feasible: 0.42 MB instead of
1.25 MB for a 277-species VGC format. Pass `?graph=1` where the histogram is
actually drawn. Web pages are unaffected — `compile_page_data` still returns it.

`fuzzy_match()` now returns an exact (case-insensitive) hit without running
difflib. The search was ~25% of the time spent building a detail payload, on
every request, while nearly all of them name a real Pokémon exactly: 1.26 ms →
0.06 ms on that path. Typos still resolve, so the web pages' tolerance is intact.

**Developing against this server.** `python app.py` binds `0.0.0.0:5000` so a
phone on the same Wi-Fi can reach it; the app derives that address from Expo's
dev-server URI rather than hardcoding an IP. `HOST` and `PORT` override, and
`HOST=127.0.0.1` restores loopback-only.

Werkzeug's interactive debugger is disabled whenever `HOST` is not loopback: it
runs arbitrary Python from the browser, which is fine on `127.0.0.1` and an open
door on shared Wi-Fi. The auto-reloader stays on either way.

### OG Stat Cards (link-preview PNGs)
- `GET /og-card/<format_code>/<rating_threshold>/<pokemon_name>.png` → ladder stats card
- `GET /og-card/tournaments/<tournament_id>/<day_filter>/<pokemon_name>.png` → official-event card
- `GET /og-card/limitless/<format_id>/<segment>/<pokemon_name>.png` → Limitless rolling-window card
- `GET /og-card/limitless-event/<event_id>/<pokemon_name>.png` → single Limitless event card
- `GET /og-card/champions/<fmt>/<pokemon_name>.png` → Champions card

## Project Structure
```
static/
  tools_2.3.js                Main frontend logic
  damage_calc.js              Damage calculator UI
  replay_search.js            Replay search/filtering
  tournament_stats.js         Tournament page logic
  spread_solver.js            Spread Solver (EV reverse-engineering, runs client-side)
  draft_scout.js              Draft Scout (two rosters, coverage matrix, EV strips)
  theme-boot.js               Theme engine (preset registry, pre-paint apply, picker menu)
  style.css                   Shared site styles + per-theme token blocks
  robots.txt
  vendor/smogon-calc.js       Bundled Smogon damage calculator
  pokemonicons-sheet.png, itemicons-sheet.png, favicon.ico
templates/
  base.html                   Shared page chrome (head, meta/OG tags, theme + lang boot)
  _tabs.html                  Nav tabs partial with language and theme pickers
  _tools_subtabs.html         Sub-tab bar shared by the /tools/ pages
  index.html                  Main stats page
  tournaments.html            Tournament stats page
  teams.html                  VGCPastes team search page
  insights.html               Meta insights page
  replays.html                Replay search page
  watch.html                  Replay viewer
  contact.html                Contact form
  tools_solver.html           Spread Solver page
  tools_draft.html            Draft Scout page
  tools.html, about.html, 404.html, 500.html
stats/
  {YYYY-MM}/                  Per-Pokémon split stats by month/format/rating
  trends/                     Pre-computed 12-month usage trend data
  tournaments/                Tournament data (RK9.gg)
  replays/                    Replay data (bundled snapshot; fresh copies pulled from replay-data branch)
  pokedex.json, moves.json, items.json, abilities.json, etc.
translations/
  messages.pot                Translation template (pybabel extract)
  es/LC_MESSAGES/             Spanish catalog (messages.po + compiled messages.mo)
.github/workflows/
  update-replay-stats.yml     Scheduled replay-stats update (GitHub Actions)
  update-teams.yml            VGCPastes teams → teams-data, every 6 hours
app.py                        Flask application
munchstats/                   Modules the site imports
  limitless_stats.py          Limitless API client + online tournament usage aggregation
  insights.py                 Meta insight report builders (pure functions over loaded data)
  draft_tools.py              Draft Scout engine: movepool queries, preset groups, Speed maths
  vgcpastes.py                VGCPastes sheet client + team search
  replay_db.py                Replay search databases (one SQLite file per format): build + query
  og_card.py                  Open Graph stat card renderer (Pillow, Flask-free)
  mobile_api.py               Mobile API v1 payload shaping + sync revisions (Flask-free)
  tournament_packs.py         Shared shaping for the app's tournament packs, official and Limitless
  compact_packs.py            Compact layout for the app's usage packs
  battle_codec.py             The battle codec: canonical battle lines, the model, the file formats
scripts/                      Data jobs; run from the repo root as python scripts/<name>.py
  update_all_data.py          Data pipeline (downloads, splits, generates trends)
  scrape_tournaments.py       Tournament data scraper (RK9.gg)
  build_packs.py              Precomputes the app's offline detail packs (run by update_all_data.py)
  publish_packs.py            Publishes a month's packs to the mobile-packs branch (run by update_all_data.py)
  build_champions_pack.py     Precomputes the in-game Champions packs (update-champions-packs.yml)
  build_tournament_packs.py   Precomputes the official tournament packs (update-tournament-packs.yml)
  publish_limitless.py        Publishes Limitless data and the app's packs (limitless-data)
  publish_teams.py            Publishes VGCPastes teams, pastes and the app's team packs (teams-data)
  build_replay_packs.py       Builds the app's replay files (run by update-replay-stats.yml)
  build_replay_db.py          Builds the site's replay search databases (same workflow)
  build_battle_packs.py       Codes each replay's battle for the app to watch offline (same workflow)
  build_sprite_pack.py        Builds the replay player's Mystery Dungeon sprite pack (same workflow)
  build_builder_rules.mjs     Champions teambuilder legality snapshot (update-builder-rules.yml)
  build_sprite_strips.py      Slices the icon sheet into strips for the mobile app
  smogon-calc-browser.js      Entry point for the bundled Smogon calc (npm run build:calc)
babel.cfg                     pybabel extraction config
Procfile
requirements.txt
package.json
```

## Data Pipeline
Run `scripts/update_all_data.py` to update all data:
```bash
python scripts/update_all_data.py
```
This will:
1. Download latest Pokémon data (pokedex, moves, items, abilities, sprites) and build the Gen 9 learnset index
2. Download current month's usage stats from Smogon
3. Split monolithic JSON files into per-Pokémon files
4. Generate 12-month usage trend data from Smogon chaos files
5. Generate format name mappings
6. Download Champions mod data
7. Build the mobile app's packs for the month and publish them to the `mobile-packs` branch (`--no-publish` to build only, `--no-packs` to skip)

To update tournament data separately:
```bash
python scripts/scrape_tournaments.py
python scripts/scrape_tournaments.py --pairings   # refetch only pairings (and records) for saved events
python scripts/scrape_tournaments.py --missing-teams   # fetch only team lists a scrape failed to get (e.g. the network dropped)
```
The scraper is VGC-only: RK9 lists TCG events beside VGC ones, and they are skipped. Each new event is tagged with `app.py`'s `CURRENT_VGC_FORMAT`, the regulation being played now, which is what a format's pages pick their tournaments by. `--format <code>` tags it with another (a backfill, or a region still on the previous regulation), and a `--force` re-scrape keeps the format the event was saved with. Each event also gets `pairings.json` — every round's matches, who played whom and who won — which is what the app's player runs are built from. **Records come from those results**, not from the "(W-L-T)" RK9 prints beside each name: in Swiss rounds that record already includes the round, and the old parser added the round's result again, so every saved record carried a duplicate of the player's last game (a champion who played 17 rounds was saved as 16-2 instead of 15-2). `--pairings` rewrote the records of every saved event; two players sharing a name are left as they were, since the pairings cannot tell them apart.

### Limitless Online Data
The site reads Limitless data from the **`limitless-data` branch**, not from the [Limitless API](https://docs.limitlesstcg.com/developer.html). `.github/workflows/update-limitless.yml` runs `scripts/publish_limitless.py` every two hours — the only thing that calls the API — which fetches new events' standings and pairings (finished events of 25+ players from the last 90 days; the previous snapshot seeds each run, so only unseen events are fetched) and publishes them as one force-pushed commit, so the branch never grows:
- `limitless/` — formats, the event list, and each event's standings and pairings, in the shapes `limitless_stats` caches, so everything past the fetch is unchanged.
- `app/` — the mobile app's packs: each regulation's 30-day stats at every size tier and cut, and one pack per event in that window.

At runtime `limitless_stats` copies what it needs into `cache/limitless/` (the format list cached 12 hours, the event list 1 hour, standings forever), and the cache is still warmed at startup — from GitHub's CDN now, so a dyno restart costs Limitless nothing. Anything not published falls back to the API as before; `LIMITLESS_API_FALLBACK=0` turns that off, and `LIMITLESS_SOURCE=api` reads the API directly (what the publisher does). `LIMITLESS_API_KEY` sends an access key with API requests (optional; the workflow reads it from a repository secret of the same name).

### VGCPastes Team Data
The site reads VGCPastes teams from the **`teams-data` branch**. `.github/workflows/update-teams.yml` runs `scripts/publish_teams.py` every six hours — the only thing that reads the sheet and pokepast.es — which reads each repository's tab of the public spreadsheet, fetches the Pokepaste of every team the previous snapshot lacks (pastes never change, so only new teams'; one request a second, newest first, within a 30-minute budget), and publishes one force-pushed commit:

- `site/<repo>.json.gz` — the tab as `vgcpastes` parses it; `site/pastes/<repo>.json.gz` — `{paste id: text}` for its teams
- `app/index.json`, `app/<repo>.json.gz` — the mobile app's packs, each team's paste parsed into sets

Six hours rather than the twelve the site used to cache the sheet for: a check that lands just before the sheet changes leaves the change waiting a whole interval. At runtime `vgcpastes` re-reads the tabs hourly and holds each repository's pastes in memory, so the team viewer and the Spread Solver's published spreads need no Pokepaste request (the Solver now counts every team the copy holds, not the newest 30). The sheet and Pokepaste remain the fallback — before the branch exists, when it is unreachable, and for a team added since the last run. `VGCPASTES_SOURCE=live` reads them directly (what the publisher does). Like the Limitless cache, it is warmed in a background thread at startup.

### Replay Stats Automation
`.github/workflows/update-replay-stats.yml` runs the replay scraper on a schedule (4×/day) via GitHub Actions: it scrapes new Showdown replays, rebuilds the searcher/team-ranking JSONs, and publishes them to this repo's **`replay-data` branch** — not `main`, so no Heroku redeploy is triggered. They are stored gzipped (`.json.gz`): the busiest formats exceed GitHub's 100MB file limit uncompressed, and gzip runs them roughly 7× smaller. The app fetches them from `raw.githubusercontent.com` on demand, decompresses them into `cache/replays/`, and revalidates at most every 30 minutes using ETags (unchanged checks are cheap 304s); it falls back to a stale cached copy, then to the snapshot bundled in the deploy at `stats/replays/`. Set `REPLAY_DATA_URL=""` to skip remote fetching and serve the local `stats/replays/` copies directly (dev).

The same run works out which players are bots (`bot_list.py` in the scraper). Showdown gives registered bots a rank of their own, and `https://pokemonshowdown.com/users/<id>.json` reports it: `group == 10` is the bot rank, and the numbers are not a ranking, so only equality means anything. A name is resolved once and remembered in the scraper's `stats/`, inside the path the workflow's cache carries between runs, so a run only asks Showdown about names it has never seen — busiest first under a budget, which is what matters, since bots are high-volume by nature: in Reg M-C the 400 busiest accounts cover 45% of the format's replays. The accounts found are published as `bot-players.json` beside the replay lists (and bundled at `stats/replays/bot-players.json` as the fallback; without it nothing is hidden). The searcher hides their games unless **Hide Bot Accounts** is unticked, and the team rankings are built without them altogether — a team's record would otherwise be made of games the searcher will not show, and farming bots inflates a rating and a win rate as surely as being one does. Accounts that ladder like bots without carrying the rank can be pinned by hand in the scraper's `bot-overrides.json`.

The same run builds the mobile app's replay files into `app/` on that branch (`scripts/build_replay_packs.py`, standard library only, so the workflow checks out just it and two data files): each format's replays split into one small file per upload day — a past day never changes, so after the first download the app fetches only today's every six hours — plus the top 500 teams per format, a species → [icon, Showdown sprite id] table, each format's Pokémon (`species.json.gz`), so the app downloads only the battle sprites of the formats a user keeps, and the bot accounts (`bots.json.gz`, a kilobyte) so the app hides their games as the site does — its own file, not a mark on each replay, because a day file is kept by content hash and marking them would have every install fetch every day again. About 10 MB for all formats; the app searches it on the phone rather than asking the site, and fetches a battle's log from Showdown only when it is watched.

Then the battles themselves (`scripts/build_battle_packs.py`, with `munchstats/battle_codec.py`): every replay's battle coded small enough that a month of every format is about 25 MB, where the logs are nearly 2 GB. The codec keeps what the battle shows — the protocol lines and open team sheets, nicknames as species — and drops chat, timers and the like; everything it keeps comes back exactly. Each decision in a battle (which command, which Pokémon, which move, how much HP) is coded against what the battle has shown so far, by a context-mixing model trained on the format's recent games and shipped to the app as a table: `app/battles/<format>/model-<id>.bin.gz`, one a month, and `app/battles/<format>/<day>.bin`, one battle per replay in that day's replays file, in its order. `index.json` lists them: the format's models under `battles`, each day's battle file on its row with the revision of the replays file it follows. The phone decodes one battle at a time against the model (the app's `src/replays/codec`, a port of the decoder, checked against files this builds). The build starts from the files last published: a model is kept for its month and a coded battle never changes, so a run codes only new replays — the first run's backfill takes a few runs, 90 minutes at a time, and replays not coded yet are fetched from Showdown by the app.

And the replay player's Mystery Dungeon sprites (`scripts/build_sprite_pack.py`, with Pillow): every Pokémon the replays show, as the [PMD Sprite Collab](https://sprites.pmdcollab.org) ([SpriteCollab](https://github.com/PMDCollab/SpriteCollab)) draws it -- and its portrait, for the player's team preview -- which shares its sprites under CC BY-NC 4.0 — free, non-commercial use, with the artists credited; the app lists them. Each Pokémon's sheets are cut to the animations the player uses (Idle, Attack, Shoot, SpAttack, Rotate, Charge, Hurt, Sleep) and the facings it shows — toward and away from the viewer, and for moves aimed at a foe the diagonals too, so a Pokémon attacking across the field in doubles turns to its target — trimmed to what is drawn, each drawing kept once, packed into one image, scaled twice for crisp pixels and saved as a palette PNG, `app/pmd/<sprite id>.png` with its portrait beside: about 16 KB each, some 23 MB for about 1,430 Pokémon (those the collab has only a portrait of yet, a portrait alone), and a change fetches just that one again. `app/pmd/index.json.gz` says where each animation's frames are in its image, how long each shows, where the Pokémon stands in them, where its portrait is, and who drew each; `index.json` lists it under `pmd`. Built on the files last published, so only sprites the collab has changed since are fetched; a run that cannot reach the collab publishes the pack as it was.

The raw replay cache is carried between workflow runs via `actions/cache`, seeded from a release asset on the private scraper repo. Requires one repository secret, `SCRAPER_TOKEN` (fine-grained PAT with Contents:Read on the scraper repo); until it is set, runs are silent no-ops. It can also be triggered manually via `workflow_dispatch`.

### Translations (i18n)
UI strings are wrapped with Flask-Babel; the Spanish catalog lives in `translations/es/LC_MESSAGES/`. To update after adding or changing strings:
```bash
pybabel extract -F babel.cfg -o translations/messages.pot .
pybabel update -i translations/messages.pot -d translations
# ...edit translations/es/LC_MESSAGES/messages.po...
pybabel compile -d translations
```
Commit the compiled `.mo` — it is what gets deployed (no compile step on the server). Literal `%` in a translated string must be escaped as `%%`. Pokémon, move, item, and ability names are deliberately left untranslated.

### Static assets & cache busting
Templates reference static files with `asset_url('name.js')`, **not** `url_for('static', ...)`:
```jinja
<script src="{{ asset_url('tools_2.3.js') }}"></script>
<link rel="stylesheet" href="{{ asset_url('style.css') }}">
```
`asset_url` appends `?v=<sha256 prefix>` of the file's contents, so editing a file changes its URL on its own — there are no `?v=N` numbers to bump by hand, and no way to ship an edit that returning visitors keep a stale copy of. (The old manual scheme had already drifted: `style.css` was `?v=9` in `base.html` and `?v=4` in the standalone pages.)

Hashes are computed once per process; in debug they're recomputed per request so local edits appear on reload. Any static URL carrying `?v=` is served `Cache-Control: public, max-age=31536000, immutable` — safe because the URL changes whenever the bytes do. Requests without `?v=` (e.g. `static/replay_assets/`, fetched by hardcoded path from the replay player) keep Flask's default revalidation.

Third-party libraries are vendored under `static/vendor/` rather than loaded from a CDN, so no visitor IP is handed to a third party on page load. Font Awesome's CSS resolves its fonts via `../fonts/`, so keep the `css/` + `fonts/` pair adjacent if you upgrade it.

## Local Setup
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
npm install                # for damage calc build
```

## Run
```bash
# Dev
export FLASK_APP=app.py  # Windows: set FLASK_APP=app.py
flask run

# Dev, reachable from a phone on the same Wi-Fi (what the mobile app uses)
python app.py            # binds 0.0.0.0:5000; HOST/PORT override both

# Prod-like (mirrors Procfile: single worker + threads to fit Heroku's 512MB dyno;
# --max-requests recycles the worker periodically to cap memory growth)
gunicorn app:app --workers 1 --threads 8 --max-requests 6000 --max-requests-jitter 600 --bind 127.0.0.1:8000
```

## Deployment
- **Heroku / Render / Fly.io:** use `Procfile` (single gunicorn worker with 8 threads and periodic worker recycling, tuned for a 512MB dyno).
- Ensure the `/stats` directory is populated at build/deploy time.
- Optionally set `LIMITLESS_API_KEY` for the Limitless API (works keyless by default).
- Contact form (all four required, otherwise the form is hidden): `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`, `CONTACT_EMAIL_ADDRESS`, `CONTACT_EMAIL_APP_PASSWORD` (Gmail address + app password; used as both SMTP login and recipient).
- Optionally set `PACK_BASE_URL` to override where the app fetches offline packs from (defaults to this repo's `mobile-packs` branch on `raw.githubusercontent.com`; empty string = serve them from the API instead, for dev).
- Optionally set `REPLAY_DATA_URL` to override where replay JSONs are fetched from (defaults to this repo's `replay-data` branch on `raw.githubusercontent.com`; empty string = serve bundled local copies).

## Contributing
Issues and PRs welcome — especially for new formats, better UX, or data visualizations.
