# MunchStats

Competitive Pokémon usage stats, tournament results, teams and replays, with a damage calculator and tools for team building.

[munchstats.com](https://munchstats.com) · [Android app on Google Play](https://play.google.com/store/apps/details?id=com.munchstats.app)

## Features

- **Ladder usage** (`/`): Smogon's monthly stats for every format and rating cutoff. Moves, items, abilities, spreads, Tera types, teammates, checks and counters, and 12 months of usage trends. Older months load on demand.
- **Pokémon Champions** (`/champions/`): in-game battle data for the Champions regulations.
- **Tournaments** (`/tournaments/`, `/limitless/`, on the same tab as the ladder and in-game usage): usage, win rates, standings and team archetypes from official events (RK9) and online events (Limitless). Filter by day, event size and placement.
- **Teams** (`/teams/`): search the VGCPastes repository and recent online tournament teams by Pokémon, item, player or event, and open the full paste for any team.
- **Replays** (`/replays/`): search Showdown replays by format, Pokémon, player and rating, watch them on the site, and see the most successful teams. Bot accounts are hidden by default.
- **Insights** (`/insights/`): tournament win rates, top-cut conversion, usage momentum, cores, ladder versus tournament gaps, and the month's biggest risers and fallers.
- **Damage calculator** (`/calc/`): built on `@smogon/calc`, with sets from usage data and team import from Showdown text or Pokepaste.
- **Tools** (`/tools/`): Draft Scout compares two draft-league rosters for move coverage and Speed benchmarks. Spread Solver works out EV spreads from the damage and Speed order seen in a battle. Also links the Showdown browser extensions.

The site is available in English and Spanish and has eight color themes. Shared links preview with a stat card. There are no analytics, ads or tracking scripts; see the [privacy policy](https://munchstats.com/privacy/).

## Getting started

Developed on Python 3.13. Node.js is needed only to rebuild the bundled damage calculator.

```bash
git clone https://github.com/PizzaTimeJoshua/munchstats.git
cd munchstats
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The site runs at http://localhost:5000. The repository includes the latest month of stats, so nothing needs to be downloaded first.

`python app.py` listens on all network interfaces so a phone on the same Wi-Fi can reach it while developing the app. The interactive debugger is enabled only when bound to localhost. Set `HOST=127.0.0.1` to keep the server local, or `PORT` to change the port.

To run it as production does (Linux or macOS):

```bash
gunicorn app:app --workers 1 --threads 8 --max-requests 6000 --max-requests-jitter 600
```

To rebuild the damage calculator after changing the `@smogon/calc` version:

```bash
npm install
npm run build:calc
```

## Configuration

Everything is set through environment variables, and all of them are optional. A `.env` file in the project root is loaded automatically.

| Variable | Purpose |
| --- | --- |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile keys for the contact form. |
| `CONTACT_EMAIL_ADDRESS`, `CONTACT_EMAIL_APP_PASSWORD` | Gmail address and app password used to send and receive contact messages. The contact form is hidden unless all four contact variables are set. |
| `LIMITLESS_API_KEY` | Limitless API key. The API also works without one. |
| `LIMITLESS_SOURCE` | Set to `api` to read the Limitless API directly instead of the `limitless-data` branch. |
| `LIMITLESS_API_FALLBACK` | Set to `0` to stop falling back to the Limitless API when published data is missing. |
| `VGCPASTES_SOURCE` | Set to `live` to read the VGCPastes sheet and Pokepaste directly instead of the `teams-data` branch. |
| `REPLAY_DATA_URL`, `CHAMPIONS_DATA_URL`, `CHAMPIONS_RULES_URL`, `LIMITLESS_DATA_URL`, `VGCPASTES_PUBLISHED_URL`, `PAST_FORMATS_URL` | Where each data source is read from. They default to this repository's data branches. An empty `REPLAY_DATA_URL` uses the copy in `stats/replays/`. |
| `PACK_BASE_URL` | Where the Android app downloads offline packs from. An empty value serves them from the API instead. |
| `HOST`, `PORT` | Address for `python app.py`. Defaults to `0.0.0.0:5000`. |

## Data

| Data | Source | Stored in |
| --- | --- | --- |
| Ladder usage | [Smogon](https://www.smogon.com/stats/) | `stats/` on `main` |
| Past formats | [Smogon](https://www.smogon.com/stats/) | `past-formats` branch |
| Official tournaments | [RK9](https://rk9.gg/) | `stats/tournaments/` on `main` |
| Online tournaments | [Limitless](https://play.limitlesstcg.com/) | `limitless-data` branch |
| Teams | VGCPastes sheet and [Pokepaste](https://pokepast.es/) | `teams-data` branch |
| Replays | [Pokémon Showdown](https://replay.pokemonshowdown.com/) | `replay-data` branch, as JSON and SQLite |
| Champions in-game data | Captured in-game by a separate tool | `champions-data` branch |
| Champions Pokémon and their moves | [Pokémon Showdown](https://github.com/smogon/pokemon-showdown) | `stats/` on `main`, and daily additions on `mobile-packs` |
| Android app packs | All of the above | `mobile-packs` branch |

Data that updates on a schedule lives on its own branch, so updates don't trigger a deploy or grow the deployed app. The site reads those branches through `raw.githubusercontent.com` and keeps what it reads in `cache/`, which is safe to delete. When a source is slow or down, pages keep showing the copy in `cache/`, and the site asks again two minutes later. Usage stats without a copy here yet, from a past format or an older month, show a message with a Try again button at the same address.

### Monthly update

```bash
python scripts/update_all_data.py
```

This downloads the latest Showdown reference data and the month's Smogon stats, splits them into per-Pokémon files, adds the month to the usage trends, and builds and publishes the Android app's packs for the month. Use `--no-publish` to build the packs without publishing them, or `--no-packs` to skip them. Then commit the new month's `stats/` and deploy.

It can be run again at any time. Before Smogon has the new month it says so and leaves the trends alone, and a second run in the same month changes only what Smogon changed. A trend file already holds the months before, so only the new one is added. Smogon is asked for earlier months only for a new format, or for the months a format was away. If it doesn't answer, those trends stay as they were and the packs are not built until a later run finishes them. To update the trends alone, from the newest month in `stats/`:

```bash
python scripts/update_all_data.py --only-trends
```

### Official tournaments

```bash
python scripts/scrape_tournaments.py                  # scrape new VGC events
python scripts/scrape_tournaments.py --pairings       # refetch pairings and records
python scripts/scrape_tournaments.py --missing-teams  # retry team lists that failed
python scripts/scrape_tournaments.py --reaggregate    # rebuild saved events without scraping
```

New events are tagged with `CURRENT_VGC_FORMAT` from `app.py`. Use `--format <code>` to tag them with a different regulation.

### Scheduled workflows

These run from `main` only.

| Workflow | Schedule | Publishes |
| --- | --- | --- |
| `update-limitless.yml` | Every 2 hours | Limitless events and app packs to `limitless-data` |
| `update-teams.yml` | Every 6 hours | VGCPastes teams, pastes and app packs to `teams-data` |
| `update-replay-stats.yml` | 4 times a day | Replay lists, search databases, team rankings and app replay files to `replay-data` |
| `update-champions-packs.yml` | Hourly check | Champions app packs to `mobile-packs` |
| `update-tournament-packs.yml` | Commits to `stats/tournaments/` | Official tournament app packs to `mobile-packs` |
| `update-past-formats.yml` | Daily in the first week of the month | Formats that are over, in their last busy month, to `past-formats` |
| `update-builder-rules.yml` | Daily | Champions teambuilder rules, which the site also takes new moves and Pokémon from, to `mobile-packs` |

Repository secrets: `SCRAPER_TOKEN` (read access to the replay scraper repository, required by `update-replay-stats.yml`) and `LIMITLESS_API_KEY` (optional).

### Past formats

The usage page lists formats that are over by name and opens each on its last busy month: the last month with at least 10% of the battles of its best one. That month is prepared in advance, as the same compact packs the Android app reads, so the site doesn't download and parse Smogon's full files. Other months of a past format are still read from Smogon when someone picks them. Smogon has changed the shape of its files twice since 2014. `munchstats/old_months.py` brings the older ones to today's shape, for the packs and for the months read from Smogon.

`update-past-formats.yml` prepares them. To build them on your computer, straight into the site's `cache/`:

```bash
python scripts/build_past_formats.py                                  # all, or what is missing
python scripts/build_past_formats.py --formats gen9vgc2023regulatione  # only these
```

`stats/past_formats.json` holds the names of formats Showdown has removed, and the formats left out because Showdown dealt the teams at random. The rules for what counts as past are in `munchstats/past_formats.py`. Raise `VERSION` there when the packs should be made again.

### Replay search database

Replay and team searches on `/replays/` run on SQLite, through Python's built-in `sqlite3` module, so there is no database server to set up. Each format has its own file, `replays-<format>.sqlite`, holding its replay list and team rankings. `update-replay-stats.yml` builds these from the scraped JSON and publishes them to `replay-data`, compressed with xz. The site downloads a format's file when it is first needed, keeps it in `cache/` and opens it read-only.

The database only narrows a search to the records that could match. `app.py` then applies the filters itself, so results are the same as reading the full JSON list. The site still reads the JSON for any format without a usable database.

To build the databases from replay JSONs in `stats/replays/`:

```bash
python scripts/build_replay_db.py --src stats/replays
```

Set `REPLAY_DATA_URL` to an empty value to have the site use them. The tables and queries are in `munchstats/replay_db.py`. Raise `SCHEMA_VERSION` there when changing the tables: the site ignores files built with a different version and reads the JSON instead.

## Project layout

```
app.py              Flask app: routes and page rendering
munchstats/         Modules used by the app
scripts/            Data jobs, run from the repository root as python scripts/<name>.py
templates/          Jinja templates
static/             JavaScript, CSS, images and vendored libraries
stats/              Usage, tournament and reference data
translations/       Spanish translation catalog
.github/workflows/  Scheduled data updates
```

## Translations

Spanish strings live in `translations/es/LC_MESSAGES/messages.po`. After changing any text on the site:

```bash
pybabel extract -F babel.cfg -o translations/messages.pot .
pybabel update -N -i translations/messages.pot -d translations
# translate the new entries in messages.po
pybabel compile -d translations
```

- Commit the compiled `messages.mo`. The server does not compile translations.
- Write a literal `%` as `%%` in translated strings.
- Text written by the scripts goes through `t()` or `msT()`. Add each string to `JS_UI_STRINGS` in `app.py`, wrapped in `N_()`, or it stays in English. Text that only Draft Scout or the Spread Solver shows goes in `DRAFT_UI_STRINGS` or `SOLVER_UI_STRINGS` instead.
- Pokémon, move, item and ability names stay in English.

## Development notes

- Most pages extend `templates/base.html`. `about.html`, `privacy.html`, `watch.html` and the error pages are standalone.
- Link static files with `asset_url('file.js')`, not `url_for('static', ...)`. It adds a hash of the file's contents, so browsers can cache files for a year and still get changes right away.
- Third-party libraries are kept in `static/vendor/`. Nothing is loaded from a CDN.
- When a page needs newer data from another site, fetch it through `refresh()` in `munchstats/upstream.py`. It limits how long a visitor waits, so a slow source can't hold all 8 threads.
- Names from other sites (players, items, moves) can contain HTML. Escape them in scripts with the `esc()` or `escapeAttr()` already in the file, and use `jsArg()` inside an `onclick`.
- `CLOUDFLARE_NETWORKS` in `app.py` lists Cloudflare's addresses, and the contact form limit depends on it. If [Cloudflare's list](https://www.cloudflare.com/ips/) changes, update it.
- Unknown paths return 200 through the `/<format_code>/` route, so check page content rather than status codes when testing.

## Android app API

The [Android app](https://play.google.com/store/apps/details?id=com.munchstats.app) uses versioned endpoints under `/api/v1/`. The routes are in `app.py`, and the responses are built in `munchstats/mobile_api.py`. Installed copies of the app depend on these, so changes need to stay backward compatible.

| Endpoint | Returns |
| --- | --- |
| `/api/v1/meta` | Months, formats and rating cutoffs |
| `/api/v1/sync/manifest?month=` | A revision for each dataset |
| `/api/v1/pack/manifest?month=` | The offline packs available and where to download them |
| `/api/v1/pack/indexes?month=` | Every dataset's species list in one response |
| `/api/v1/index/<format>/<rating>/?month=` | One dataset's species list |
| `/api/v1/pokemon/<format>/<rating>/<name>?month=` | One Pokémon. `?graph=1` adds stat distributions. |
| `/api/v1/pack/<format>/<rating>/?month=` | A full dataset, used in local development |
| `/api/v1/champions/<format>/` | Champions species list |
| `/api/v1/champions/<format>/<name>` | One Champions Pokémon |

- Revisions are computed from the data, not file timestamps, so a redeploy doesn't make every installed app download everything again.
- Only months stored on the server are served, and Pokémon names must match exactly. Anything else returns 404.
- Responses include ETags and answer `If-None-Match` with 304.
- Offline packs are built by `scripts/build_packs.py` and downloaded from the `mobile-packs` branch, not from the site.

## Deployment

MunchStats runs on Heroku using the `Procfile`: one Gunicorn worker with 8 threads, sized for a 512 MB dyno and restarted periodically to limit memory growth. `.profile` sets `MALLOC_ARENA_MAX=2` for the same reason. `cache/` is rebuilt as needed and does not need to persist.

## Credits

- Usage statistics: [Smogon](https://www.smogon.com/stats/)
- Pokémon data, sprites and replays: [Pokémon Showdown](https://pokemonshowdown.com/)
- Damage calculations: [@smogon/calc](https://github.com/smogon/damage-calc)
- Official tournament results: [RK9](https://rk9.gg/)
- Online tournament results: [Limitless](https://play.limitlesstcg.com/)
- Teams: [VGCPastes](https://twitter.com/VGCPastes) and [Pokepaste](https://pokepast.es/)
- Mystery Dungeon sprites in the app's replay player: [PMD Sprite Collab](https://sprites.pmdcollab.org/), CC BY-NC 4.0

MunchStats is not affiliated with Pokémon, Nintendo, GAME FREAK, Creatures Inc. or The Pokémon Company. Pokémon and all respective names are trademark and © of Nintendo.

## Contributing

Issues and pull requests are welcome. Problems on the live site can also be reported through the [contact form](https://munchstats.com/contact/).

## License

Copyright © 2023-2026 Joshua Diaz

MunchStats is licensed under the [GNU Affero General Public License v3.0](LICENSE). You may use, modify and share it. If you distribute it, or run a modified version as a website, you must make your source code available under the same license.

The license covers the MunchStats code only:

- Data in `stats/` and on the data branches comes from the sources listed under [Credits](#credits) and keeps their terms.
- Third-party files in `static/vendor/` and `static/replay_assets/` keep their own licenses.
- The MunchStats name and icon are not covered.

To use the code under different terms, get in touch through the [contact form](https://munchstats.com/contact/).
