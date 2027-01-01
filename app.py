import difflib
import gzip
import hashlib
import ipaddress
import json
import math
import os
import re
import smtplib
import threading
import time
import unicodedata
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from email.message import EmailMessage
from collections import OrderedDict
from datetime import datetime
from functools import lru_cache

try:
    import lzma
except ImportError:  # a Python built without liblzma: the replay JSONs serve
    lzma = None

import ijson
import requests
from dotenv import load_dotenv
from flask import (
    Flask, Response, jsonify, redirect, render_template, request, send_file,
    url_for,
)
from babel.dates import format_date
from flask_babel import Babel, format_date, format_decimal, get_locale, gettext
import pyjson5

from munchstats import (
    battle_rules,
    champions_roster,
    draft_tools,
    insights,
    limitless_stats,
    mobile_api,
    og_card,
    old_months,
    past_formats,
    replay_db,
    upstream,
    vgcpastes,
)

load_dotenv()

app = Flask(__name__)

# The largest thing a visitor sends is a pasted team, 60,000 characters at most.
# A bigger body is refused before it is read: it used to be read and parsed
# first, which took about three times its size in memory.
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024


# How long a page may wait for another site is counted per page: see upstream.
@app.before_request
def _begin_visit():
    upstream.begin_visit()


@app.teardown_request
def _end_visit(_error):
    upstream.end_visit()


# i18n: UI chrome only -- Pokemon/move/item/ability names stay English.
LANGUAGES = ["en", "es"]


def _select_locale():
    lang = request.args.get("lang")
    if lang in LANGUAGES:
        return lang
    lang = request.cookies.get("lang")
    if lang in LANGUAGES:
        return lang
    return request.accept_languages.best_match(LANGUAGES, "en")


babel = Babel(app, locale_selector=_select_locale)

def N_(text):
    """Marks text for `pybabel extract` where it is not translated on the spot.
    Without the mark, the next `pybabel update` drops its translation."""
    return text


# Text the templates translate as _(variable), which extract cannot read:
# the data credits and the tournament list's headings.
N_("Team data from the VGCPastes Repository")
N_("Data from Limitless TCG")
N_("Regionals")
N_("Internationals")
N_("Specials")
N_("Worlds")

# Strings rendered by static JS (client-side HTML builders). Served to the
# page as window.I18N so JS can translate via msT(); English pages get an
# empty dict and msT() falls back to the key. So text a script passes to t()
# or msT() shows in English until it is listed here, each string in N_().
JS_UI_STRINGS = [
    # usage page sections (tools_2.3.js rebuilds the right panel on click)
    N_("Base Stats"), N_("Moves"), N_("Teammates"), N_("Items"),
    N_("Abilities"), N_("Natures"), N_("Tera Types"), N_("EV Spreads"),
    N_("Stat Point Spreads"), N_("Top EVs By Category"),
    N_("Top Points By Category"), N_("Export Pokemon"),
    N_("Checks and Counters"), N_("Usage Trend"), N_("Usage Rank Trend"),
    N_("Top Teams"), N_("Recent Replays"), N_("Copy Pokemon to Clipboard"),
    N_("Copy Team"), N_("Copy Team to Clipboard"), N_("Show"), N_("Hide"),
    N_("Show all"), N_("Export"), N_("Usage"), N_("Rank"), N_("Cumulative"),
    N_("Reverse Cumulative"), N_("Loading tournament data..."),
    N_("No tournament data found"), N_("Could not load tournament data"),
    N_("Loading replays..."), N_("No replays found"),
    N_("Could not load replays"),
    # usage page: the format lists
    N_("Current formats"), N_("Past formats"), N_("Loading past formats..."),
    N_("The past formats could not be loaded."), N_("No formats found."),
    N_("Other months"), N_("{n} battles"), N_("Last busy month, {n} battles"),
    N_("Jump to latest"), N_("Go to current formats"),
    # the notice for a click whose data did not load (load_error.js)
    N_("That did not load. Check your connection and try again."),
    N_("No stats could be found for that choice."),
    N_("This is taking longer than usual. Try again in a moment."),
    N_("That did not load because of a problem on the site. Try again in a moment."),
    N_("Try again"), N_("Close"),
    # damage calc
    N_("Outspeeds"), N_("Ties"), N_("Slower"), N_("of sets"), N_("More"),
    N_("Less"), N_("Guaranteed"),
    # damage calc team importer
    N_("team"), N_("Paste a team first."), N_("Importing…"),
    N_("Couldn't import that paste."), N_("Pokémon imported to"),
    N_("your side"), N_("the opponent"), N_("no data in this format."),
    N_("Clear imported team"),
    # teams page cards
    N_("View Team"), N_("Source"), N_("Report"), N_("Untitled Team"),
    N_("No EVs"), N_("Click to copy"), N_("Rental Code"), N_("Replica Code"),
    # teams page Limitless section
    N_("Loading tournament teams..."), N_("No matching tournament teams."),
    N_("No Limitless data for this format yet."), N_("matching teams"),
    N_("points"), N_("win rate"), N_("best"),
    # tournaments hub
    N_("Loading teams..."), N_("No teams found."), N_("Failed to load teams."),
    N_("Loading standings..."), N_("No standings available."),
    N_("Failed to load standings."), N_("No tournaments found."),
    N_("Largest Fields"), N_("Most Recent"), N_("Top Usage by Stage"),
    N_("Biggest Movers"), N_("players"), N_("Standings"), N_("Events"),
    N_("All Events"), N_("Day 1"), N_("Day 2"), N_("Top Cut"), N_("All Teams"),
    N_("Top 8"), N_("Top 16"), N_("Top 32"),
    N_("Most used Pokemon at each stage of the tournament. Δ is the change in usage share (percentage points) from the previous stage. Click a Pokemon for its full stats."),
    N_("Largest changes in usage share between stages: a quick read on what worked and what didn't."),
    # tooltips injected by JS
    N_("High-rated replays where this Pokemon was used."),
    N_("Replays show base form only and may not reflect this specific form."),
    # usage page: info card, graph, export
    N_("Rating"), N_("Reverse"), N_("Stats Graph (Beta)"), N_("Copied!"),
    N_("View all tournaments"), N_("View all replays"), N_("Replay"),
    N_("Replay Viewer"), N_("Game"),
    N_("Click on Moves, Items, EV Spreads and Abilities to change the Export!"),
    N_("Click on Moves, Items, Stat Point Spreads and Abilities to change the Export!"),
    # replay searcher results and team rankings (replay_search.js)
    N_("Games"), N_("W"), N_("L"), N_("Player"), N_("Opponent"), N_("Result"),
    N_("Record"), N_("Win Rate"), N_("Avg Rating"), N_("Max Rating"),
    N_("Battles"), N_("Pokemon not recognized: {names}"),
    # tournaments hub: counts and labels beside a number
    N_("teams"), N_("tournament"), N_("tournaments"), N_("online tournaments"),
    N_("last {n} days"), N_("more"), N_("pts"), N_("WR"), N_("Show {n} more"),
    N_("Showing the top {shown} of {total} teams."), N_("Teams with"),
    N_("Tera"), N_("Nature"), N_("Ability"), N_("Item"), N_("Pokemon"),
    N_("From"), N_("To"),
    N_("No stage data is available for this tournament yet."),
    # teams page: viewer, counts and button states
    N_("Champion"), N_("Runner Up"), N_("No item"), N_("{name} Teams"),
    N_("Showing {shown} of {total} teams"), N_("Loading sets..."),
    N_("Could not load the sets. Try the Pokepaste link instead."),
    N_("The sets for this team have no EV spreads"), N_("No Matching Teams"),
    N_("Show Random Team"), N_("Error: Try Again"),
    # damage calc: panels
    N_("Speed tie"), N_("Avg"), N_("Average"), N_("None"),
    N_("Average Opponent"), N_("Custom"), N_("Custom Spread"),
    N_("No spread data"), N_("Usage-weighted average"),
    N_("Neutral spread (no usage data)"),
    N_("Set the opponent's nature, EVs and IVs by hand."),
    N_("This Pokémon has no spreads on ladder at this rating, so it defaults to 0 EVs and a neutral nature. Pick Custom to set its spread yourself."),
    N_("Set the opponent's EVs and DVs by hand."),
    N_("This Pokémon has no spreads on ladder at this rating, so it defaults to full EVs and DVs. Pick Custom to set its spread yourself."),
    N_("Stats are averaged across all spreads this Pokémon runs on ladder, weighted by usage. Damage is calculated against every individual spread."),
    N_("Stats are averaged across the {nature} spreads this Pokémon runs on ladder, weighted by usage, because the team sheet has no EVs. Damage is calculated against every one of those spreads."),
    N_("Load a Pokémon first"), N_("Load a Pokémon to see moves"),
    N_("Load an opponent to see moves"), N_("No moves"), N_("Phy"), N_("Spc"),
    N_("Status"), N_("Crit"),
    # damage calc: results
    N_("Select both a Pokémon and an opponent to see results."),
    N_("Click a move from either side to see the damage breakdown."),
    N_("{name}'s {move}"), N_("{name} is immune"), N_("Immune"),
    N_("The damage engine did not load. Reload the page to try again."),
    N_("No effect"), N_("No data."), N_("Fixed damage"), N_("Power varies"), N_("Full EVs"), N_("No damage range"),
    N_("No spread distribution available."),
    N_("{move} is a status move, so there is no damage to calculate."),
    N_("{move} does not have supported damage data, so there is no damage to calculate."),
    N_("{move} returns the damage its user has just taken, so it depends on the attack it answers."),
    N_("{move} brings the target down to its user's HP, so it depends on how much HP both have left."),
    N_("{move} hits once for each healthy team member, so it depends on the whole team."),
    N_("{move} depends on how many times its user has used Stockpile."),
    N_("{move} fails without an item it can use."),
    N_("{n}% accuracy"),
    N_("Guaranteed {ko}"), N_("Try the {rating}+ rating."),
    N_("No usage data for {name} at {rating}+. Showing base stats only."),
    N_("Loading usage data…"),
    N_("No damage calc data found for that format and rating."),
    N_("Spread ×0.75"), N_("Spread ×0.5"), N_("Opp"), N_("opp"), N_("blocked"), N_("custom"), N_("Protected"),
    N_("Uses Def as Atk"), N_("Uses target's Atk"), N_("Targets Def"),
    N_("Sun"), N_("Rain"), N_("Burned"),
    N_("effective"), N_("guaranteed"), N_("avg {n} chance"), N_("Cannot 3HKO"),
    N_("OHKO range"), N_("2HKO range"), N_("3HKO range"), N_("Survives"),
    N_("Sets where at least one damage roll can knock out in a single hit."),
    N_("Sets that require two hits to knock out."),
    N_("Sets that require three hits to knock out."),
    N_("Sets that survive three or more hits."), N_("Weighted overall:"),
    N_("across all usage sets"), N_("weighted across usage sets"),
    N_("KO chance averaged across all opponent spreads, weighted by how often each spread is used on ladder."),
    N_("Damage range and KO chance calculated against every spread your opponent runs, weighted by popularity."),
    N_("Copy"), N_("Copied"),
]


def _js_texts(strings):
    """Translations for the page's scripts, which write the English themselves."""
    if str(get_locale()) == "en":
        return {}
    return {s: gettext(s) for s in strings}


# What only one of the two tools shows, sent with the page of that tool.
DRAFT_UI_STRINGS = [
    N_("Not in this format's dex, removed:"), N_("{n} Speed"), N_("Usage stats for"),
    N_("The roster is full"), N_("Left out:"), N_("Remove"), N_("Nothing added yet."),
    N_("Pokémon"), N_("ability"), N_("moves"), N_("abilities"),
    N_("Load a saved comparison…"), N_("No saved comparisons yet"),
    N_("Auto-saving to"), N_("Stop"), N_("Saved in this browser"), N_("Hide advanced"),
    N_("Show advanced"), N_("Priority"), N_("moves from the presets above"),
    N_("Pick a preset above, or type a move name."), N_("no usage data"),
    N_("No matches:"), N_("Nobody has:"), N_("Movepool follows "),
    N_(". Megas have no learnset of their own."), N_("SP"), N_("EVs"),
    N_("Speed tie at "),
    N_("This investment buys no extra Speed benchmark against this roster."),
    N_("+Speed nature"), N_("−Speed nature"), N_("neutral nature"), N_("stat points"),
    N_("Speed EVs"), N_("Add some opponents to compare against."),
    N_("Speed is not the lever here."),
    N_("Even at maximum investment this outspeeds nothing on their roster. Spend the points elsewhere."),
    N_("Beats"), N_("benchmarks with no investment at all."), N_("Stop at"),
    N_("that beats"), N_("benchmarks"),
    N_("The remaining {n} to {max} buy nothing against this roster."),
    N_("Max investment is genuinely needed here."), N_("TIE"), N_("base"), N_("max"),
    N_("Speed"), N_("Newly beats"), N_("Never outspeeds:"), N_("at any investment."),
    N_("with a −Speed nature you can take up to"),
    N_("with 0 IVs and a −Speed nature you can take up to"), N_("Trick Room:"),
    N_("and still move under"), N_("no"), N_("as Mega"), N_("pre-Mega"),
    N_("Nothing on their roster is outsped under any option shown."), N_("run"),
    N_("outspeeds their whole roster"), N_("outspeeds"), N_("of"), N_("spreads"),
    N_("spare"), N_("Outspeeds {names}"), N_("Does not outspeed {names}"),
    N_("Mega + pre-Mega both costed"), N_("Their Pokémon"), N_("Assumed spread"),
    N_("Neutral nature"), N_("mine"), N_("theirs"), N_("row hidden"), N_("rows hidden"),
    N_("hidden here only, still counted in the outspeed maths"), N_("Scarlet/Violet"),
    N_("National Dex"), N_("Champions"), N_("not in this format's dex; available in"),
    N_("not recognised"), N_("Mine"), N_("Add some Pokémon to either roster."),
    N_("Pick a preset (Speed Control, Fake Out, Priority) or type a move."),
    N_("Add Pokémon to both rosters to see what it takes to outspeed them."),
    N_("Add Pokémon to both rosters to see Speed breakpoints."),
    N_("Add Pokémon to either roster."), N_("Add a roster to get started."),
    N_("Could not load scouting data. Try again."), N_("All ratings"),
    N_("Could not save. This browser is blocking local storage."), N_("Saved"),
    N_("That paste is too long to add at once. Split it into smaller parts."),
    N_("No Pokémon found in that paste."), N_("Could not recognise:"),
    N_("Those names could not be looked up, so nothing was added. Try again."),
    # How a Pokémon gets a move.
    N_("TM"), N_("Lv"), N_("Egg"), N_("Event"), N_("Reminder"),
    # Labels of munchstats/draft_tools.py.
    N_("Speed Control"), N_("Speed-Dropping Attacks"), N_("Redirection"), N_("Screens"),
    N_("Screen / Field Removal"), N_("Protect Family"), N_("Disruption"),
    N_("Recovery"), N_("Weather"), N_("Terrain"), N_("Pivoting"), N_("Setup"),
    N_("Ally Support"), N_("Entry Hazards"), N_("Hazard Removal"), N_("Status Moves"),
    N_("Trapping"), N_("Priority Moves"), N_("Negative Priority"),
    N_("Intimidate & Attack Drops"), N_("Speed Abilities"),
    N_("Priority Abilities"), N_("Weather & Terrain Abilities"),
    N_("Damage Immunities"), N_("Ignores / Negates"),
    N_("uninvested"), N_("max neutral"), N_("max +nature"), N_("Paralysed"),
    N_("no modifiers"), N_("in rain"), N_("in sun"), N_("in sand"), N_("in snow"),
    N_("in Electric Terrain"), N_("once its item is gone"), N_("when statused"),
    N_("in sun / Booster Energy"), N_("in Electric Terrain / Booster Energy"),
    N_("for its first five turns"), N_("+1 in Grassy Terrain"),
]

SOLVER_UI_STRINGS = [
    N_("Team"), N_("No data for"), N_("moved before"), N_("Trick Room"),
    N_("normal order"),
    N_("The damage engine failed to load. Reload the page and try again."),
    N_("Loading Pokémon data…"), N_("Add at least one team first."),
    N_("Log at least one complete interaction: an attack with a damage figure, or a speed order."),
    N_("The damage engine could not calculate any of these attacks. Check the move and Pokémon names."),
    N_("Every spread is already filled in. Clear an EV box to solve for it."),
    N_("Pass"), N_("solving"), N_("Solving"),
    N_("Cross-checking every interaction against the final spreads…"), N_("Solved."),
    N_("interaction(s) were skipped. Fill in every field."),
    N_("interaction(s) still do not fit. See the consistency check."),
    N_("Solve failed:"), N_("no investment"), N_("No interactions"),
    N_("No spread fits"), N_("Contradicted"), N_("Pinned"), N_("Confident"),
    N_("Narrowed"),
    N_("Nothing in the log involves this Pokémon, so its EVs are still whatever usage says they are. Add an interaction it took part in."),
    N_("No spread can produce every number logged."),
    N_("Usually one of the interactions is missing context: a screen that was up, a crit, a spread move counted as single-target, the wrong item or ability, or a percentage read a little off. Loosen the tolerance on the tightest reading, or disable interactions one at a time to find the culprit."),
    N_("No spread for this Pokémon can produce every roll logged."),
    N_("The best available answer still fails"),
    N_("interaction(s), listed above. Either some context is missing from one of them (a screen, a crit, an item or ability, a spread move counted as single-target) or the reading is off. If you are confident in all of them, the set may use something the calculator has not been told about."),
    N_("nature unknown"), N_("spends"), N_("share"),
    N_("This spread is over the legal limit."),
    N_("The EVs you pinned by hand already exceed the budget. Clear one of the boxes and solve again."),
    N_("cannot be placed anywhere."),
    N_("Even with every unconstrained stat maxed, the solved stats leave more budget than there is room for, so one of the solved stats is too low. Check the interactions feeding this Pokémon."),
    N_("Every reading here is a percentage. Percentages cannot tell apart max HP values a few points apart, which is what usually leaves a case this wide. If you can get one exact HP number for this Pokémon (from a replay, or the damage figure in your own battle log), switch that interaction to Exact HP and give its max: it pins HP on its own and typically cuts the search by an order of magnitude."),
    N_("Not constrained by anything logged:"), N_("The solved stats leave"),
    N_("which can only be in that stat."),
    N_("to split between them, placed where usage and the nature say they most likely went."),
    N_("The solved stats already account for the whole budget, so these are empty."),
    N_("Log a hit that uses them to pin them down."),
    N_("The search space was too large to enumerate exhaustively, so the least likely values were dropped first. Add more interactions to narrow it properly."),
    N_("Candidate spreads"),
    N_("Ranked by fit and prior together, so the row at the top is the spread above. A common spread that fits decently can outrank a novel one that fits a little better. That is the Prior column earning its place."),
    N_("Spread"), N_("Share"), N_("Fit"), N_("Prior"), N_("Seen in"),
    N_("more spreads also fit; the share column already accounts for them."),
    N_("Per-stat confidence"), N_("given"),
    N_("the only stat left to hold the remaining budget"),
    N_("leftover budget, placed here as the likeliest home"),
    N_("unconstrained · nothing left to spend here"), N_("ladder"), N_("paste(s)"),
    N_("novel"), N_("vs"), N_("Interaction"), N_("Predicted"), N_("Observed"),
    N_("Rolls"), N_("What each interaction says"), N_("of"),
    N_("interactions cannot happen with these spreads."),
    N_("No legal combination reproduces them all, so either a logged interaction is missing context (a screen, a crit, an item or ability, a spread move counted as single-target) or a reading is off. Until that is settled the spreads below are the closest fit, not an answer."),
    N_("Every interaction fits, but"),
    N_("of them need a roll at the very edge of the range. One more observation would firm this up."),
    N_("Every interaction logged is reproducible with the spreads below."),
    N_("Consistency check"), N_("every interaction re-run against the final spreads"),
    N_("unexplained"), N_("all explained"), N_("Copy paste"),
    N_("No Pokémon on this team yet."), N_("Pokémon"), N_("Stats"), N_("Based on"),
    N_("unknown"), N_("no data loaded for this Pokémon"), N_("interaction(s)"),
    N_("usage only"), N_("teamsheet only"), N_("Showdown paste"),
    N_("solved from interactions"), N_("you gave it"),
    N_("inferred from usage / teamsheet"), N_("Sets rebuilt from the last solve."),
    N_("Sets built from usage and the teamsheets. Log interactions and solve to pin them down."),
    N_("No teams yet. Add one and paste a teamsheet. Open Team Sheets from the stream work fine, EVs and all missing."),
    N_("Team name"), N_("optional"), N_("Delete team"),
    N_("Paste a Showdown export or a pokepast.es link, then Import."),
    N_("Import teamsheet"), N_("Clear roster"), N_("or add one Pokémon by name"),
    N_("Add"), N_("Nothing imported yet."), N_("loading…"), N_("Remove"), N_("none"),
    N_("(unknown)"), N_("(none)"), N_("blank = solve for it"),
    N_("fully known, used as a reference"), N_("Paste something first."),
    N_("Import failed."), N_("No Pokémon found in that paste."), N_("imported."),
    N_("Looking up…"), N_("added."), N_("No Pokémon found for"), N_("incomplete"),
    N_("crit"), N_("Expand"), N_("Collapse"), N_("Pick…"), N_("Move…"),
    N_("No interactions logged. Add the first attack you remember. Even a rough percentage narrows things down."),
    N_("HP before"), N_("HP after"), N_("Max HP (opt)"), N_("Fainted"), N_("Min %"),
    N_("Max %"), N_("HP before %"), N_("HP after %"), N_("± tol %"), N_("Damage"),
    N_("Ignore"),
    N_("Leave the interaction logged but out of the solve. Useful for finding a contradictory reading."),
    N_("Attack"), N_("Attacker"), N_("Move"), N_("or type"), N_("any move"),
    N_("Defender"), N_("Read as"), N_("HP %"), N_("Exact HP"), N_("% range"),
    N_("Context"), N_("Critical hit"), N_("Helping Hand"), N_("Reflect"),
    N_("Light Screen"), N_("Aurora Veil"), N_("Friend Guard"), N_("Attacker Tera'd"),
    N_("Defender Tera'd"), N_("Field"), N_("Weather"), N_("Terrain"), N_("Spread hit"),
    N_("As on sheet"), N_("Only one target"), N_("Atk stage"), N_("SpA stage"),
    N_("Def stage"), N_("SpD stage"), N_("More: items, abilities, status, multi-hit"),
    N_("Item override"), N_("Ability override"), N_("Multi-hit hits"),
    N_("BP override"), N_("Singles"), N_("Turns off the doubles spread reduction."),
    N_("An ally or the opposing partner had it. The attacker's or defender's own is picked up automatically."),
    N_("Flips an active aura from a 1.33x boost to a 0.75x cut."), N_("Note"),
    N_("Turn / context"), N_("as on sheet"), N_("Tailwind"), N_("Paralysed"),
    N_("Stage"), N_("Modifier"), N_("Speed"), N_("Order"), N_("Moved first"),
    N_("Moved second"), N_("Could have been a speed tie"),
    N_("Allows equal Speed, scored as the coin flip it is."), N_("First"), N_("Second"),
    N_("All ratings"),
    N_("There are no stats for the format of this case, so it opened in the one shown here."),
    N_("The stats for the format of this case could not be loaded. Reload the page to try again."),
    N_("Format changed. Reloading Pokémon data…"),
    N_("Clear every team and interaction on this page?"), N_("Not a solver case file."),
    N_("Case loaded."), N_("Delete this team and every interaction that uses it?"),
    N_("No move found for"),
    # Weather and status.
    N_("Poisoned"), N_("Badly Poisoned"), N_("Paralyzed"), N_("Asleep"), N_("Frozen"),
    N_("Sand"), N_("Snow"), N_("Hail"), N_("Harsh Sunshine"), N_("Heavy Rain"),
    N_("Strong Winds"),
]


@app.context_processor
def _inject_locale():
    return {"current_lang": str(get_locale()), "languages": LANGUAGES,
            "js_i18n": _js_texts(JS_UI_STRINGS)}


# ─── Static asset cache busting ──────────────────────────────────────────
# Templates call asset_url('tools_2.3.js') rather than url_for('static', ...)
# with a hand-written ?v=N. The version is a content hash, so editing a file
# changes its URL by itself and "forgot to bump the number" stops being a way
# to ship stale JS to returning visitors. (It had already drifted: style.css
# was ?v=9 in base.html and ?v=4 in the standalone pages.)
#
# Hashed once per process. In debug the hash is recomputed every request so
# local edits show up on reload without restarting.

_ASSET_HASHES = {}


def asset_url(filename):
    """URL for a static file, cache-busted by a hash of its contents."""
    version = None if app.debug else _ASSET_HASHES.get(filename)
    if version is None:
        path = os.path.join(app.static_folder, filename)
        try:
            digest = hashlib.sha256()
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(65536), b""):
                    digest.update(chunk)
            version = digest.hexdigest()[:10]
        except OSError:
            # Missing file: fall back to an unversioned URL rather than 500,
            # but make the typo obvious in the logs.
            app.logger.warning("asset_url: no such static file %r", filename)
            return url_for("static", filename=filename)
        if not app.debug:
            _ASSET_HASHES[filename] = version
    return url_for("static", filename=filename, v=version)


app.jinja_env.globals["asset_url"] = asset_url


@app.template_filter("month_label")
def month_label(month):
    """"2026-11" -> "Nov 2026", in the visitor's language."""
    try:
        return format_date(datetime.strptime(month, "%Y-%m"), "MMM yyyy")
    except ValueError:
        return month


@app.template_filter("count_label")
def count_label(number):
    """479956 -> "479,956", or as the visitor's language writes it."""
    return format_decimal(number)


@app.after_request
def _cache_hashed_assets(resp):
    # A hashed URL names exactly one version of a file, so it is safe to cache
    # indefinitely -- any change ships under a different URL. Static requests
    # without ?v= (replay_assets, anything fetched by hand) keep the defaults.
    if request.endpoint == "static" and request.args.get("v"):
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


# Directory and global data definitions
DATA_DIRECTORY = "stats"
os.makedirs(DATA_DIRECTORY, exist_ok=True)

DEFAULT_META = "gen9championsvgc2026regmcbo3"
app.jinja_env.globals["default_format"] = DEFAULT_META

# The regulation currently being played in-game and at events. Smogon's
# ladder stats land a month behind, so DEFAULT_META (the newest format with
# usage data) trails this for the first month of a new reg.
CURRENT_VGC_FORMAT = "gen9championsvgc2026regmd"

# What "/" shows. The in-game Champions Doubles ladder plays the current
# regulation from day one, so it is the only current-reg usage data there is
# until Smogon publishes the month. Point this back at CURRENT_VGC_FORMAT
# once the new reg's ladder stats land (Reg M-D: 2027-01-01).
LANDING_FORMAT = "gen9championsvgc2026regmd"

SMOGON_STATS_URL = "https://www.smogon.com/stats/"

# Global dictionaries for loaded data
formatDisplayNames = {}
availableFormats = []
spriteIndex = {}
itemDetails = {}
abilityDetails = {}
moveDetails = {}
championsMoveDetails = {}
championsAbilityDetails = {}
pokedexEntries = {}

STAT_KEYS = ["hp", "atk", "def", "spa", "spd", "spe"]

# Replay/Teams integration
REPLAY_DATA_DIR = os.path.join(DATA_DIRECTORY, "replays")
os.makedirs(REPLAY_DATA_DIR, exist_ok=True)

REPLAY_FORMATS = [
    "gen9championsvgc2026regmd",
    "gen9championsvgc2026regmdbo3",
    "gen9championsvgc2026regmc",
    "gen9championsvgc2026regmcbo3",
    "gen9championsvgc2026regmb",
    "gen9championsvgc2026regmbbo3",
    "gen9championsou",
    "gen9championsbssregmd",
    "gen9championsbssregmc",
    "gen9championsbssregmb",
    "gen9vgc2026regibo3",
    "gen9vgc2026regi",
    "gen9nationaldex",
    "gen9ou",
    "gen9nationaldexubers",
    "gen9anythinggoes",
    "gen9doublesou",
    "gen9ubers",
    "gen9nationaldexdoubles"
]

# Replay JSONs are regenerated every ~6h by the update-replay-stats workflow
# and published to the repo's replay-data branch (not main, so no Heroku
# redeploy). They are stored there gzipped — the raw JSONs run past GitHub's
# 100MB file limit — and fetched from raw.githubusercontent.com on demand,
# then cached on disk decompressed with ETag revalidation. Beside them is each
# format's search database (replay_db.py), xz-compressed, which the searcher
# reads in preference to the JSONs. Set REPLAY_DATA_URL="" to skip fetching
# and serve the local (uncompressed) stats/replays/ copies directly (dev).
REPLAY_DATA_URL = os.environ.get(
    "REPLAY_DATA_URL",
    "https://raw.githubusercontent.com/PizzaTimeJoshua/munchstats/replay-data/stats/replays/",
)
# The app's offline detail packs are published to the mobile-packs branch and
# fetched by the app straight from raw.githubusercontent.com -- the same
# arrangement as replay data above, and for the same two reasons: a data branch
# does not trigger a Heroku redeploy, and tens of megabytes per install has no
# business crossing a 512 MB dyno that is also serving the website. The API only
# hands out the manifest, which names this base; /api/v1/pack/<fmt>/<rating>/
# stays as a local fallback for development, where nothing is published yet.
# Set PACK_BASE_URL="" to force the app through the API instead.
PACK_BASE_URL = os.environ.get(
    "PACK_BASE_URL",
    "https://raw.githubusercontent.com/PizzaTimeJoshua/munchstats/mobile-packs/stats/",
)

REPLAY_CACHE_DIR = os.path.join("cache", "replays")
os.makedirs(REPLAY_CACHE_DIR, exist_ok=True)
REPLAY_CACHE_TTL = 30 * 60

REPLAY_DOWNLOAD_SECONDS = 120  # a download slower than this is given up


_REPLAY_DECOMPRESS_ERRORS = (zlib.error,) + ((lzma.LZMAError,) if lzma else ())


def _replay_decompressor(compression):
    if compression == "xz":
        return lzma.LZMADecompressor()
    # wbits=31 selects a gzip wrapper.
    return zlib.decompressobj(31)


class ReplayDataUnreachable(Exception):
    """There is no copy of a replay file here and GitHub has not given one.
    `pending` if the download is still running, so trying again soon helps."""

    def __init__(self, filename, pending):
        super().__init__(filename)
        self.pending = pending


def _replay_recently_checked(marker):
    return (
        os.path.exists(marker)
        and time.time() - os.path.getmtime(marker) < REPLAY_CACHE_TTL
    )


def get_replay_data_file(filename, compression="gz"):
    """Return a local path to the freshest available copy of a replay data
    file, or None if none is published. Checks the remote at most once per
    REPLAY_CACHE_TTL; a stored ETag turns unchanged re-checks into cheap 304s.
    Falls back to a stale cached copy, then to the snapshot bundled in the
    deploy at stats/replays/, and raises ReplayDataUnreachable when there is
    nothing to fall back to. `compression` is how the branch stores it: "gz"
    for the JSONs, "xz" for the search databases."""
    bundled = os.path.join(REPLAY_DATA_DIR, filename)
    if not REPLAY_DATA_URL:
        return bundled if os.path.exists(bundled) else None

    cached = os.path.join(REPLAY_CACHE_DIR, filename)
    # Sidecar's content is the last ETag; its mtime is the last remote check.
    marker = cached + ".etag"
    finished = True
    if not _replay_recently_checked(marker):
        finished = upstream.refresh(
            ("replays", filename),
            lambda: _fetch_replay_data_file(filename, compression, cached, marker),
            have_copy=os.path.exists(cached),
        )
    if os.path.exists(cached):
        return cached
    if os.path.exists(bundled):
        return bundled
    if _replay_recently_checked(marker):
        return None  # the answer was a 404: nothing is published
    raise ReplayDataUnreachable(filename, pending=not finished)


def _fetch_replay_data_file(filename, compression, cached, marker):
    """Bring the cached copy up to date. True if GitHub answered."""
    if _replay_recently_checked(marker):
        return True  # another visitor's refresh finished just before this one
    etag = ""
    if os.path.exists(marker) and os.path.exists(cached):
        with open(marker, "r", encoding="utf-8") as f:
            etag = f.read().strip()
    headers = {"If-None-Match": etag} if etag else {}
    status = None
    tmp = cached + ".tmp"
    try:
        with requests.get(
            REPLAY_DATA_URL + filename + "." + compression,
            headers=headers,
            stream=True,
            timeout=(5, 15),
        ) as resp:
            status = resp.status_code
            if status == 200:
                # Inflating chunk by chunk keeps peak memory at one
                # chunk rather than the whole file, which matters on a
                # 512MB dyno.
                dec = _replay_decompressor(compression)
                give_up = time.monotonic() + REPLAY_DOWNLOAD_SECONDS
                with open(tmp, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=1 << 20):
                        f.write(dec.decompress(chunk))
                        if time.monotonic() > give_up:
                            raise requests.Timeout("download too slow")
                    if compression == "gz":
                        f.write(dec.flush())
                if not dec.eof:
                    raise zlib.error("truncated %s stream" % compression)
                os.replace(tmp, cached)
                with open(marker, "w", encoding="utf-8") as f:
                    f.write(resp.headers.get("ETag", ""))
            elif status == 404 and compression == "xz":
                # This format's database was not built this time. The JSON list
                # beside it is published either way and is newer than the
                # database we hold, so go back to reading that.
                if os.path.exists(cached):
                    os.remove(cached)
    except (requests.RequestException, OSError) + _REPLAY_DECOMPRESS_ERRORS:
        # A failure partway through a 200 leaves status at 200 on purpose,
        # so the TTL window below still resets: back off and serve the
        # stale copy instead of re-downloading tens of MB every request.
        try:
            os.remove(tmp)
        except OSError:
            pass
        if status == 200 and not os.path.exists(cached):
            return False  # nothing to serve meanwhile, so try again sooner
    if status not in (200, 304, 404):
        return False
    # Got a definitive answer: start a fresh TTL window.
    with open(marker, "a", encoding="utf-8"):
        pass
    os.utime(marker, None)
    return True


def normalize_format(fmt):
    """Strip bo3 suffix for format comparison."""
    return fmt[:-3] if fmt.endswith("bo3") else fmt


def tournament_format_matches(tournament_format, page_format):
    """Check if a tournament's format matches the page's current format."""
    return normalize_format(tournament_format) == normalize_format(page_format)


# Megas whose name without the "-Mega" is not the name of what they evolve from.
_MEGA_BASE_NAMES = {
    "Floette-Mega": "Floette-Eternal",
    "Meowstic-M-Mega": "Meowstic",
    "Tatsugiri-Curly-Mega": "Tatsugiri",
}


def get_base_pokemon_name(name):
    """Strip Mega/Primal suffixes to get the base Pokemon name for tournament/replay lookup."""
    return _MEGA_BASE_NAMES.get(name) or re.sub(r"-(Mega|Primal)(-[A-Z])?$", "", name)


# Built after data load — maps "Charizard-Mega-X" -> "Charizardite X", etc.
_mega_required_items = {}


def build_mega_item_lookup():
    """Build reverse lookup from mega Pokemon name to required held item."""
    global _mega_required_items
    for _key, item in itemDetails.items():
        mega_map = item.get("megaStone")
        if mega_map and isinstance(mega_map, dict):
            for _base, mega_name in mega_map.items():
                _mega_required_items[mega_name.lower()] = item.get("name", "")
        if item.get("isPrimalOrb"):
            users = item.get("itemUser", [])
            for user in users:
                primal_name = user + "-Primal"
                _mega_required_items[primal_name.lower()] = item.get("name", "")


def load_data_file(filepath, mode="r", encoding="utf8"):
    """Load and return data from a JSON/JSON5 file if it exists."""
    if os.path.exists(filepath):
        try:
            with open(filepath, mode, encoding=encoding) as file:
                content = file.read()
        except OSError:
            # exists() can say yes where open() still fails. The live example is
            # "Type: Null": on Windows the colon makes the path an NTFS
            # alternate data stream, so the checkout has a file called "Type"
            # and no readable "Type: Null.json". Treating that as absent gives a
            # 404 for the species instead of a 500 for the page.
            return None
        try:
            return json.loads(content)
        except (json.JSONDecodeError, ValueError):
            return pyjson5.loads(content)
    return None


def build_data_path(filename):
    """Construct a path relative to the data directory."""
    return os.path.join(DATA_DIRECTORY, filename)


def get_local_months():
    """Return sorted list of locally available month strings."""
    return sorted(
        d for d in os.listdir(DATA_DIRECTORY)
        if os.path.isdir(os.path.join(DATA_DIRECTORY, d)) and re.match(r"\d{4}-\d{2}$", d)
    )


# Smogon's list of months. It used to be read once for the life of the process,
# so when that one try failed, older months were gone until the next restart.
SMOGON_MONTHS_TTL = 6 * 3600
_smogon_months = {"read_at": None, "months": []}


def get_smogon_months(needed=False):
    """Sorted list of the months Smogon has, or [] until it has been reached.

    `needed` is for a page that cannot do anything without it; any other page
    waits only briefly and shows the local months alone."""
    read_at = _smogon_months["read_at"]
    if read_at is None or time.time() - read_at > SMOGON_MONTHS_TTL:
        upstream.refresh(
            "months", _fetch_smogon_months,
            have_copy=bool(_smogon_months["months"]) or not needed,
            source=upstream.SMOGON,
        )
    return _smogon_months["months"]


def _fetch_smogon_months():
    from bs4 import BeautifulSoup as BS
    resp = requests.get(SMOGON_STATS_URL, timeout=10)
    if resp.status_code != 200:
        return False
    soup = BS(resp.text, "html.parser")
    months = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip("/")
        # Match base months like 2024-06 (not DLC/H suffixes)
        if re.match(r"\d{4}-\d{2}$", href):
            months.add(href)
        # Also include DLC/H variants mapped to their base month
        elif re.match(r"\d{4}-\d{2}-(DLC[12]|H[12])$", href):
            months.add(href[:7])
    if not months:
        return False
    _smogon_months.update(read_at=time.time(), months=sorted(months))
    return True


def get_available_months():
    """Return sorted list of all available months (local + Smogon remote)."""
    local = set(get_local_months())
    remote = set(get_smogon_months())
    return sorted(local | remote | set(past_formats.months()))


def get_latest_month():
    """Return the latest available month string."""
    local = get_local_months()
    if local:
        return local[-1]
    now = datetime.now()
    month = now.month - 1
    year = now.year
    if month == 0:
        month = 12
        year -= 1
    return f"{year}-{str(month).zfill(2)}"


def is_local_month(month):
    """Check if a month has locally split data. The month can come from the
    address bar, so it has to look like one: ".." is a folder too."""
    return mobile_api.is_month(month) and os.path.isdir(os.path.join(DATA_DIRECTORY, month))


def _month_path(month, *parts):
    """Path to something in a local month's folder, or None if a part, which
    can come from the address bar, would lead out of it."""
    if not all(mobile_api.safe_segment(part) for part in parts):
        return None
    return os.path.join(DATA_DIRECTORY, month, *parts)


# Cache max 2 entries (one format at two ratings): each parsed chaos dict is
# 17-40 MB, so a bigger cache risks the 512 MB dyno quota when crawlers walk
# old months. upstream.MAX_RUNNING keeps it to two downloads and parses at once
# for the same reason, and visitors who want the same file share one.
_remote_format_cache = OrderedDict()
_remote_format_cache_lock = threading.Lock()
REMOTE_FORMAT_CACHE_MAX = 2


class UsageStatsLate(Exception):
    """The stats asked for did not come from Smogon or GitHub in time, so there
    may well be some. What was still on its way is kept when it arrives."""


def none_unless_late(month):
    """What a page without usage stats for a month returns: None, as there are
    none. Raises UsageStatsLate if they may only be late. A month that is here
    (is_local_month) is never late: what it lacks does not exist."""
    if upstream.missed() and not is_local_month(month):
        raise UsageStatsLate
    return None


def fetch_remote_format_data(month, format_code, rating):
    """Fetch a full format JSON from Smogon and return its data dict. Cached.

    None when Smogon has no such month, format or rating, which its own lists
    say without asking for the file, or when it could not be had in time
    (upstream.missed() tells which). {} when its file cannot be read.
    """
    key = (month, format_code, rating)

    def cached():
        with _remote_format_cache_lock:
            if key not in _remote_format_cache:
                return None
            _remote_format_cache.move_to_end(key)
            return _remote_format_cache[key]

    data = cached()
    if data is None and rating in get_remote_formats_for_month(month).get(format_code, ()):
        # Kept here as well as in the cache: with two entries, another file can
        # push this one out before the visitor who waited for it reads it.
        fetched = []

        def fetch():
            found = _fetch_remote_format_data(month, format_code, rating)
            if found is None:
                return False
            fetched.append(found)
            with _remote_format_cache_lock:
                _remote_format_cache[key] = found
                while len(_remote_format_cache) > REMOTE_FORMAT_CACHE_MAX:
                    _remote_format_cache.popitem(last=False)
            return True

        upstream.refresh(("month file", key), fetch, have_copy=False, source=upstream.SMOGON)
        data = fetched[0] if fetched else cached()
    return data


def _fetch_remote_format_data(month, format_code, rating):
    """The file's data dict, {} if there is none to be read, or None if Smogon
    did not answer properly and may do so later."""
    failed = False

    def report():
        # Beside the file, and gzipped in some months. None if there is none.
        address = url.replace("/chaos/", "/").split(".json")[0] + ".txt"
        for ending in ("", ".gz"):
            resp = requests.get(address + ending, timeout=15)
            if resp.status_code == 200:
                return resp.content
        return None

    # Try variants: base, DLC1, DLC2, H1, H2
    suffixes = ["", "-DLC1", "-DLC2", "-H1", "-H2"]
    for suffix in suffixes:
        url = f"{SMOGON_STATS_URL}{month}{suffix}/chaos/{format_code}-{rating}.json.gz"
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200:
                raw = gzip.decompress(resp.content)
                data = json.loads(raw.decode("utf-8"))
                return old_months.modernize(data, month, report)
            failed = failed or resp.status_code != 404
        except (requests.Timeout, requests.ConnectionError):
            return None  # Smogon is not answering: nine more tries won't help
        except requests.RequestException:
            failed = True  # it broke off halfway
        except Exception:
            continue
    # Fallback: try uncompressed
    for suffix in suffixes:
        url = f"{SMOGON_STATS_URL}{month}{suffix}/chaos/{format_code}-{rating}.json"
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200:
                return old_months.modernize(json.loads(resp.text), month, report)
            failed = failed or resp.status_code != 404
        except (requests.Timeout, requests.ConnectionError):
            return None
        except requests.RequestException:
            failed = True
        except Exception:
            continue
    return None if failed else {}


# The formats of the last few remote months looked at: {month: {format: [ratings]}}
_remote_formats = OrderedDict()
_remote_formats_lock = threading.Lock()
REMOTE_MONTHS_MAX = 6


def get_remote_formats_for_month(month):
    """The formats and ratings Smogon has for a month: {format_code: [ratings]}.
    {} for a month it does not list, without asking it for one."""
    known = past_formats.formats_in(month)
    if known is not None:
        return known

    def cached():
        with _remote_formats_lock:
            if month in _remote_formats:
                _remote_formats.move_to_end(month)
            return _remote_formats.get(month)

    formats = cached()
    if formats is None:
        if not mobile_api.is_month(month) or month not in get_smogon_months(needed=True):
            return {}
        upstream.refresh(
            ("month", month), lambda: _fetch_remote_formats(month),
            have_copy=False, source=upstream.SMOGON,
        )
        formats = cached()
    return formats or {}


def _fetch_remote_formats(month):
    from bs4 import BeautifulSoup as BS
    suffixes = ["", "-DLC1", "-DLC2", "-H1", "-H2"]
    formats = {}
    for suffix in suffixes:
        url = f"{SMOGON_STATS_URL}{month}{suffix}/chaos/"
        resp = requests.get(url, timeout=10)
        if resp.status_code == 404:
            continue
        if resp.status_code != 200:
            return False
        soup = BS(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # Smogon serves these gzipped; some months still carry plain
            # JSON too, so accept either and dedupe the ratings.
            name = href[:-3] if href.endswith(".gz") else href
            if name.endswith(".json"):
                # Parse "gen9ou-0.json" -> format_code="gen9ou", rating="0"
                name = name.rsplit(".", 1)[0]
                parts = name.rsplit("-", 1)
                if len(parts) == 2 and parts[1].isdigit():
                    fmt, rat = parts
                    formats.setdefault(fmt, set()).add(rat)
        for fmt in formats:
            formats[fmt] = sorted(formats[fmt], key=int)
        break
    with _remote_formats_lock:
        _remote_formats[month] = formats
        while len(_remote_formats) > REMOTE_MONTHS_MAX:
            _remote_formats.popitem(last=False)
    return True


def fetch_index_data(format_code, rating, month=None):
    """Load index data for a format/rating/month. Returns dict with 'info' and 'pokemon' keys."""
    if month is None:
        month = get_latest_month()
    # Try local first
    if is_local_month(month):
        file_path = _month_path(month, format_code, str(rating), "_index.json")
        data = load_data_file(file_path) if file_path else None
        if data:
            # Smogon writes "usage": null where no battle carried any weight at
            # the cutoff (2026-09 gen9monocolor 1760: one battle, all 12 null),
            # and the splitter copies it through. Every caller sorts or scales
            # usage, so fill it from the raw count as the remote path does.
            num_battles = (data.get("info") or {}).get("number of battles", 0)
            for entry in (data.get("pokemon") or {}).values():
                if entry.get("usage") is None:
                    raw = entry.get("raw", 0)
                    entry["usage"] = raw / (num_battles * 2) if raw and num_battles else 0
            return data
    # Fall back to remote Smogon fetch
    remote_data = fetch_remote_format_data(month, format_code, str(rating))
    if remote_data and "data" in remote_data:
        # Build index from remote monolithic data
        info = remote_data.get("info", {})
        num_battles = info.get("number of battles", 0)
        pokemon_index = {}
        for name, poke in remote_data["data"].items():
            usage = poke.get("usage", 0)
            raw = poke.get("Raw count", 0)
            # Null where no battle carried any weight, as above
            if not usage and raw and num_battles:
                usage = raw / (num_battles * 2)
            pokemon_index[name] = {"usage": usage, "raw": raw}
        return {"info": info, "pokemon": pokemon_index}
    return {}


def fix_no_ability(format_code, pokemon_name, data):
    """Remap Smogon's bogus 'noability' usage entries to the real ability.

    Smogon usage stats record 'noability' for some new Mega formes (Mega
    Staraptor, Mega Raichu, Mega Scrafty, ...) even though a Mega always has
    exactly one real ability: its dex slot-0 ability. Only Megas are
    remapped: gen 1-2 formats have no abilities at all, and in Hackmons
    formats a non-Mega can genuinely run No Ability.
    """
    abilities = data.get("Abilities")
    if not abilities or "noability" not in abilities:
        return data
    gen = extract_generation_from_format(format_code)
    if gen is None or gen < 3:
        return data
    dex_key = re.sub(r"[^a-z0-9]+", "", pokemon_name.lower())
    dex_entry = pokedexEntries.get(dex_key, {})
    if "Mega" not in dex_entry.get("forme", ""):
        return data
    real = dex_entry.get("abilities", {}).get("0")
    if not real:
        return data
    real_id = re.sub(r"[^a-z0-9]+", "", real.lower())
    fixed = dict(abilities)
    fixed[real_id] = fixed.get(real_id, 0) + fixed.pop("noability")
    data = dict(data)
    data["Abilities"] = fixed
    return data


def fetch_pokemon_data(format_code, rating, pokemon_name, month=None):
    """Load individual Pokémon data. Returns the Pokémon's data dict."""
    if month is None:
        month = get_latest_month()
    # Try local first
    if is_local_month(month):
        file_path = _month_path(month, format_code, str(rating), f"{pokemon_name}.json")
        data = load_data_file(file_path) if file_path else None
        if data:
            return fix_no_ability(format_code, pokemon_name, data)
    # Fall back to remote (the full format is already cached by fetch_remote_format_data)
    remote_data = fetch_remote_format_data(month, format_code, str(rating))
    if remote_data and "data" in remote_data:
        return fix_no_ability(
            format_code, pokemon_name, remote_data["data"].get(pokemon_name, {})
        )
    return {}


@lru_cache(maxsize=16)
def load_trend_data(format_code, rating):
    """Load pre-computed trend data for a format/rating. Returns dict or None.

    "gaps" are the places in "months" where the format was not played at all.
    A Pokemon with nothing in any other month was not used in it."""
    trend_path = os.path.join(DATA_DIRECTORY, "trends", format_code, f"{rating}.json")
    if os.path.exists(trend_path):
        with open(trend_path, "r", encoding="utf-8") as f:
            trend = json.load(f)
        rows = list(trend["pokemon"].values())
        trend["gaps"] = [
            i for i in range(len(trend["months"])) if all(row[i] is None for row in rows)
        ]
        return trend
    return None


def extract_generation_from_format(format_code):
    """Extract the generation number from a format code string like 'gen9ou'."""
    special_formats = ["1v1", "2v2", "350", "12switch", "4v4"]
    try:
        gen_segment = format_code
        for sf in special_formats:
            gen_segment = gen_segment.split(sf)[0]
        return int(re.findall(r"\d+", gen_segment)[0])
    except (IndexError, ValueError):
        return None


def get_valid_rating_thresholds(format_code, month=None):
    """Return a sorted list of valid rating thresholds for a format."""
    if month is None:
        month = get_latest_month()
    # Try local first
    if is_local_month(month):
        format_dir = _month_path(month, format_code)
        if format_dir and os.path.isdir(format_dir):
            return sorted(
                [d for d in os.listdir(format_dir) if d.isdigit()],
                key=int,
            )
    # Fall back to remote
    remote_formats = get_remote_formats_for_month(month)
    return remote_formats.get(format_code, [])


def fuzzy_match(target, options):
    """Return the closest match to target within options using fuzzy matching."""
    normalized_options = {option.lower(): option for option in options}
    lowered = (target or "").lower()
    # Exact hit first. difflib over several hundred species is ~20 ms, and it
    # was running on every request including the overwhelming majority that
    # already name a real Pokemon exactly -- it was a quarter of the time spent
    # building a detail payload. Only genuine typos pay for the search now.
    if lowered in normalized_options:
        return normalized_options[lowered]
    matches = difflib.get_close_matches(lowered, normalized_options.keys(), 10)
    return normalized_options[matches[0]] if matches else None


# Names Showdown has since changed, as older files have them, and names only
# other sites use.
# The closest match is not good enough: "Tauros-Paldea-Water" is nearer to the
# Blaze Breed's name than to the Aqua Breed's.
_RENAMED_POKEMON = {
    "floetteeternalflower": "floetteeternal",
    "taurospaldea": "taurospaldeacombat",
    "taurospaldeafire": "taurospaldeablaze",
    "taurospaldeawater": "taurospaldeaaqua",
    "paldeantauros": "taurospaldeacombat",  # Limitless, when no breed is given
    "mausholdthree": "maushold",            # RK9 events; the Family of Three
    # The VGCPastes sheet's Megas. It does not give Tatsugiri's form.
    "floetteeternalmega": "floettemega",
    "meowsticmega": "meowsticmmega",
    "tatsugirimega": "tatsugiricurlymega",
}


def whole_number(text):
    """The whole number typed in text, or None if it is not one, or has more
    digits than any number the site deals in.

    isdigit() and isnumeric() are no check for int(): both let "²" through.
    And int() takes no number of thousands of digits, SQLite none of 20."""
    text = text.strip()
    return int(text) if re.fullmatch(r"\d{1,9}", text) else None


def species_key(pokemon_name):
    """The pokedex's key for a name spelled right, whichever way its special
    characters are written: "Mr. Mime", "Zygarde-10%", "Farfetch'd" with either
    apostrophe, "Flabébé" with or without its accents."""
    name = (pokemon_name or "").lower()
    if not name.isascii():
        name = unicodedata.normalize("NFKD", name)
    key = re.sub(r"[^a-z0-9]+", "", name)
    return _RENAMED_POKEMON.get(key, key)


@lru_cache(maxsize=4096)
def dex_key(pokemon_name):
    """The pokedex's key for a Pokémon's name, or for the name closest to it."""
    key = species_key(pokemon_name)
    return key if key in pokedexEntries else fuzzy_match(pokemon_name, pokedexEntries.keys())


@lru_cache(maxsize=2048)
def base_species_key(pokemon_name):
    """What to compare to find a usage page's Pokémon in teams: the key of its
    name without a Mega or Primal suffix. The names themselves differ: usage
    stats and the VGCPastes sheet write "Sirfetch'd" with a straight
    apostrophe, tournament teams and the pokedex with a curly one."""
    return species_key(get_base_pokemon_name(pokemon_name))


def format_move_info(move_key, format_code):
    """A move's data as the format's generation has it. None if unknown."""
    source = championsMoveDetails if is_champions_format(format_code) else moveDetails
    move_key = _RENAMED_MOVES.get(move_key, move_key)
    return battle_rules.move(move_key, source.get(move_key), format_code)


def build_calc_move_payload(move_key, move_info, usage_pct=None):
    """Normalize move data for the client-side damage calc."""
    raw_bp = move_info.get("basePower", 0)
    bp = raw_bp if isinstance(raw_bp, (int, float)) and not isinstance(raw_bp, bool) else 0
    category = move_info.get("category", "Physical")
    move_id = move_key.lower()
    variable_bp_type = ""
    if category != "Status" and move_info.get("basePowerCallback"):
        if move_id in ("lowkick", "grassknot"):
            variable_bp_type = "targetWeight"

    target = move_info.get("target", "normal")
    flags = move_info.get("flags", {})
    raw_multihit = move_info.get("multihit")
    if isinstance(raw_multihit, list) and len(raw_multihit) == 2:
        multihit = raw_multihit  # [min, max]
    elif isinstance(raw_multihit, int) and raw_multihit > 1:
        multihit = [1, raw_multihit]
    else:
        multihit = None
    calc_overrides = {
        "name": move_info.get("name", move_key.title()),
        "basePower": bp,
        "type": move_info.get("type", "Normal"),
        "category": category,
        "target": target,
        "flags": flags,
    }
    if move_info.get("priority") is not None:
        calc_overrides["priority"] = move_info.get("priority")
    if move_info.get("recoil"):
        calc_overrides["recoil"] = move_info.get("recoil")
    if move_info.get("secondary"):
        calc_overrides["secondaries"] = [move_info.get("secondary")]
    elif move_info.get("secondaries"):
        calc_overrides["secondaries"] = move_info.get("secondaries")
    if raw_multihit:
        calc_overrides["multihit"] = raw_multihit
    for override_key in ("overrideOffensiveStat", "overrideDefensiveStat", "overrideOffensivePokemon"):
        if move_info.get(override_key):
            calc_overrides[override_key] = move_info[override_key]

    payload = {
        "id": move_key,
        "name": move_info.get("name", move_key.title()),
        "type": move_info.get("type", "Normal"),
        "category": category,
        "bp": bp,
        "calcName": move_info.get("name", move_key.title()),
        "calcOverrides": calc_overrides,
        "variableBp": bool(variable_bp_type),
        "variableBpType": variable_bp_type,
        "isSpread": target in ("allAdjacentFoes", "allAdjacent"),
        "flags": flags,
        "hasSecondary": bool(move_info.get("secondary") or move_info.get("secondaries")),
        "hasRecoil": bool(move_info.get("recoil")),
    }
    if multihit:
        payload["multihit"] = multihit
        if move_id in ("tripleaxel", "triplekick"):
            payload["escalatingBp"] = True
    for override_key in ("overrideOffensiveStat", "overrideDefensiveStat", "overrideOffensivePokemon"):
        if move_info.get(override_key):
            payload[override_key] = move_info[override_key]
    if usage_pct is not None:
        payload["usagePct"] = usage_pct
    return payload


# ─── SHOWDOWN PASTE IMPORT ───────────────────────────────────────────────────
# Turns Showdown export text (or a pokepast.es link) into sets the damage calc
# can drop straight into a panel. Parsing lives server-side so it can reuse the
# pokedex/move/item/ability tables and hand back ready-made move payloads.

_POKEPASTE_INPUT_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?pokepast\.es/([0-9a-f]+)(?:/raw)?/?$", re.I
)

# Attribute lines belong to the set above them; anything else (moves excluded)
# starts a new set. Blank-line splitting is unreliable -- some pastes
# double-space every line.
_PASTE_ATTR_RE = re.compile(
    r"^(ability|level|shiny|happiness|pokeball|poke ball|hidden power|tera type"
    r"|evs?|ivs?|dynamax level|gigantamax|gender|nature|item)\s*:",
    re.I,
)
_PASTE_NATURE_RE = re.compile(r"^([A-Za-z]+)\s+Nature$", re.I)
_PASTE_TRAILING_GENDER_RE = re.compile(r"\((m|f)\)\s*$", re.I)
# Neither of these may try again from every character of a long run of "(" or
# of digits: 60,000 of them would keep the site busy for a minute.
_PASTE_SPECIES_PAREN_RE = re.compile(r"\(([^()]+)\)\s*$")
_PASTE_STAT_CHUNK_RE = re.compile(r"(?<!\d)(\d+)\s*([A-Za-z]+)")

_PASTE_STAT_ALIASES = {
    "hp": 0,
    "atk": 1, "at": 1, "attack": 1,
    "def": 2, "df": 2, "defense": 2, "defence": 2,
    "spa": 3, "sa": 3, "satk": 3, "spatk": 3, "spattack": 3, "specialattack": 3,
    "spd": 4, "sd": 4, "sdef": 4, "spdef": 4, "specialdefense": 4, "specialdefence": 4,
    "spe": 5, "sp": 5, "speed": 5,
}
_PASTE_TERA_TYPES = {
    _normalized: _normalized.title()
    for _normalized in [
        "normal", "fire", "water", "electric", "grass", "ice", "fighting",
        "poison", "ground", "flying", "psychic", "bug", "rock", "ghost",
        "dragon", "dark", "steel", "fairy", "stellar",
    ]
}

PASTE_MAX_CHARS = 60000
PASTE_MAX_SETS = 24
PASTE_MAX_MOVES = 6


def _paste_key(value):
    """Normalize a paste token to the id form used by the data files."""
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def _paste_canonical_name(raw, source):
    """Return the display name for an item/ability, or the raw text if unknown."""
    entry = source.get(_paste_key(raw)) if raw else None
    if isinstance(entry, dict) and entry.get("name"):
        return entry["name"]
    return (raw or "").strip()


def _paste_resolve_species(raw):
    """Return (display_name, matched) for a species name out of a paste.

    Only near-exact matches count: a paste's title or a stray note lands here
    the same way a species line does, and the usual 0.6 fuzzy cutoff happily
    turns "Rain Team" into Sinistea.
    """
    key = _paste_key(raw)
    if not key:
        return raw, False
    entry = pokedexEntries.get(key)
    if entry:
        return entry.get("name", raw), True
    close = difflib.get_close_matches(key, pokedexEntries.keys(), 1, 0.8)
    if close:
        return pokedexEntries[close[0]].get("name", close[0]), True
    return raw, False


def _paste_stat_line(value, default):
    """Parse an "EVs: 252 Atk / 4 Def" style line into a 6-slot stat list."""
    stats = [default] * 6
    for chunk in value.split("/"):
        match = _PASTE_STAT_CHUNK_RE.search(chunk)
        if not match:
            continue
        index = _PASTE_STAT_ALIASES.get(_paste_key(match.group(2)))
        number = whole_number(match.group(1))
        if index is not None and number is not None:
            stats[index] = number
    return stats


def _paste_split_blocks(text):
    """Group paste lines into one list of lines per Pokémon."""
    blocks = []
    for raw_line in (text or "").replace("\r", "\n").split("\n"):
        line = raw_line.strip()
        # "=== [gen9vgc2026regi] Team name ===" headers in multi-team exports.
        if not line or line.startswith("==="):
            continue
        is_attribute = (
            line[0] in "-~"
            or bool(_PASTE_ATTR_RE.match(line))
            or bool(_PASTE_NATURE_RE.match(line))
        )
        if is_attribute:
            if blocks:
                blocks[-1].append(line)
            continue
        blocks.append([line])
    return blocks


def _paste_parse_head(head):
    """Split a set's first line into (species_raw, nickname, item_raw)."""
    item_raw = ""
    name_part = head
    at_index = head.find(" @ ")
    if at_index >= 0:
        item_raw = head[at_index + 3:].strip()
        name_part = head[:at_index]
    name_part = _PASTE_TRAILING_GENDER_RE.sub("", name_part.strip()).strip()
    paren = _PASTE_SPECIES_PAREN_RE.search(name_part)
    if paren:
        return paren.group(1).strip(), name_part[:paren.start()].strip(), item_raw
    return name_part.strip(), "", item_raw


def parse_showdown_paste(text, format_code=""):
    """Parse Showdown export text into calc-ready sets.

    Returns (sets, warnings). Sets whose species can't be resolved are dropped
    with a warning -- the calc has nothing to load them into.
    """
    champions = is_champions_format(format_code)
    ability_source = (championsAbilityDetails if champions else abilityDetails) or {}

    sets = []
    warnings = []
    blocks = _paste_split_blocks(text)
    if len(blocks) > PASTE_MAX_SETS:
        warnings.append(gettext("Only the first {n} Pokémon were imported.")
                        .replace("{n}", str(PASTE_MAX_SETS)))
        blocks = blocks[:PASTE_MAX_SETS]

    for block in blocks:
        species_raw, nickname, item_raw = _paste_parse_head(block[0])
        if not species_raw:
            continue
        species, matched = _paste_resolve_species(species_raw)
        if not matched:
            warnings.append(gettext("Skipped unknown Pokémon:") + " " + species_raw)
            continue

        ability = ""
        tera = ""
        nature = ""
        level = 0
        evs = [0] * 6
        ivs = [31] * 6
        moves = []
        unknown_moves = []

        for line in block[1:]:
            if line[0] in "-~":
                move_raw = line[1:].strip()
                if not move_raw or len(moves) >= PASTE_MAX_MOVES:
                    continue
                move_key = _paste_key(move_raw)
                move_info = format_move_info(move_key, format_code)
                if move_info:
                    moves.append(build_calc_move_payload(move_key, move_info))
                else:
                    unknown_moves.append(move_raw)
                continue
            nature_match = _PASTE_NATURE_RE.match(line)
            if nature_match:
                nature = nature_match.group(1).capitalize()
                continue
            field, _, value = line.partition(":")
            field = _paste_key(field)
            value = value.strip()
            if field == "ability":
                ability = _paste_canonical_name(value, ability_source)
            elif field == "teratype":
                tera = _PASTE_TERA_TYPES.get(_paste_key(value), "")
            elif field in ("ev", "evs"):
                evs = _paste_stat_line(value, 0)
            elif field in ("iv", "ivs"):
                ivs = _paste_stat_line(value, 31)
            elif field == "nature":
                nature = value.capitalize()
            elif field == "level":
                level = whole_number(value) or level
            elif field == "item" and not item_raw:
                item_raw = value

        sets.append({
            "species": species,
            "nickname": nickname,
            "sprite": list(get_pokemon_sprite(species)),
            "item": _paste_canonical_name(item_raw, itemDetails),
            "ability": ability,
            "tera": tera,
            "nature": nature,
            "level": level,
            "evs": evs,
            "ivs": ivs,
            "hasIvs": any(iv != 31 for iv in ivs),
            "moves": moves,
            "unknownMoves": unknown_moves,
        })

    # Open team sheets carry no EVs, and the Champions ones do carry natures.
    # Flag it so the calc fills in usual EVs instead of 0 in every stat. A set
    # without an EVs line really has 0 when others in the paste have one.
    has_evs = any(any(s["evs"]) for s in sets)
    for s in sets:
        s["hasSpread"] = has_evs and (bool(s["nature"]) or any(s["evs"]))

    return sets, warnings


def load_all_data():
    """Load all necessary data files into global variables."""
    global formatDisplayNames, availableFormats, spriteIndex, itemDetails, abilityDetails, moveDetails, championsMoveDetails, championsAbilityDetails, pokedexEntries
    past_formats.load(DATA_DIRECTORY)
    formatDisplayNames = {
        **past_formats.names,
        **(load_data_file(build_data_path("meta_names.json")) or {}),
    }
    # Build availableFormats from directory structure
    latest_month = get_latest_month()
    month_dir = os.path.join(DATA_DIRECTORY, latest_month)
    if os.path.isdir(month_dir):
        format_dirs = [
            d for d in os.listdir(month_dir)
            if os.path.isdir(os.path.join(month_dir, d))
        ]
    else:
        format_dirs = []
    # Build list with generation and pokemon count for sorting
    format_info = []
    for fmt in format_dirs:
        if fmt in formatDisplayNames:
            gen = extract_generation_from_format(fmt)
            idx_path = os.path.join(month_dir, fmt, "0", "_index.json")
            idx_data = load_data_file(idx_path)
            count = len(idx_data.get("pokemon", {})) if idx_data else 0
            format_info.append((fmt, formatDisplayNames[fmt], gen or 0, count))
    format_info.sort(key=lambda x: (-x[2], -x[3]))
    availableFormats = [[fi[0], fi[1]] for fi in format_info]
    # Put Champions formats at the top of the list
    champions = [f for f in availableFormats if "Champions]" in f[1]]
    others = [f for f in availableFormats if "Champions]" not in f[1]]
    availableFormats = champions + others
    # Register the live Pokémon Champions in-game formats and float them first.
    for code, disp in CHAMPIONS_GAME_DISPLAY.items():
        formatDisplayNames[code] = disp
    availableFormats = champions_game_format_list() + availableFormats
    spriteIndex = load_data_file(build_data_path("forms_index.json")) or {}
    itemDetails = load_data_file(build_data_path("items.json")) or {}
    abilityDetails = load_data_file(build_data_path("abilities.json")) or {}
    moveDetails = load_data_file(build_data_path("moves.json")) or {}
    championsMoveDetails = load_data_file(build_data_path("champions_moves.json")) or moveDetails
    championsAbilityDetails = load_data_file(build_data_path("champions_abilities.json")) or abilityDetails
    pokedexEntries = load_data_file(build_data_path("pokedex.json")) or {}
    dex_key.cache_clear()
    battle_rules.load(DATA_DIRECTORY)


def get_formats_for_month(month):
    """Get sorted format list for a given month. Returns list of [code, display_name] pairs."""
    if is_local_month(month):
        return availableFormats
    # Remote month: build format list from Smogon directory listing
    remote_formats = get_remote_formats_for_month(month)
    format_list = []
    for fmt in remote_formats:
        display = formatDisplayNames.get(fmt, fmt)
        gen = extract_generation_from_format(fmt) or 0
        format_list.append([fmt, display, gen])
    format_list.sort(key=lambda x: (-x[2], x[1]))
    champions = [[f[0], f[1]] for f in format_list if "Champions]" in f[1]]
    others = [[f[0], f[1]] for f in format_list if "Champions]" not in f[1]]
    return champions_game_format_list() + champions + others


# What else people call a generation's games and its formats, for the search.
_GENERATION_GAMES = {
    1: "red blue yellow rby", 2: "gold silver crystal gsc",
    3: "ruby sapphire emerald firered leafgreen adv rse frlg",
    4: "diamond pearl platinum heartgold soulsilver dpp hgss",
    5: "black white bw b2w2", 6: "xy omega ruby alpha sapphire oras",
    7: "sun moon ultra sm usum", 8: "sword shield swsh", 9: "scarlet violet sv",
}
_SAME_NAMES = (
    (r"Battle (Stadium|Spot) Singles", "bss"), (r"Battle (Stadium|Spot) Doubles", "bsd"),
    (r"\bBSS\b", "battle stadium singles"), (r"\bReg\b", "regulation"),
    (r"National Dex", "natdex"), (r"\bLC\b", "little cup"),
    (r"\bBDSP\b", "brilliant diamond shining pearl"),
)


def format_search_text(code, name):
    """What the format search looks in: the full name and its other names."""
    words = [name]
    if "Champions" not in name:
        generation = battle_rules.generation(code)
        words += [f"gen {generation} gen{generation}", _GENERATION_GAMES[generation]]
    words += [also for pattern, also in _SAME_NAMES if re.search(pattern, name)]
    words += [f"vgc{year} vgc20{year}" for year in re.findall(r"VGC 20(\d\d)", name)]
    return " ".join(words).lower()


def group_formats(formats):
    """Split [code, display name] pairs into the headed groups of the sidebar.

    Returns [[heading, [[code, label, search text], ...]], ...]: Champions, the
    newest generation, then the earlier ones. Under the first two headings the
    "[Gen 9]" in front of every name would only repeat the heading, so the label
    drops it. The in-game formats are left out, because they have a button of
    their own.
    """
    rows = []
    for code, name in formats:
        if is_champions_game_format(code):
            continue
        tag = re.match(r"\[([^\]]+)\] (.+)", name)
        # The name first: the code of "[Gen 9] 2v2 Doubles" starts with "gen92v2".
        gen = re.match(r"\[Gen (\d+)", name) or re.match(r"gen(\d)", code)
        rows.append((
            code, name, tag.group(1) if tag else "", tag.group(2) if tag else name,
            # Smogon only put "gen6" in front of its codes once Gen 7 was out.
            int(gen.group(1)) if gen else 6,
        ))
    newest = max((gen for _c, _n, tag, _r, gen in rows if "Champions" not in tag), default=0)
    groups = {"Champions": [], f"Gen {newest}": [], gettext("Earlier generations"): []}
    champions, current, earlier = groups.values()
    for code, name, tag, rest, gen in rows:
        search = format_search_text(code, name)
        if "Champions" in tag:
            champions.append([code, rest, search])
        elif gen == newest:
            current.append([code, rest, search])
        else:
            earlier.append([code, f"{tag} {rest}".strip(), search])
    return [[heading, rows] for heading, rows in groups.items() if rows]


def group_past_formats(rows):
    """The sidebar's list of past formats, from past_formats.listing().

    Returns [[heading, [[code, label, search text, month, month's label], ...]],
    ...]: Champions, then each generation, the newest first.
    """
    groups = {}
    for code, month, _ in rows:
        name = formatDisplayNames.get(code, code)
        tag = re.match(r"\[Gen \d+ ?([^\]]*)\] (.+)", name)
        game, rest = tag.groups() if tag else ("", name)
        # The heading says the generation; "BDSP" and the like it does not.
        if game == "Champions":
            order, heading, label = 99, "Champions", rest
        else:
            order = battle_rules.generation(code)
            heading, label = f"Gen {order}", f"{game} {rest}".strip()
        groups.setdefault((order, heading), []).append([
            code, label.replace("Regulation ", "Reg "),
            format_search_text(code, name), month, month_label(month),
        ])
    return [[heading, groups[order, heading]]
            for order, heading in sorted(groups, reverse=True)]


def add_format_lists(data):
    """Add what the sidebar needs beyond the page's own data: the month's
    formats, the months this format was played in with their battles, and the
    month it opens on if it is a past format."""
    code, latest = data["selected_format"][0], get_latest_month()
    data["format_groups"] = group_formats(data["month_formats"])
    data["latest_month"] = latest
    data["has_past_formats"] = past_formats.index() is not None
    data["format_months"], data["past_month"] = [], None
    if not is_champions_game_format(code):
        battles = dict(past_formats.battles(code))
        # A month just added to the site, which the index does not have yet.
        if battles and latest not in battles and has_ladder_usage(code):
            info = fetch_index_data(code, "0", latest).get("info") or {}
            battles[latest] = info.get("number of battles", 0)
        data["format_months"] = sorted(map(list, battles.items()), reverse=True)
        data["past_month"] = past_formats.opens_on(code, latest)
    return data


def page_month(format_code):
    """The month a usage page is asked for, or None for the latest. A format
    that is not played any more opens on its last busy month."""
    month = request.args.get("month")
    if not month and not has_ladder_usage(format_code):
        # Only the index knows that month, so a format we know waits for it.
        known = format_code in formatDisplayNames
        if past_formats.index(needed=known) is None and known and upstream.missed():
            raise UsageStatsLate
        month = past_formats.opens_on(format_code, get_latest_month())
    return month


def is_champions_format(format_code):
    """Check if a format code is a Champions format."""
    return "champions" in format_code.lower()


# ─── Pokémon Champions (in-game) Battle Data ─────────────────────────────
# Usage comes from our own capture. The emulator scraper in the
# Pokemon-Champions-Scraper repo walks the game's Battle Data screens and
# publishes to this repo's champions-data branch, in the shape the third-party
# API used to return -- so nothing downstream of get_champions_detail changed
# when the source was swapped.
#
# That API is no longer consulted at all. It is still up, but we no longer
# depend on it: our capture carries all ~30 stat spreads where it published 8,
# tells apart the forms the game shows under one bare name, and does not rely
# on anyone else staying online. When the branch is briefly unreachable the
# app serves its own stale cache rather than falling back elsewhere.
#
# The static half of the index -- types, base stats, movepools -- is
# champions_roster.py's: a copy bundled by the monthly update, and what has
# been added since from CHAMPIONS_RULES_URL. get_champions_index merges the two.
#
# CHAMPIONS_DATA_URL can point at a local directory server for development.
CHAMPIONS_DATA_URL = os.environ.get(
    "CHAMPIONS_DATA_URL",
    "https://raw.githubusercontent.com/PizzaTimeJoshua/munchstats/"
    "champions-data/champions/",
)
# Showdown's Champions rules, published every day for the app's teambuilder by
# update-builder-rules.yml. The site only takes the learnsets out of it.
CHAMPIONS_RULES_URL = os.environ.get(
    "CHAMPIONS_RULES_URL",
    "https://raw.githubusercontent.com/PizzaTimeJoshua/munchstats/"
    "mobile-packs/stats/builder/champions-rules.json",
)
CHAMPIONS_RULES_TTL = 6 * 60 * 60
CHAMPIONS_CACHE_DIR = os.path.join("cache", "champions")
os.makedirs(CHAMPIONS_CACHE_DIR, exist_ok=True)
# How long before re-asking the branch. Kept short because the check is
# conditional: a stored ETag turns an unchanged re-check into a 304 carrying
# no body. A 6-hour TTL meant a nightly publish could take six hours to reach
# the site, which is a long time to show yesterday's numbers when the new
# ones are already sitting on the branch.
CHAMPIONS_CACHE_TTL = 30 * 60
CHAMPIONS_SEASON = "Current"
CHAMPIONS_ATTRIBUTION = N_("Battle data captured in-game by MunchStats")
CHAMPIONS_ATTRIBUTION_URL = ""

# App format code -> API battle-data folder name
CHAMPIONS_GAME_FORMATS = {
    "championsdoubles": "Doubles",
    "championssingles": "Singles",
}
CHAMPIONS_GAME_DISPLAY = {
    "championsdoubles": "[Champions] In-Game Doubles",
    "championssingles": "[Champions] In-Game Singles",
}


def is_champions_game_format(format_code):
    """Check if a format code is a live Pokémon Champions in-game data format."""
    return format_code in CHAMPIONS_GAME_FORMATS


def champions_game_format_list():
    """Return [[code, display], ...] for the champions in-game formats."""
    return [[code, CHAMPIONS_GAME_DISPLAY[code]] for code in CHAMPIONS_GAME_FORMATS]


def _champions_cache_path(key):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", key)
    return os.path.join(CHAMPIONS_CACHE_DIR, safe + ".json")


def _champions_cache_read(key, allow_stale=False):
    """Return cached JSON if present and fresh (or any age when allow_stale)."""
    path = _champions_cache_path(key)
    if not os.path.exists(path):
        return None
    if not allow_stale and (time.time() - os.path.getmtime(path)) > CHAMPIONS_CACHE_TTL:
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _champions_cache_write(key, data):
    # Renamed into place: a visitor can be reading the old copy meanwhile.
    path = _champions_cache_path(key)
    try:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(path + ".tmp", path)
    except Exception:
        pass


def champions_data_get(path, cache_key, cache_missing=True):
    """GET a published capture file from the champions-data branch.

    Fresh copy if one is cached, else fetch, else whatever stale copy we still
    hold -- so a branch that is briefly unreachable serves yesterday's data
    rather than nothing.

    For a per-Pokémon file a 404 is a real answer -- that Pokémon has no
    published data -- so it is cached rather than re-asked on every request.
    For the index it is not: a missing index means the branch has not been
    pushed yet, or a push is mid-flight, and caching that would pin the app to
    the fallback for the whole six-hour TTL even after the data arrived. Pass
    cache_missing=False for anything where absence means "not yet" rather
    than "none".
    """
    cached = _champions_cache_read(cache_key)
    if cached is not None:
        return cached
    _refresh_champions(CHAMPIONS_DATA_URL + path, cache_key, cache_missing)
    return _champions_cache_read(cache_key, allow_stale=True)


def _refresh_champions(url, cache_key, cache_missing=True):
    upstream.refresh(
        ("champions", cache_key),
        lambda: _fetch_champions(url, cache_key, cache_missing),
        have_copy=os.path.exists(_champions_cache_path(cache_key)),
    )


def _fetch_champions(url, cache_key, cache_missing, keep=None):
    """Bring a cached file up to date. True if GitHub answered.

    keep(data) picks what to store of it, and returns None if it is no good.
    """
    cached = _champions_cache_path(cache_key)
    # Sidecar: its contents are the last ETag, its mtime the last check.
    marker = cached + ".etag"
    etag = ""
    if os.path.exists(marker) and os.path.exists(cached):
        try:
            with open(marker, "r", encoding="utf-8") as f:
                etag = f.read().strip()
        except Exception:
            etag = ""

    resp = requests.get(
        url,
        timeout=(5, 10),
        headers={
            "User-Agent": "MunchStats (+https://munchstats.com)",
            **({"If-None-Match": etag} if etag else {}),
        },
    )
    if resp.status_code == 304:
        # Unchanged: the copy we have counts as fresh again.
        os.utime(cached, None)
        return True
    if resp.status_code == 200:
        data = resp.json()
        if keep:
            data = keep(data)
            if data is None:
                return False
        _champions_cache_write(cache_key, data)
        new_etag = resp.headers.get("ETag", "")
        if new_etag:
            with open(marker, "w", encoding="utf-8") as f:
                f.write(new_etag)
        return True
    if resp.status_code == 404 and cache_missing:
        _champions_cache_write(cache_key, {})
        return True
    return False


_champions_learnsets_read = None  # mtime of the copy the roster has


def refresh_champions_roster():
    """Put into champions_roster what Showdown added since the monthly update.
    There is always the bundled roster to go on with."""
    global _champions_learnsets_read
    path = _champions_cache_path("learnsets")
    mtime = os.path.getmtime(path) if os.path.exists(path) else None
    if mtime is None or time.time() - mtime > CHAMPIONS_RULES_TTL:
        upstream.refresh(
            ("champions", "learnsets"),
            lambda: _fetch_champions(CHAMPIONS_RULES_URL, "learnsets", False,
                                     keep=champions_roster.learnsets_in),
            have_copy=True,
        )
        mtime = os.path.getmtime(path) if os.path.exists(path) else None
    if mtime is not None and mtime != _champions_learnsets_read:
        learnsets = _champions_cache_read("learnsets", allow_stale=True)
        if learnsets:
            champions_roster.add(learnsets, pokedexEntries, moveDetails)
        _champions_learnsets_read = mtime


# Memoize the parsed copy in-process, keyed on cache mtime and on the roster
# merged into it.
_champions_index_mem = {"mtime": None, "roster": None, "index": None}


def get_champions_index():
    """Return the parsed Champions index dict (memoized on the cache file mtime)."""
    path = _champions_cache_path("index")
    mtime = os.path.getmtime(path) if os.path.exists(path) else None
    if mtime is None or time.time() - mtime > CHAMPIONS_CACHE_TTL:
        _refresh_champions(CHAMPIONS_DATA_URL + "index.json", "index", cache_missing=False)
        mtime = os.path.getmtime(path) if os.path.exists(path) else None
    refresh_champions_roster()
    roster = champions_roster.current()
    held = _champions_index_mem
    if held["index"] is not None and held["mtime"] == mtime and held["roster"] is roster:
        return held["index"]
    data = _champions_cache_read("index", allow_stale=True)
    # The published index carries usage only -- ranks per format. Types, base
    # stats and movepools come from the roster, keyed on showdownId, so a
    # Pokémon missing from one still renders from the other rather than
    # disappearing.
    static = roster.pokemon
    if data and static:
        for entry in data.get("pokemon") or []:
            s = static.get(entry.get("showdownId") or "")
            if not s:
                continue
            entry.setdefault("learnableMoveNames", s.get("learnableMoveNames") or [])
            summary = entry.setdefault("summary", {})
            for field in ("types", "baseStats", "baseStatTotal"):
                if s.get(field) is not None:
                    summary.setdefault(field, s[field])
    if not data:
        return None
    _champions_index_mem.update({"mtime": mtime, "roster": roster, "index": data})
    return data


def get_champions_pokemon_by_name():
    """Return {battleName: index entry} for all champions Pokémon, or {}."""
    idx = get_champions_index()
    if not idx:
        return {}
    return {p["name"]: p for p in idx.get("pokemon", [])}


def get_champions_detail(slug, format_folder):
    """Return {"rows": [...], "trend": [[date, rank], ...]} for one Pokémon/format.

    Published per Pokémon and format, already trimmed to these two pieces, so
    there is nothing to reshape here. The trend is one point per capture date,
    accumulated by the scraper across sweeps.
    """
    key = f"detail_{format_folder}_{slug}"
    return champions_data_get(f"battle/{format_folder}/{slug}.json", key) or {}


# Champions uses long in-game form names ("Aegislash Shield Forme",
# "Basculegion Male", "Alolan Ninetales"); map them to Showdown-style names so
# they match the pokedex/sprite data and read consistently with the rest of the site.
_CHAMPIONS_REGIONS = {"Alolan": "alola", "Galarian": "galar", "Hisuian": "hisui", "Paldean": "paldea"}
_CHAMPIONS_FILLER = {"Forme", "Form", "Variety", "Pattern", "Natural", "Flower", "Breed"}
_CHAMPIONS_VARIANT_ALIASES = {"Jumbo": "super"}  # Gourgeist Jumbo -> Gourgeist-Super
# The API's name doesn't always match the in-game form.
#  - The game only has Floette-Eternal, which the API just calls "Floette".
#  - The Fan Rotom form breaks the API's own "Rotom X" naming: the entry that
#    carries real battle data is called "Fan Rotom" (unlike "Rotom Heat" etc.)
#    and so doesn't resolve to the Rotom-Fan pokedex id on its own. (The API
#    also ships a separate, empty "Rotom Fan" placeholder — filtered out in
#    compile_champions_page_data.)
_CHAMPIONS_NAME_OVERRIDES = {"Floette": "Floette-Eternal", "Fan Rotom": "Rotom-Fan"}
_champions_name_cache = {}


def champions_display_name(raw_name):
    """Map a Champions in-game name to its Showdown pokedex display name.

    Falls back to the raw name if nothing matches. Result is cached.
    """
    if raw_name in _champions_name_cache:
        return _champions_name_cache[raw_name]

    def norm(s):
        return re.sub(r"[^a-z0-9]+", "", s.lower())

    if raw_name in _CHAMPIONS_NAME_OVERRIDES:
        result = _CHAMPIONS_NAME_OVERRIDES[raw_name]
    elif norm(raw_name) in pokedexEntries:
        result = pokedexEntries[norm(raw_name)].get("name", raw_name)
    else:
        result = raw_name
        tokens = raw_name.split()
        region = ""
        if tokens and tokens[0] in _CHAMPIONS_REGIONS:
            region = _CHAMPIONS_REGIONS[tokens[0]]
            tokens = tokens[1:]
        gender = ""
        if tokens and tokens[-1] in ("Male", "Female"):
            gender = "" if tokens[-1] == "Male" else "f"
            tokens = tokens[:-1]
        core = [t for t in tokens if t not in _CHAMPIONS_FILLER]
        base = core[0] if core else raw_name
        extras = "".join(_CHAMPIONS_VARIANT_ALIASES.get(e, e) for e in core[1:])
        # Candidate Showdown ids, most specific first; use the first real one.
        candidates = []
        if region and extras:
            candidates += [norm(base + region + extras), norm(base + extras + region)]
        if region:
            candidates.append(norm(base + region))
        if extras:
            candidates += [norm(base + extras + gender), norm(base + extras)]
        if gender:
            candidates.append(norm(base + gender))
        candidates.append(norm(base))
        for cand in candidates:
            if cand in pokedexEntries:
                result = pokedexEntries[cand].get("name", raw_name)
                break

    _champions_name_cache[raw_name] = result
    return result


def _champions_pct(row):
    """Return the row's usage percentage as a bare string (no %), or '' if none."""
    return str(row.get("percentage", "")).rstrip("%")


# The Champions battle rows are scraped from screenshots via OCR and Limitless
# decklists are typed by hand, so ability/move names arrive with misread
# letters ("Leat Guard"), dropped words ("Boost" for Speed Boost), or typos
# ("Adapability"). Snap them to the Pokémon's legal options. A name that is
# already a real move/ability but outside the legal set is never rewritten:
# scans and typos produce non-words, so a real name is a row the scraper
# attributed to the wrong Pokémon (Runerigus showing Rotom's "Static"/"Volt
# Switch"), not a misread — rewriting it (Volt Switch -> Ally Switch) would
# invent data. The in-game Champions page drops such rows instead.
def correct_scanned_name(name, legal_by_key, known_by_key, legal_cutoff):
    """Match a scanned name against legal_by_key / known_by_key maps of
    {normalized key: display name}; return it unchanged if nothing is close."""
    key = re.sub(r"[^a-z0-9]+", "", name.lower())
    if not key:
        return name
    if key in legal_by_key:
        return legal_by_key[key]
    if key in known_by_key:
        return known_by_key[key]
    # A scan that dropped a word survives as a fragment of exactly one option
    # ("Boost" -> Speed Boost); a stray word typed in wraps one instead
    # ("Blaze  Ability" -> Blaze). Only unambiguous, non-tiny overlaps count,
    # and only for names that aren't real (checked above), so a legitimate
    # "Flying Press" is never swallowed by a legal "Fly".
    containing = [
        k for k in legal_by_key if len(k) >= 4 and (key in k or k in key)
    ]
    if len(containing) == 1:
        return legal_by_key[containing[0]]
    close = difflib.get_close_matches(key, legal_by_key.keys(), 1, legal_cutoff)
    if close:
        return legal_by_key[close[0]]
    # Last resort: a strict match against every known name, for when the
    # legal set is unavailable or itself missing the option.
    close = difflib.get_close_matches(key, known_by_key.keys(), 1, 0.85)
    return known_by_key[close[0]] if close else name


_known_name_maps = {}


def _known_names(details):
    """{normalized key: display name} for a moves/abilities details dict,
    memoized per dict (they are loaded once and shared)."""
    known = _known_name_maps.get(id(details))
    if known is None:
        known = {
            key: info.get("name") or key
            for key, info in details.items()
            if isinstance(info, dict)
        }
        _known_name_maps[id(details)] = known
    return known


def _champions_legal_abilities(entry):
    """Collect the ability names legal for an index entry (all forms), as
    {normalized: display}."""
    summary = entry.get("summary") or {}
    forms = [summary.get("primary") or {}] + list(summary.get("forms") or [])
    legal = {}
    for form in forms:
        for field in ("abilities", "hidden_ability"):
            for name in (form.get(field) or "").split("|"):
                name = name.strip()
                if name:
                    legal[re.sub(r"[^a-z0-9]+", "", name.lower())] = name
    return legal


_champions_learnable_memo = (None, {})  # the index, and what was read from it


def _champions_learnable_moves(pokemon_name):
    """Legal move names for a Showdown-named Pokémon, {normalized: display},
    from the Champions index learnsets (the tournament metas are all
    Champions formats). Returns {} when the index is unavailable."""
    global _champions_learnable_memo
    idx = get_champions_index()
    if not idx:
        return {}
    made_from, by_id = _champions_learnable_memo
    if made_from is not idx:
        by_id = {}
        for e in idx.get("pokemon") or []:
            sid = e.get("showdownId") or ""
            moves = e.get("learnableMoveNames") or []
            if sid and moves:
                by_id[sid] = {
                    re.sub(r"[^a-z0-9]+", "", m.lower()): m for m in moves
                }
        # The index refreshes every few hours; keep only the current one.
        _champions_learnable_memo = (idx, by_id)
    key = re.sub(r"[^a-z0-9]+", "", pokemon_name.lower())
    learnable = by_id.get(key)
    if learnable is None:
        # Megas battle under their base species' index entry.
        base = (pokedexEntries.get(key) or {}).get("baseSpecies", "")
        learnable = by_id.get(re.sub(r"[^a-z0-9]+", "", base.lower()))
    return learnable or {}


def format_champions_updated(iso_ts):
    """Format the index's `generatedAt` (when the source scraped the data) for display."""
    if not iso_ts:
        return ""
    try:
        dt = datetime.fromisoformat(str(iso_ts).replace("Z", "+00:00"))
        lang = str(get_locale() or "en")
        if lang != "en":
            return f"{format_date(dt, 'long', locale=lang)}, {dt:%H:%M} UTC"
        return dt.strftime("%B %d, %Y at %H:%M UTC")
    except (ValueError, TypeError):
        return str(iso_ts)


def compile_champions_page_data(format_code, pokemon_name=""):
    """Compile the Pokémon-page data dict for a Champions in-game format.

    Returns the same shape as compile_page_data so index.html renders unchanged;
    unused sections (rating, months, tera, counters, EVs, trends) are emptied.
    """
    folder = CHAMPIONS_GAME_FORMATS.get(format_code)
    if not folder:
        return None
    pokemon_by_name = get_champions_pokemon_by_name()
    if not pokemon_by_name:
        return None

    def _format_summary(index_entry):
        return (
            index_entry.get("summary", {})
            .get("battleSummary", {})
            .get(CHAMPIONS_SEASON, {})
            .get(folder)
        ) or {}

    def _usage_position(index_entry):
        # Position is a dense 1..N usage rank. The API used to carry it only on
        # the battle rows, which the index no longer embeds; read it off the
        # format summary and fall back to the rows for older cached copies.
        fmt = _format_summary(index_entry)
        pos = fmt.get("position")
        if pos is None:
            rows = fmt.get("rows")
            pos = rows[0].get("position") if rows else None
        # Sort unranked Pokémon (a format they don't appear in) last.
        return pos if pos is not None else 10 ** 9

    # Order by in-game usage placement for the selected format. Skip entries
    # with no battle summary for this format — currently just the source's empty
    # "Rotom Fan" placeholder (the real Fan-form data ships under "Fan Rotom").
    listed = [e for e in pokemon_by_name.values() if _format_summary(e)]
    ordered = sorted(listed, key=_usage_position)
    display_names = []
    display_to_raw = {}
    display_ranks = {}
    for e in ordered:
        disp = champions_display_name(e["name"])
        display_names.append(disp)
        display_to_raw[disp] = e["name"]
        pos = _usage_position(e)
        display_ranks[disp] = "#" + str(pos) if pos < 10 ** 9 else ""

    default_pokemon = display_names[0]
    if pokemon_name and pokemon_name != "No Pokemon":
        matched = fuzzy_match(pokemon_name, display_names)
        if matched:
            default_pokemon = matched

    entry = pokemon_by_name[display_to_raw[default_pokemon]]
    # The index once embedded every Pokémon's battle rows; it now ships only the
    # top row per category, so the page needs one per-Pokémon request. Use the
    # /api/pokemon endpoint for it — the same response also carries the daily
    # rank snapshots, making the usage-rank trend free.
    rows = _format_summary(entry).get("rows")
    rank_trend = []
    if not rows:
        detail = get_champions_detail(entry.get("slug", ""), folder)
        rows = detail.get("rows") or []
        rank_trend = detail.get("trend") or []

    rows_by_cat = {}
    for row in rows:
        rows_by_cat.setdefault(row.get("category", ""), []).append(row)

    summary = entry.get("summary", {})
    primary = summary.get("primary", {})

    # Base stats come from the Showdown pokedex (mainline values), matched via
    # the resolved display name. Fall back to the API metadata only if the
    # Pokémon isn't in the pokedex.
    base_stats = compile_top_data({"_": 1}, default_pokemon, "Stats")
    if not base_stats:
        base = summary.get("baseStats") or {}
        base_stats = [
            base.get("hp", primary.get("hp", 0)),
            base.get("attack", primary.get("attack", 0)),
            base.get("defense", primary.get("defense", 0)),
            base.get("sp_attack", primary.get("sp_attack", 0)),
            base.get("sp_defense", primary.get("sp_defense", 0)),
            base.get("speed", primary.get("speed", 0)),
        ]
    # Typing comes from the Champions API where it has it, and from the pokedex
    # where it doesn't. The API's metadata lags a new regulation, so recently
    # added Pokemon (Rillaboom, Salamence) arrived with no types at all and the
    # page simply showed none -- the same fallback the base stats above already
    # use, and the same call the Limitless and tournament pages make.
    pokemon_types = summary.get("types") or primary.get("types") or []
    if not pokemon_types and pokedexEntries:
        pokemon_types = compile_top_data({"_": 1}, default_pokemon, "Types")

    # OCR-corrected names can collide (e.g. "Boost" and "Speed Boost" rows both
    # resolving to Speed Boost); rows are usage-ordered, so keep the first.
    legal_moves = {
        re.sub(r"[^a-z0-9]+", "", m.lower()): m
        for m in entry.get("learnableMoveNames") or []
    }
    moves_list = []
    seen_moves = set()
    for r in rows_by_cat.get("move", []):
        name = correct_scanned_name(
            r.get("name", ""), legal_moves, _known_names(championsMoveDetails), 0.7
        )
        # Still not a legal move -> the scraper attributed another Pokémon's
        # row to this one; drop it rather than show an impossible move.
        if legal_moves and re.sub(r"[^a-z0-9]+", "", name.lower()) not in legal_moves:
            continue
        if name in seen_moves:
            continue
        seen_moves.add(name)
        moves_list.append([name, _champions_pct(r), build_move_tooltip(name)])

    items_list = []
    for r in rows_by_cat.get("held_item", []):
        name = r.get("name", "")
        info = itemDetails.get(re.sub(r"[^a-z0-9]+", "", name.lower()), {})
        items_list.append([
            info.get("name", name),
            _champions_pct(r),
            info.get("desc", "No info."),
            divmod(info.get("spritenum", 0), 16),
        ])

    legal_abilities = _champions_legal_abilities(entry)
    abilities_list = []
    seen_abilities = set()
    for r in rows_by_cat.get("ability", []):
        name = correct_scanned_name(
            r.get("name", ""), legal_abilities, _known_names(championsAbilityDetails), 0.6
        )
        # Still not a legal ability -> a misattributed row (Runerigus can't
        # have Static); drop it.
        if legal_abilities and re.sub(r"[^a-z0-9]+", "", name.lower()) not in legal_abilities:
            continue
        if name in seen_abilities:
            continue
        seen_abilities.add(name)
        key = re.sub(r"[^a-z0-9]+", "", name.lower())
        info = championsAbilityDetails.get(key) or abilityDetails.get(key) or {}
        abilities_list.append([info.get("name", name), _champions_pct(r), info.get("desc", "No info.")])

    # Teammates have no usage % in the source data — show rank instead.
    teammates_list = []
    for r in rows_by_cat.get("teammate", []):
        mate = champions_display_name(r.get("name", ""))
        teammates_list.append([mate, "#" + str(r.get("rank", "")), get_pokemon_sprite(mate)])

    natures_list = []
    for r in rows_by_cat.get("stat_alignment", []):
        up, down = r.get("stat_up", ""), r.get("stat_down", "")
        desc = f"+{up} / -{down}" if (up or down) else "Neutral"
        natures_list.append([r.get("name", ""), _champions_pct(r), desc])

    spreads_list = []
    for r in rows_by_cat.get("stat_points", []):
        pts = [
            r.get("hp_points", 0), r.get("attack_points", 0), r.get("defense_points", 0),
            r.get("sp_atk_points", 0), r.get("sp_def_points", 0), r.get("speed_points", 0),
        ]
        label = "/".join(str(p if p != "" else 0) for p in pts)
        spreads_list.append([label, _champions_pct(r)])

    available_months = get_available_months()
    selected_month = available_months[-1] if available_months else get_latest_month()

    trend_dates = [p[0] for p in rank_trend]
    trend_ranks = [p[1] for p in rank_trend]

    index_meta = get_champions_index() or {}

    return {
        "pokemon_names": [
            [disp, display_ranks.get(disp, ""), get_pokemon_sprite(disp), ""]
            for disp in display_names
        ],
        "selected_format": [format_code, formatDisplayNames.get(format_code, format_code)],
        "selected_pokemon": default_pokemon,
        "selected_rating": "0",
        "selected_month": selected_month,
        "available_months": available_months,
        "base_stats": base_stats,
        "pokemon_types": pokemon_types,
        "moves_list": moves_list,
        "teammates_list": teammates_list,
        "items_list": items_list,
        "abilities_list": abilities_list,
        "spreads_list": spreads_list,
        "natures_list": natures_list,
        "evs_list": [[], [], [], [], []],
        "counters_list": [],
        "current_pokemon": [
            default_pokemon, "", display_ranks.get(default_pokemon, "").lstrip("#"),
            get_pokemon_sprite(default_pokemon),
        ],
        "rating_options": [],
        "tera_types_list": [],
        "graph_data": "[[],[],[],[],[],[]]",
        "is_champions": True,
        "is_champions_game": True,
        "champions_slug": folder.lower(),
        "champions_updated": format_champions_updated(index_meta.get("generatedAt")),
        "month_formats": get_formats_for_month(selected_month),
        "trend_months": trend_dates,
        "trend_usage": trend_ranks,
        "trend_gaps": [],
        "trend_kind": "rank",
        "show_trend": len(trend_ranks) >= 2,
        "has_tournament_data": has_top_teams_data(format_code),
        "has_replay_data": False,
        "is_transformed": False,
        "champions_attribution": CHAMPIONS_ATTRIBUTION,
        "champions_attribution_url": CHAMPIONS_ATTRIBUTION_URL,
    }


def calculate_stat_value(base, iv, ev, level, nature_multiplier):
    """Calculate a stat value given parameters.

    The games round down twice: once after the level, once after the nature.
    """
    return math.floor(
        ((2 * base + iv + ev // 4) * level // 100 + 5) * nature_multiplier
    )


def calculate_hp_value(base, iv, ev, level):
    """Calculate HP value."""
    if base == 1:
        return 1  # Shedinja, whatever its level and EVs
    return (2 * base + iv + ev // 4) * level // 100 + level + 10


def _champions_points_as_evs(stat_points):
    """Stat points as the games' formula counts them: 1 for the first point
    (4 EVs) and 2 for each one after it (8 EVs)."""
    return max(2 * stat_points - 1, 0)


def calculate_champions_stat_value(base, stat_points, alignment, level=50):
    """Calculate a stat value for Champions format.

    At level 50, where almost every Champions format is played, this is
    (base + points + 20) x alignment.
    """
    inner = (2 * base + 31 + _champions_points_as_evs(stat_points)) * level // 100
    return math.floor((inner + 5) * alignment)


def calculate_champions_hp_value(base, stat_points, level=50):
    """Calculate HP value for Champions format: base + points + 75 at level 50."""
    if base == 1:
        return 1
    inner = (2 * base + 31 + _champions_points_as_evs(stat_points)) * level // 100
    return inner + level + 10


# The stat each nature raises and the one it lowers; any other is neutral.
NATURE_EFFECTS = {
    "Lonely": ("atk", "def"), "Brave": ("atk", "spe"),
    "Adamant": ("atk", "spa"), "Naughty": ("atk", "spd"),
    "Bold": ("def", "atk"), "Relaxed": ("def", "spe"),
    "Impish": ("def", "spa"), "Lax": ("def", "spd"),
    "Modest": ("spa", "atk"), "Mild": ("spa", "def"),
    "Quiet": ("spa", "spe"), "Rash": ("spa", "spd"),
    "Calm": ("spd", "atk"), "Gentle": ("spd", "def"),
    "Sassy": ("spd", "spe"), "Careful": ("spd", "spa"),
    "Timid": ("spe", "atk"), "Hasty": ("spe", "def"),
    "Jolly": ("spe", "spa"), "Naive": ("spe", "spd"),
}


def calculate_spread_stats(base_list, nature, evs, format_code):
    """A spread's final stats in a format, and the IVs they assume.

    Smogon's spreads carry no IVs. Perfect ones are assumed, except that a
    nature that lowers Speed with no Speed EVs means a Trick Room set.
    """
    level = battle_rules.level(format_code)
    raised, lowered = NATURE_EFFECTS.get(nature, ("", ""))
    champions = is_champions_format(format_code)
    best_iv = 31
    if battle_rules.generation(format_code) <= 2:
        # DVs go up to 15, each worth 2 IVs, and SpA and SpD share their EVs.
        best_iv = 30
        evs = [*evs[:4], evs[3], *evs[5:]]
    ivs = {stat: best_iv for stat in STAT_KEYS}
    if not champions and lowered == "spe" and evs[5] == 0:
        ivs["spe"] = 0
    stats = {}
    for stat, base, ev in zip(STAT_KEYS, base_list, evs):
        multiplier = 1.1 if stat == raised else 0.9 if stat == lowered else 1.0
        if champions:
            stats[stat] = (
                calculate_champions_hp_value(base, ev, level) if stat == "hp"
                else calculate_champions_stat_value(base, ev, multiplier, level)
            )
        else:
            stats[stat] = (
                calculate_hp_value(base, ivs[stat], ev, level) if stat == "hp"
                else calculate_stat_value(base, ivs[stat], ev, level, multiplier)
            )
    return stats, ivs


# What Showdown has since renamed or dropped, as older files have it.
_RENAMED_MOVES = {"vicegrip": "visegrip"}
_DROPPED_ITEMS = {"energypowder": {"name": "Energy Powder"}}


def find_out_of_place(key):
    """An item, ability or move that its own list does not have. In a few
    formats they trade places: Fortemons holds moves as items, Trademarked has
    moves for abilities, and in Pokemoves a Pokémon is a move. None if it is in
    no list, as an empty slot is."""
    for known in (itemDetails, abilityDetails, moveDetails, pokedexEntries, _DROPPED_ITEMS):
        if key in known:
            return known[key]
    return None


def total_teams(pokemon_data):
    """How many teams had a Pokémon, which is what 100% stands for. At a high
    rating a team counts for less than one, so a rare Pokémon's can add up to
    less than one as well."""
    return sum(pokemon_data.get("Abilities", {"Unknown": 1}).values()) or 1


def compile_top_data(pokemon_data, pokemon_name, category, format_code="", base_stats=[]):
    """Compile and return the requested category data for a given Pokémon."""
    if not pokemon_data:
        return []

    # Branch for 'Stats' and 'Types'
    if category in ["Stats", "Types"]:
        matched_name = dex_key(pokemon_name)
        if not matched_name:
            return []
        entry = pokedexEntries[matched_name]
        if format_code:
            entry = battle_rules.species(matched_name, entry, format_code)
        if category == "Stats":
            stats = entry["baseStats"]
            return [stats[k] for k in ["hp", "atk", "def", "spa", "spd", "spe"]]
        return entry["types"]

    # Branch for 'Natures'
    if category == "Natures":
        nature_info = {
            "Adamant": "+Atk / -SpA", "Brave": "+Atk / -Spe",
            "Lonely": "+Atk / -Def", "Naughty": "+Atk / -SpD",
            "Bold": "+Def / -Atk", "Relaxed": "+Def / -Spe",
            "Impish": "+Def / -SpA", "Lax": "+Def / -SpD",
            "Modest": "+SpA / -Atk", "Quiet": "+SpA / -Spe",
            "Mild": "+SpA / -Def", "Rash": "+SpA / -SpD",
            "Calm": "+SpD / -Atk", "Sassy": "+SpD / -Spe",
            "Gentle": "+SpD / -Def", "Careful": "+SpD / -SpA",
            "Timid": "+Spe / -Atk", "Hasty": "+Spe / -Def",
            "Jolly": "+Spe / -SpA", "Naive": "+Spe / -SpD",
            "Hardy": "Neutral", "Docile": "Neutral",
            "Serious": "Neutral", "Bashful": "Neutral", "Quirky": "Neutral",
        }
        nature_weights = {}
        # Early usage stats expose a direct "Natures" field (lowercase keys)
        # before full "Spreads" data is available; prefer it when present.
        direct_natures = pokemon_data.get("Natures", {})
        if direct_natures:
            for nature, weight in direct_natures.items():
                normalized = nature.capitalize()
                nature_weights[normalized] = (
                    nature_weights.get(normalized, 0) + weight
                )
        else:
            for spread_key, weight in pokemon_data.get("Spreads", {}).items():
                nature = spread_key.split(":")[0]
                nature_weights[nature] = nature_weights.get(nature, 0) + weight
        total_weight = total_teams(pokemon_data)
        sorted_natures = sorted(
            nature_weights.keys(), key=lambda x: nature_weights[x], reverse=True
        )[:10]
        return [
            [
                n,
                "{:.3f}".format(round(nature_weights[n] / total_weight * 100, 3)),
                nature_info.get(n, ""),
            ]
            for n in sorted_natures
        ][:10]

    # Branch for 'Graph'
    if category == "Graph":
        graph_stats = {stat: {} for stat in STAT_KEYS}
        spreads = pokemon_data.get("Spreads", {})
        total_weight = total_teams(pokemon_data)
        for spread, weight in spreads.items():
            nature, ev_text = spread.split(":")[:2]
            stats, _ = calculate_spread_stats(
                base_stats, nature, list(map(int, ev_text.split("/"))), format_code
            )
            for stat, value in stats.items():
                graph_stats[stat][value] = graph_stats[stat].get(value, 0) + weight
        sorted_graph = []
        for stat in ["hp", "atk", "def", "spa", "spd", "spe"]:
            sorted_values = sorted(
                graph_stats[stat].items(), key=lambda x: x[1], reverse=True
            )
            sorted_graph.append(
                [
                    [val, graph_stats[stat][val] / total_weight * 100]
                    for val, _ in sorted_values
                ]
            )
        if sorted_graph == []:
            return json.dumps([])
        return json.dumps(sorted_graph, separators=(",", ":"))

    # Branch for 'Moves'
    if category == "Moves":
        moves = pokemon_data.get("Moves", {})
        total_weight = total_teams(pokemon_data)
        sorted_moves = sorted(moves.keys(), key=lambda m: moves[m], reverse=True)[:10]
        result = []
        for move in sorted_moves:
            usage_percent = "{:.3f}".format(round(moves[move] / total_weight * 100, 3))
            move_info = format_move_info(move, format_code)
            out_of_place = None if move_info else find_out_of_place(move)
            if out_of_place:
                result.append([
                    out_of_place["name"], usage_percent, out_of_place.get("desc", "No info.")])
                continue
            move_info = move_info or {
                "name": "Nothing",
                "type": "",
                "category": "",
                "basePower": "N/A",
                "accuracy": "N/A",
                "priority": 0,
                "desc": "No info.",
            }
            move_text = (
                f"{move_info.get('type', '')} ({move_info.get('category', '')})\n"
                f"Base Power: "
                f"{'N/A' if move_info.get('basePower', 'N/A') == 0 else move_info.get('basePower', 'N/A')}\n"
                f"Accuracy: "
                f"{'N/A' if move_info.get('accuracy', 'N/A') is True else move_info.get('accuracy', 'N/A')}\n"
                f"Priority: {move_info.get('priority', 0)}\n"
                f"{move_info.get('desc', 'No info.')}"
            )
            result.append([move_info.get("name", "Nothing"), usage_percent, move_text])
        return result

    # Branch for 'Teammates'
    if category == "Teammates":
        # "empty" is a slot without a Pokémon.
        teammates = {
            mate: times for mate, times in pokemon_data.get("Teammates", {}).items()
            if mate != "empty"
        }
        total_weight = total_teams(pokemon_data)
        # Hot Fix for Teammmate Usage
        if total_weight < sum(teammates.values()) / 6:
            total_weight = sum(teammates.values()) / 6
        sorted_teammates = sorted(
            teammates.keys(), key=lambda x: teammates[x], reverse=True
        )[:10]
        return [
            [
                poke,
                "{:.3f}".format(round(teammates[poke] / total_weight * 100, 3)),
                get_pokemon_sprite(poke),
            ]
            for poke in sorted_teammates
        ]

    # Branch for 'Items'
    if category == "Items":
        items = pokemon_data.get("Items", {})
        total_weight = sum(items.values()) or 1
        sorted_items = sorted(items.keys(), key=lambda x: items[x], reverse=True)[:10]
        result = []
        for item in sorted_items:
            info = itemDetails.get(item) or find_out_of_place(item) or {"name": "Nothing"}
            result.append([
                info["name"],
                "{:.3f}".format(round(items[item] / total_weight * 100, 3)),
                info.get("desc", "No info."),
                divmod(info.get("spritenum", 0), 16),
            ])
        return result

    # Branch for 'Abilities'
    if category == "Abilities":
        abilities_source = championsAbilityDetails if is_champions_format(format_code) else abilityDetails
        abilities = pokemon_data.get("Abilities", {})
        total_weight = sum(abilities.values()) or 1
        sorted_abilities = sorted(
            abilities.keys(), key=lambda x: abilities[x], reverse=True
        )[:10]
        result = []
        for ability in sorted_abilities:
            info = abilities_source.get(ability) or find_out_of_place(ability) or {"name": "Nothing"}
            result.append([
                info["name"],
                "{:.1f}".format(round(abilities[ability] / total_weight * 100, 1)),
                info.get("desc", "No info."),
            ])
        return result

    # Branch for 'Spreads'
    if category == "Spreads":
        spreads = pokemon_data.get("Spreads", {})
        total_spread_weight = sum(spreads.values()) or 1
        sorted_spreads = sorted(
            spreads.keys(), key=lambda s: spreads[s], reverse=True
        )[:15]
        return [
            [s, "{:.3f}".format(round(spreads[s] / total_spread_weight * 100, 3))]
            for s in sorted_spreads
        ]

    # Branch for 'EVs'
    if category == "EVs":
        # Initialize dictionary for EVs by category.
        ev_data = {"atk": {}, "spa": {}, "spe": {}, "hp_def": {}, "hp_spd": {}}
        spreads = pokemon_data.get("Spreads", {})
        total_count = total_teams(pokemon_data)
        # Define nature lists.
        attack_natures = ["Naughty", "Adamant", "Lonely", "Brave"]
        defense_natures = ["Bold", "Relaxed", "Impish", "Lax"]
        sattack_natures = ["Modest", "Mild", "Quiet", "Rash"]
        sdefense_natures = ["Calm", "Gentle", "Sassy", "Careful"]
        speed_natures = ["Timid", "Hasty", "Jolly", "Naive"]
        attack_natures_m = ["Bold", "Timid", "Modest", "Calm"]
        defense_natures_m = ["Lonely", "Hasty", "Mild", "Gentle"]
        sattack_natures_m = ["Adamant", "Impish", "Jolly", "Careful"]
        sdefense_natures_m = ["Naughty", "Lax", "Naive", "Rash"]
        speed_natures_m = ["Brave", "Relaxed", "Quiet", "Sassy"]
        for spread in spreads:
            parts = spread.split(":")
            nature = parts[0]
            evs = parts[1].split("/")
            weight = spreads[spread]
            pa = "+" if nature in attack_natures else ""
            pd = "+" if nature in defense_natures else ""
            psa = "+" if nature in sattack_natures else ""
            psd = "+" if nature in sdefense_natures else ""
            pse = "+" if nature in speed_natures else ""
            if nature in attack_natures_m:
                pa = "-"
            if nature in defense_natures_m:
                pd = "-"
            if nature in sattack_natures_m:
                psa = "-"
            if nature in sdefense_natures_m:
                psd = "-"
            if nature in speed_natures_m:
                pse = "-"
            key_atk = evs[1] + pa + " Atk"
            key_spa = evs[3] + psa + " SpA"
            key_spe = evs[5] + pse + " Spe"
            key_hp_def = evs[0] + " HP / " + evs[2] + pd + " Def"
            key_hp_spd = evs[0] + " HP / " + evs[4] + psd + " SpD"
            ev_data["atk"][key_atk] = ev_data["atk"].get(key_atk, 0) + weight
            ev_data["spa"][key_spa] = ev_data["spa"].get(key_spa, 0) + weight
            ev_data["spe"][key_spe] = ev_data["spe"].get(key_spe, 0) + weight
            ev_data["hp_def"][key_hp_def] = (
                ev_data["hp_def"].get(key_hp_def, 0) + weight
            )
            ev_data["hp_spd"][key_hp_spd] = (
                ev_data["hp_spd"].get(key_hp_spd, 0) + weight
            )
        # Now sort each category and calculate percentages.
        sorted_ev = [[], [], [], [], []]
        sorted_ev[0] = sorted(
            ev_data["atk"].keys(), key=lambda x: ev_data["atk"][x], reverse=True
        )
        sorted_ev[0] = [
            [
                stat,
                "{:.3f}".format(round(ev_data["atk"][stat] / total_count * 100, 3)),
            ]
            for stat in sorted_ev[0]
        ][:15]
        sorted_ev[1] = sorted(
            ev_data["spa"].keys(), key=lambda x: ev_data["spa"][x], reverse=True
        )
        sorted_ev[1] = [
            [
                stat,
                "{:.3f}".format(round(ev_data["spa"][stat] / total_count * 100, 3)),
            ]
            for stat in sorted_ev[1]
        ][:15]
        sorted_ev[2] = sorted(
            ev_data["spe"].keys(), key=lambda x: ev_data["spe"][x], reverse=True
        )
        sorted_ev[2] = [
            [
                stat,
                "{:.3f}".format(round(ev_data["spe"][stat] / total_count * 100, 3)),
            ]
            for stat in sorted_ev[2]
        ][:15]
        sorted_ev[3] = sorted(
            ev_data["hp_def"].keys(), key=lambda x: ev_data["hp_def"][x], reverse=True
        )
        sorted_ev[3] = [
            [
                stat,
                "{:.3f}".format(round(ev_data["hp_def"][stat] / total_count * 100, 3)),
            ]
            for stat in sorted_ev[3]
        ][:15]
        sorted_ev[4] = sorted(
            ev_data["hp_spd"].keys(), key=lambda x: ev_data["hp_spd"][x], reverse=True
        )
        sorted_ev[4] = [
            [
                stat,
                "{:.3f}".format(round(ev_data["hp_spd"][stat] / total_count * 100, 3)),
            ]
            for stat in sorted_ev[4]
        ][:15]
        return sorted_ev

    # Branch for 'Tera Types'
    if category == "Tera Types":
        tera_types = pokemon_data.get("Tera Types", {})
        total_tera_types_weight = sum(tera_types.values()) or 1
        sorted_tera_types = sorted(
            tera_types.keys(), key=lambda s: tera_types[s], reverse=True
        )[:15]
        return [
            [
                t.capitalize(),
                "{:.3f}".format(
                    round(tera_types[t] / total_tera_types_weight * 100, 3)
                ),
            ]
            for t in sorted_tera_types
        ]

    # Branch for 'Checks and Counters'
    if category == "Checks and Counters":
        unfiltered_counters = pokemon_data.get("Checks and Counters", {})
        # Normalize: remote data uses [n, p, d] lists, local uses {"n", "p", "d"} dicts
        normalized = {}
        for key, value in unfiltered_counters.items():
            if isinstance(value, list):
                normalized[key] = {"n": value[0], "p": value[1], "d": value[2]}
            else:
                normalized[key] = value
        filtered_counters = {
            key: value
            for key, value in normalized.items()
            if value['d'] < 0.01 and value['p'] > 0.5
        }
        sorted_counters = sorted(
            filtered_counters.keys(), key=lambda x: filtered_counters[x]['p'], reverse=True
        )[:10]
        return [
            [
                poke,
                "{:.3f}".format(round(filtered_counters[poke]['p'] * 100, 3)),
                get_pokemon_sprite(poke),
            ]
            for poke in sorted_counters
        ]

    # Default branch:
    total_weight = total_teams(pokemon_data)
    sorted_keys = sorted(
        pokemon_data.keys(),
        key=lambda key: (
            pokemon_data[key]
            if isinstance(pokemon_data[key], (int, float))
            else 0
        ),
        reverse=True,
    )[:10]
    return [
        [
            key,
            "{:.3f}".format(
                round(pokemon_data[key] / total_weight * 100, 3)
            ),
        ]
        for key in sorted_keys
    ]


def compile_pokemon_details(poke_data, pokemon_name, format_code):
    """Everything the usage page shows of one Pokémon in a format."""
    base_stats = compile_top_data(poke_data, pokemon_name, "Stats", format_code)
    return {
        "base_stats": base_stats,
        "pokemon_types": compile_top_data(poke_data, pokemon_name, "Types", format_code),
        "moves_list": compile_top_data(poke_data, pokemon_name, "Moves", format_code),
        "teammates_list": compile_top_data(poke_data, pokemon_name, "Teammates"),
        "items_list": compile_top_data(poke_data, pokemon_name, "Items"),
        "abilities_list": compile_top_data(
            poke_data, pokemon_name, "Abilities", format_code
        ),
        "spreads_list": compile_top_data(poke_data, pokemon_name, "Spreads"),
        "natures_list": compile_top_data(poke_data, pokemon_name, "Natures"),
        "evs_list": compile_top_data(poke_data, pokemon_name, "EVs"),
        "counters_list": compile_top_data(
            poke_data, pokemon_name, "Checks and Counters"
        ),
        "tera_types_list": compile_top_data(poke_data, pokemon_name, "Tera Types"),
        "graph_data": compile_top_data(
            poke_data, pokemon_name, "Graph", format_code, base_stats
        ),
    }


def prepared_ratings(format_code, month):
    """The ratings of a past format in its last busy month, which is prepared
    (past_formats.py), and [] for any other month."""
    return [] if is_local_month(month) else past_formats.ratings(format_code, month)


def prepared_pokemon_details(payload):
    """The same, from a past format's pack (past_formats.look_up)."""
    details = {field: payload[field] for field in mobile_api.POKEMON_FIELDS}
    graph = payload.get(mobile_api.GRAPH_FIELD) or [[] for _ in STAT_KEYS]
    details["graph_data"] = json.dumps(graph, separators=(",", ":"))
    return details


def get_pokemon_sprite(pokemon_name):
    """Return sprite coordinates as a tuple (row, col) for a given PokAcmon name."""
    word = pokemon_name.lower()
    word = re.sub(r"[^a-z0-9]+", "", word)
    word = _RENAMED_POKEMON.get(word, word)
    if word in spriteIndex.keys():
        sprite_num = spriteIndex[word]
    elif word in pokedexEntries.keys():
        sprite_num = pokedexEntries[word].get("num", 0)
    else:
        return (0, 0)
    return divmod(sprite_num, 12)


load_all_data()
build_mega_item_lookup()
# Rebuild the Limitless cache in the background after (re)start; dyno
# restarts wipe the disk cache, so don't make the first visitor wait.
#
# MUNCHSTATS_NO_WARM is for tools that import this module to reuse its data
# layer rather than to serve traffic -- build_packs.py spawns a worker per core,
# and without this each one would start its own Limitless and VGCPastes fetch.
if os.environ.get("MUNCHSTATS_NO_WARM") != "1":
    limitless_stats.warm_cache_async(pokedexEntries)
    vgcpastes.warm_cache_async()
    threading.Thread(target=past_formats.index, daemon=True).start()


@app.route("/robots.txt")
def robots_txt():
    return app.send_static_file("robots.txt")


@app.route("/about/")
def about():
    return render_template("about.html")


# Bumped by hand whenever the policy text below materially changes -- Play
# Console and the app both link here, and the date is what tells a reader
# (and a reviewer) which version they're looking at.
PRIVACY_LAST_UPDATED = datetime(2026, 12, 31)


@app.route("/privacy/")
def privacy():
    return render_template("privacy.html",
                           privacy_updated=format_date(PRIVACY_LAST_UPDATED, "long"))


def compile_page_data(format_code, rating_threshold="", pokemon_name="", month=None,
                      include_species_list=True):
    """Resolve parameters and compile all data needed for a Pokemon page.

    include_species_list=False drops the pokemon_names sidebar list from the
    result. The mobile API serves that list from its own /index endpoint once
    per format instead of repeating it in every detail response, and building
    it costs a sprite lookup and a trend scan per species -- ~850 of each on
    the national dex formats -- so skipping it saves the work, not just the
    bytes. Web callers leave it on.
    """
    if month is None:
        month = get_latest_month()

    # Get formats available for this month
    month_formats = get_formats_for_month(month)
    month_format_codes = {f[0] for f in month_formats}
    if format_code not in month_format_codes:
        none_unless_late(month)  # not before taking another format instead

    default_format = DEFAULT_META
    chosen_format = format_code if format_code in month_format_codes else default_format
    # Fall back further if default isn't in this month either. The in-game
    # Champions entries lead every month's list but carry no ladder rating
    # cutoffs, so picking one here returns no data and bounces the request back
    # to the current month -- skip them and take a real ladder format, which the
    # list orders newest generation first.
    if chosen_format not in month_format_codes and month_formats:
        ladder = [f[0] for f in month_formats if not is_champions_game_format(f[0])]
        if ladder:
            chosen_format = ladder[0]
    display_name = formatDisplayNames.get(chosen_format, chosen_format)
    selected_format = [chosen_format, display_name]

    prepared = prepared_ratings(chosen_format, month)
    rating_options = prepared or get_valid_rating_thresholds(chosen_format, month)
    if not rating_options:
        return none_unless_late(month)

    chosen_rating = (
        rating_threshold if rating_threshold in rating_options else rating_options[-1]
    )

    def choose(names):
        """The Pokémon asked for, or the most used one."""
        asked = pokemon_name and pokemon_name != "No Pokemon"
        return asked and fuzzy_match(pokemon_name, names) or names[0]

    # Every Pokémon's usage in percent, the most used first
    found = prepared and past_formats.look_up(chosen_format, month, chosen_rating, choose)
    if found:
        usage, default_pokemon, payload = found
    else:
        index_data = fetch_index_data(chosen_format, chosen_rating, month)
        if not index_data or not index_data.get("pokemon"):
            return none_unless_late(month)
        pokemon_index = index_data["pokemon"]
        usage = {
            name: round(pokemon_index[name]["usage"] * 100, 2)
            for name in sorted(
                pokemon_index, key=lambda name: pokemon_index[name]["usage"], reverse=True
            )
        }
        default_pokemon = choose(list(usage))
    sorted_pokemon = list(usage)

    if default_pokemon == "":
        return none_unless_late(month)

    # Load individual pokemon data
    if found:
        details = prepared_pokemon_details(payload)
    else:
        poke_data = fetch_pokemon_data(chosen_format, chosen_rating, default_pokemon, month)
        if not poke_data:
            return none_unless_late(month)
        details = compile_pokemon_details(poke_data, default_pokemon, chosen_format)

    current_pokemon_data = [
        default_pokemon,
        usage[default_pokemon],
        sorted_pokemon.index(default_pokemon) + 1,
        get_pokemon_sprite(default_pokemon),
    ]

    # Load trend data
    trend_data = load_trend_data(chosen_format, chosen_rating)
    trend_months = []
    trend_usage = []
    trend_gaps = []
    trend_pokemon = {}
    if trend_data:
        trend_gaps = trend_data["gaps"]
        trend_pokemon = trend_data.get("pokemon", {})
        pokemon_trend = trend_pokemon.get(default_pokemon)
        if pokemon_trend:
            trend_months = trend_data["months"]
            trend_usage = pokemon_trend

    def get_trend_direction(name):
        """Return 'up', 'down', 'same', or '' based on the last two months the
        format was played in."""
        vals = trend_pokemon.get(name)
        if not vals:
            return ""
        non_null_idxs = [i for i, v in enumerate(vals) if v is not None]
        if len(non_null_idxs) < 2:
            return ""
        # Between its first and last month, one without the Pokemon counts as
        # 0, and one without the format does not count.
        first, last = non_null_idxs[0], non_null_idxs[-1]
        recent = [
            v or 0 for i, v in enumerate(vals)
            if first <= i <= last and i not in trend_gaps
        ]
        if len(recent) < 2:
            return ""
        if recent[-1] > recent[-2]:
            return "up"
        elif recent[-1] < recent[-2]:
            return "down"
        return "same"

    return {
        "pokemon_names": [
            [
                name,
                "{:.2f}".format(usage[name]),
                get_pokemon_sprite(name),
                get_trend_direction(name) if month == get_latest_month() else "",
            ]
            for name in sorted_pokemon
        ] if include_species_list else [],
        "selected_format": selected_format,
        "selected_pokemon": default_pokemon,
        "selected_rating": chosen_rating,
        "selected_month": month,
        "available_months": get_available_months(),
        **details,
        "current_pokemon": current_pokemon_data,
        "rating_options": rating_options,
        "is_champions": is_champions_format(chosen_format),
        "is_champions_game": False,
        "battle_rules": battle_rules.summary(chosen_format),
        "month_formats": month_formats,
        "trend_months": trend_months,
        "trend_usage": trend_usage,
        "trend_gaps": trend_gaps,
        "trend_kind": "usage",
        "show_trend": sum(1 for v in trend_usage if v is not None and v > 0) >= 2,
        "has_tournament_data": has_top_teams_data(chosen_format),
        "has_replay_data": chosen_format in REPLAY_FORMATS,
        "is_transformed": is_form_not_in_replays(default_pokemon),
    }


@app.route("/calc/")
@app.route("/calc/<format_code>/")
@app.route("/calc/<format_code>/<rating_threshold>/")
def calc_page(format_code="", rating_threshold=""):
    # The damage calc isn't available for in-game Champions data — send the
    # user to that format's usage page instead.
    if is_champions_game_format(format_code):
        return redirect(url_for(
            "display_pokemon_page", format_code=format_code,
            rating_threshold="0", pokemon_name="",
        ))
    month = request.args.get("month", None)
    data = compile_page_data(format_code or DEFAULT_META, rating_threshold, "", month)
    if data is None:
        return redirect(url_for("calc_page", format_code=DEFAULT_META, rating_threshold="0"))
    # A month fallback inside compile_page_data can still land on an in-game
    # format when the default meta is missing for that month.
    if is_champions_game_format(data["selected_format"][0]):
        return redirect(url_for("calc_page", format_code=DEFAULT_META, rating_threshold="0"))

    # The in-game Champions formats publish stats and natures separately, so the
    # calc can't pair them into a usable spread — keep them out of the picker.
    calc_formats = [
        fmt for fmt in data["month_formats"] if not is_champions_game_format(fmt[0])
    ]
    calc_format_ratings = {
        fmt[0]: get_valid_rating_thresholds(fmt[0], data["selected_month"])
        for fmt in calc_formats
    }
    data["pokemon_names"] = _calc_picker_names(
        data["selected_format"][0], data["selected_rating"],
        data["selected_month"], data["pokemon_names"],
    )
    return render_template(
        "index.html",
        **data,
        availableFormats=calc_formats,
        calc_only=True,
        calc_format_ratings=calc_format_ratings,
    )


@app.route("/<format_code>/<rating_threshold>/<pokemon_name>")
@app.route("/<format_code>/<rating_threshold>/")
@app.route("/<format_code>/")
def display_pokemon_page(format_code, rating_threshold="", pokemon_name=""):
    if is_champions_game_format(format_code):
        # Send legacy /championsdoubles/0/x URLs to the clean /champions/... path.
        slug = CHAMPIONS_GAME_FORMATS[format_code].lower()
        return redirect(url_for("champions_page", fmt=slug, pokemon_name=pokemon_name))
    month = page_month(format_code)
    data = compile_page_data(format_code, rating_threshold, pokemon_name, month)
    if data is None:
        return redirect(
            url_for(
                "display_pokemon_page",
                format_code=DEFAULT_META,
                rating_threshold="0",
                pokemon_name="",
            )
        )

    # Redirect if parameters were corrected (not on homepage)
    if request.path != "/" and (
        data["selected_format"][0] != format_code
        or data["selected_rating"] != rating_threshold
        or data["selected_pokemon"] != pokemon_name
    ):
        redirect_args = {
            "format_code": data["selected_format"][0],
            "rating_threshold": data["selected_rating"],
            "pokemon_name": data["selected_pokemon"],
        }
        if month and month != get_latest_month():
            redirect_args["month"] = month
        return redirect(url_for("display_pokemon_page", **redirect_args))

    # Pokemon deep links get a generated stat card as link-preview image
    og = {}
    if request.path != "/" and data.get("selected_pokemon"):
        og = {
            "og_image": url_for(
                "og_card_png",
                format_code=data["selected_format"][0],
                rating_threshold=data["selected_rating"],
                pokemon_name=data["selected_pokemon"],
                month=month if month and month != get_latest_month() else None,
                v=OG_CARD_REV, _external=True,
            ),
            "og_card": "summary_large_image",
        }

    return render_template("index.html", **add_format_lists(data), **og)


# Slug (doubles/singles) -> app format code, for the clean /champions/ URLs.
CHAMPIONS_SLUG_TO_FORMAT = {
    CHAMPIONS_GAME_FORMATS[code].lower(): code for code in CHAMPIONS_GAME_FORMATS
}


@app.route("/champions/")
@app.route("/champions/<fmt>/")
@app.route("/champions/<fmt>/<pokemon_name>")
def champions_page(fmt="doubles", pokemon_name=""):
    """Clean, bookmarkable URLs for the Pokémon Champions in-game data."""
    format_code = CHAMPIONS_SLUG_TO_FORMAT.get(fmt.lower())
    if not format_code:
        return redirect(url_for("champions_page", fmt="doubles"))
    data = compile_champions_page_data(format_code, pokemon_name)
    if data is None:
        # No capture to show, which is a restart while GitHub is out of reach.
        # The ladder pages come with the deploy, so they still work; this page
        # would only send the visitor back to itself.
        return redirect(url_for(
            "display_pokemon_page", format_code=DEFAULT_META, rating_threshold="0",
        ))
    # Redirect to the canonical URL when the Pokémon was defaulted/corrected.
    # Not on the homepage, which renders this format in place at "/".
    if request.path != "/" and data["selected_pokemon"] != pokemon_name:
        return redirect(url_for(
            "champions_page", fmt=fmt.lower(), pokemon_name=data["selected_pokemon"],
        ))
    og = {}
    if request.path != "/":
        og = {
            "og_image": url_for(
                "og_card_champions", fmt=fmt.lower(),
                pokemon_name=data["selected_pokemon"],
                v=OG_CARD_REV, _external=True,
            ),
            "og_card": "summary_large_image",
        }
    return render_template("index.html", **add_format_lists(data), **og)


@lru_cache(maxsize=2)
def _champions_release_pool(month):
    """Species seen in any Champions format in a given month, {key: name}.

    The Showdown dex still marks shipped Champions Megas as isNonstandard
    "Future", so play anywhere in the game is the only release signal there is.
    A few hundred names per month, so caching two of them is cheap.
    """
    names = {}
    if not is_local_month(month):
        return names
    root = os.path.join(DATA_DIRECTORY, month)
    for fmt in os.listdir(root):
        if not is_champions_format(fmt) or not os.path.isdir(os.path.join(root, fmt)):
            continue
        index = (fetch_index_data(fmt, "0", month) or {}).get("pokemon") or {}
        names.update((species_key(k), k) for k in index)
    return names


def _species_pool(format_code, rating, month, current_names):
    """Species that exist in this format, {key: name as the stats have it}.

    Smogon cuts each rating tier independently, so a form can be listed at 1760
    and missing from the unrestricted tier — the pool is the union of the tier
    being viewed and the unrestricted one. Remote months would have to download
    a whole chaos file to add the latter, so they get the viewed tier alone.
    """
    pool = {species_key(name): name for name in current_names}
    if not is_local_month(month):
        return pool
    if str(rating) != "0":
        index = (fetch_index_data(format_code, "0", month) or {}).get("pokemon") or {}
        pool = {**{species_key(k): k for k in index}, **pool}
    if is_champions_format(format_code):
        pool = {**_champions_release_pool(month), **pool}
    return pool


# Shown in the calc's Pokémon picker for entries with no usage at the chosen
# rating. Anything non-numeric here also suppresses the "%" suffix client-side.
CALC_NO_DATA_USAGE = "-"


def _calc_picker_names(format_code, rating, month, pokemon_names):
    """Fold the unrestricted tier's roster into a rating-filtered picker list.

    A Pokémon that only saw play below the chosen rating is otherwise
    unreachable in the calc; it gets listed with a dash for usage instead, and
    compile_calc_data serves it from the pokedex.
    """
    if str(rating) == "0" or not is_local_month(month):
        return pokemon_names
    index = (fetch_index_data(format_code, "0", month) or {}).get("pokemon") or {}
    listed = {row[0].lower() for row in pokemon_names}
    extra = sorted((n for n in index if n.lower() not in listed), key=str.lower)
    return pokemon_names + [
        [name, CALC_NO_DATA_USAGE, get_pokemon_sprite(name), ""] for name in extra
    ]


def _ratings_with_data(format_code, pokemon_name, month):
    """Rating tiers (ascending, as strings) whose index lists this Pokémon."""
    if not is_local_month(month):
        return []
    key = pokemon_name.lower()
    found = []
    for tier in get_valid_rating_thresholds(format_code, month):
        index = (fetch_index_data(format_code, tier, month) or {}).get("pokemon") or {}
        if any(k.lower() == key for k in index):
            found.append(tier)
    return found


def _filter_forme_order(forme_order_raw, base_entry, species_pool, format_code):
    """Keep forms that have usage data OR differ mechanically from the base form.
    Exclude Illegal-tier forms (unreleased) unless in Champions format.

    Names are spelled as in the stats where those have them, like the name of
    the Pokémon itself, so the page finds it in this list."""
    champions = is_champions_format(format_code)
    old_generation = battle_rules.generation(format_code) < battle_rules.CURRENT_GENERATION
    result = []
    # Showdown repeats a form that exists with two abilities (Zygarde-10%).
    for position, f in enumerate(dict.fromkeys(forme_order_raw)):
        dex_key = species_key(f)
        if dex_key in species_pool:
            result.append(species_pool[dex_key])
            continue
        entry = battle_rules.species(dex_key, pokedexEntries.get(dex_key, {}), format_code)
        if not entry:
            continue
        # The base form always stays. It is what the distinctness test below
        # compares against, so that test can never keep it, and without it
        # there is no way back from Lucario-Mega to Lucario in a tier where
        # only the Mega saw play.
        if position == 0 and not entry.get("baseSpecies"):
            result.append(f)
            continue
        # Tiers describe the current generation. Before it, ask whether the form
        # existed yet: no Alolan Raichu in Gen 3, but every Mega in Gen 6.
        if old_generation:
            if not battle_rules.exists(entry, format_code):
                continue
        elif not champions and entry.get("tier") == "Illegal":
            continue
        # "Future" marks a forme Showdown knows about but no game has released
        # yet (Lucario-Mega-Z). Once it ships it picks up usage data and comes
        # back through the pool check above.
        if entry.get("isNonstandard") == "Future":
            continue
        # Ogerpon's Terastallized formes belong to the Tera toggle, not to a
        # picker that is supposed to list what you can bring to the match.
        if entry.get("forme", "").endswith("-Tera"):
            continue
        # Different stats or typing means a different damage roll, so the form
        # is worth offering even with no usage behind it. Cosmetic forms
        # (Vivillon patterns, Alcremie flavours) match on both and are dropped.
        if _forme_differs(entry, base_entry):
            result.append(f)
    return result


def _forme_differs(entry, base_entry):
    """True if a forme differs from its base species in base stats or typing."""
    if not base_entry:
        return bool(entry.get("baseStats"))
    return any(
        entry.get(field) and entry.get(field) != base_entry.get(field)
        for field in ("baseStats", "types")
    )


def _index_lookup(pokemon_index, name):
    """The usage-index key that names this species, or None."""
    key = species_key(name)
    return next((k for k in pokemon_index if species_key(k) == key), None)


def _battle_only_origins(dex_entry):
    """Species a forme can only ever appear as a mid-battle transformation of.

    Aegislash-Blade and Aegislash are one Pokémon as far as teambuilding goes,
    so Showdown records the pair under a single usage line — the origin's.
    """
    origin = dex_entry.get("battleOnly")
    if not origin:
        return []
    return [origin] if isinstance(origin, str) else list(origin)


def _neutral_spread(base_list, format_code):
    """A 0-EV, neutral-nature spread, shaped like the ones built from usage data.

    Something has to stand in when a Pokémon has no spreads at this rating: a
    defender with all-zero stats takes absurd damage, which reads as a calc bug.
    Gens 1 and 2 have no limit on EVs, so there the neutral set has them all.
    """
    ev = 252 if battle_rules.generation(format_code) <= 2 else 0
    evs = [ev] * 6
    stats, ivs = calculate_spread_stats(base_list, "Hardy", evs, format_code)
    return {
        "spread": "Hardy:" + "/".join(map(str, evs)),
        "nature": "Hardy",
        "evs": dict(zip(STAT_KEYS, evs)),
        "ivs": ivs,
        "weight": 1.0,
        "stats": stats,
    }


def _pokedex_only_calc_data(format_code, rating, month, dex_entry, pokemon_index):
    """Calc payload for a Pokémon with no usage line to draw on.

    Base stats and typing come from the pokedex; the spread is a neutral
    placeholder so the defender has real HP and defenses instead of zeros.
    """
    dex_key = species_key(dex_entry.get("name", ""))
    dex_entry = battle_rules.species(dex_key, dex_entry, format_code)
    generation = battle_rules.generation(format_code)
    species_pool = _species_pool(format_code, rating, month, pokemon_index)
    display_name = species_pool.get(dex_key) or dex_entry.get("name", "")
    base_stats_dict = dex_entry.get("baseStats", {})
    pokemon_types = dex_entry.get("types", ["Normal"])
    pokemon_weightkg = dex_entry.get("weightkg", 0)
    # Abilities arrived in Gen 3.
    dex_abilities = dex_entry.get("abilities", {}) if generation >= 3 else {}
    all_abilities = [{"name": v, "usage": 0} for v in dex_abilities.values() if v]
    champions = is_champions_format(format_code)
    # Build formeOrder from base species, filtered to mechanically distinct forms
    base_species = dex_entry.get("baseSpecies", "")
    base_dex_key = species_key(base_species) if base_species else None
    base_dex = pokedexEntries.get(base_dex_key, {}) if base_dex_key else {}
    forme_base_entry = (
        battle_rules.species(base_dex_key, base_dex, format_code) if base_dex else dex_entry
    )
    forme_order_raw = base_dex.get("formeOrder", []) or dex_entry.get("formeOrder", [])
    forme_order = _filter_forme_order(forme_order_raw, forme_base_entry, species_pool, format_code)
    lower_tiers = [
        t for t in _ratings_with_data(format_code, display_name, month)
        if str(t) != str(rating)
    ]
    base_list = [base_stats_dict.get(k, 0) for k in STAT_KEYS]
    neutral = _neutral_spread(base_list, format_code)
    return {
        "name": display_name,
        "calcSpecies": display_name,
        "calcGeneration": 0 if champions else generation,
        "types": pokemon_types,
        "weightkg": pokemon_weightkg,
        "baseStats": base_stats_dict,
        "speciesOverrides": {
            "name": display_name,
            "types": pokemon_types,
            "weightkg": pokemon_weightkg,
            "baseStats": base_stats_dict,
            "abilities": {"0": all_abilities[0]["name"] if all_abilities else ""},
        },
        "level": battle_rules.level(format_code),
        "isChampions": champions,
        "averageStats": neutral["stats"],
        # No preset to offer, but the damage maths still needs a spread to run
        # against — an all-zero defender takes absurd damage.
        "spreads": [],
        "allSpreads": [neutral],
        "defGroups": [],
        "spdGroups": [],
        "atkGroups": [],
        "spaGroups": [],
        "topMoves": [],
        "topAbility": all_abilities[0]["name"] if all_abilities else "",
        "topItem": "",
        "allAbilities": all_abilities,
        "allItems": [],
        "topTera": "",
        "formeOrder": forme_order,
        "hasUsageData": False,
        "dataRatings": lower_tiers,
    }


def compile_calc_data(format_code, rating, pokemon_name, month=None):
    """Return base stats, spread distribution, and top moves/ability/item for damage calc."""
    if month is None:
        month = get_latest_month()

    index_data = fetch_index_data(format_code, rating, month)
    if not index_data:
        return none_unless_late(month)
    pokemon_index = index_data.get("pokemon", {})
    if not pokemon_index:
        return none_unless_late(month)

    matched_pokemon = fuzzy_match(pokemon_name, pokemon_index.keys())

    # Detect if fuzzy_match returned a different form (e.g. "Aegislash" for "Aegislash-Blade").
    # If the requested name has an exact pokedex entry but differs from the usage match,
    # treat it as a battle-only form and use the pokedex fallback.
    exact_dex_key = species_key(pokemon_name)
    is_different_form = (
        matched_pokemon
        and exact_dex_key in pokedexEntries
        and species_key(matched_pokemon) != exact_dex_key
    )

    # Forms without a usage line of their own: borrow the origin species' sets
    # where there is one (Aegislash-Blade), otherwise serve pokedex base stats
    # so the calc still works.
    battle_only_forme = None
    if not matched_pokemon or is_different_form:
        dex_entry = pokedexEntries.get(exact_dex_key)
        if not dex_entry:
            if not matched_pokemon:
                return none_unless_late(month)
            # Fall through to normal path if the name just isn't in the pokedex
        else:
            display_name = dex_entry.get("name", pokemon_name)
            # A battle-only forme shares its origin's usage line, so run the
            # origin's sets through this forme's own base stats and typing
            # rather than serving a statless pokedex entry.
            origin_key = next(
                (k for k in (_index_lookup(pokemon_index, o)
                             for o in _battle_only_origins(dex_entry)) if k),
                None,
            )
            if origin_key:
                matched_pokemon = origin_key
                battle_only_forme = display_name
            else:
                return _pokedex_only_calc_data(
                    format_code, rating, month, dex_entry, pokemon_index
                )

    poke_data = fetch_pokemon_data(format_code, rating, matched_pokemon, month)
    if not poke_data:
        return none_unless_late(month)

    # A battle-only forme borrows matched_pokemon's usage line but keeps its own
    # dex entry, so stats, typing and the displayed name come from the forme.
    display_name = battle_only_forme or matched_pokemon
    matched_dex = dex_key(display_name)
    dex_entry = battle_rules.species(
        matched_dex, pokedexEntries.get(matched_dex, {}), format_code
    )
    generation = battle_rules.generation(format_code)
    base_stats_dict = dex_entry.get("baseStats", {})
    pokemon_types = dex_entry.get("types", ["Normal"])
    pokemon_weightkg = dex_entry.get("weightkg", 0)
    base_list = [base_stats_dict.get(k, 0) for k in ["hp", "atk", "def", "spa", "spd", "spe"]]

    champions = is_champions_format(format_code)

    spreads_raw = poke_data.get("Spreads", {})
    total_raw = sum(spreads_raw.values()) or 1

    # Process ALL spreads for stat group accuracy; preset dropdown gets top 30.
    all_computed = []
    for spread_key, weight in sorted(spreads_raw.items(), key=lambda x: -x[1]):
        parts = spread_key.split(":")
        if len(parts) < 2:
            continue
        nature = parts[0]
        try:
            evs = list(map(int, parts[1].split("/")))
            if len(evs) < 6:
                continue
        except (ValueError, IndexError):
            continue
        stats, iv_table = calculate_spread_stats(base_list, nature, evs, format_code)
        all_computed.append({
            "spread": spread_key,
            "nature": nature,
            "evs": dict(zip(STAT_KEYS, evs[:6])),
            "ivs": iv_table,
            "weight": weight / total_raw,
            "stats": stats,
        })

    # Top-30 preset list for the attacker dropdown
    computed_spreads = all_computed[:30]

    if all_computed:
        total_w = sum(s["weight"] for s in all_computed)
        avg_stats = {
            stat: round(sum(s["stats"][stat] * s["weight"] for s in all_computed) / total_w)
            for stat in STAT_KEYS
        }
    else:
        avg_stats = {k: 0 for k in STAT_KEYS}

    # Build stat group distributions from ALL spreads for maximum accuracy
    def_pair_counter = {}
    spd_pair_counter = {}
    atk_counter = {}
    spa_counter = {}
    for s in all_computed:
        st, w = s["stats"], s["weight"]
        def_key = (st["hp"], st["def"])
        spd_key = (st["hp"], st["spd"])
        def_pair_counter[def_key] = def_pair_counter.get(def_key, 0) + w
        spd_pair_counter[spd_key] = spd_pair_counter.get(spd_key, 0) + w
        atk_counter[st["atk"]] = atk_counter.get(st["atk"], 0) + w
        spa_counter[st["spa"]] = spa_counter.get(st["spa"], 0) + w

    def_groups = sorted([{"hp": k[0], "def": k[1], "weight": round(v, 5)} for k, v in def_pair_counter.items()], key=lambda x: -x["weight"])
    spd_groups = sorted([{"hp": k[0], "spd": k[1], "weight": round(v, 5)} for k, v in spd_pair_counter.items()], key=lambda x: -x["weight"])
    atk_groups = sorted([{"atk": k, "weight": round(v, 5)} for k, v in atk_counter.items()], key=lambda x: -x["weight"])
    spa_groups = sorted([{"spa": k, "weight": round(v, 5)} for k, v in spa_counter.items()], key=lambda x: -x["weight"])

    moves_raw = poke_data.get("Moves", {})
    moves_total = total_teams(poke_data)
    top_moves = []
    for move_key in sorted(moves_raw.keys(), key=lambda m: moves_raw[m], reverse=True)[:6]:
        if move_key in ("nothing", ""):
            continue
        move_info = format_move_info(move_key, format_code) or {}
        top_moves.append(build_calc_move_payload(
            move_key,
            move_info,
            round(moves_raw[move_key] / moves_total * 100, 1),
        ))

    abilities_source = championsAbilityDetails if champions else abilityDetails
    # Gens 1 and 2 have no abilities; their stats say "No Ability" throughout.
    abilities_raw = poke_data.get("Abilities", {}) if generation >= 3 else {}
    abilities_total = sum(abilities_raw.values()) if abilities_raw else 1
    all_abilities = []
    if abilities_raw:
        for ab_key in sorted(abilities_raw.keys(), key=lambda a: abilities_raw[a], reverse=True):
            ab_info = abilities_source.get(ab_key, {})
            all_abilities.append({
                "name": ab_info.get("name", ab_key.title()),
                "usage": round(abilities_raw[ab_key] / abilities_total * 100, 1),
            })

    items_raw = poke_data.get("Items", {})
    items_total = sum(items_raw.values()) if items_raw else 1
    all_items = []
    if items_raw:
        for item_key in sorted(items_raw.keys(), key=lambda i: items_raw[i], reverse=True):
            item_info = itemDetails.get(item_key, {})
            name = item_info.get("name", item_key.title())
            if name and name.lower() != "nothing":
                all_items.append({
                    "name": name,
                    "usage": round(items_raw[item_key] / items_total * 100, 1),
                })

    tera_raw = poke_data.get("Tera Types", {})
    top_tera = ""
    if tera_raw:
        top_tera_key = max(tera_raw.keys(), key=lambda t: tera_raw[t])
        if top_tera_key.lower() != "nothing":
            top_tera = top_tera_key.capitalize()

    # Get form data from pokedex, filtered to forms that are playable here
    forme_order_raw = dex_entry.get("formeOrder", [])
    forme_base_entry = dex_entry
    if not forme_order_raw and dex_entry.get("baseSpecies"):
        base_key = species_key(dex_entry["baseSpecies"])
        if base_key in pokedexEntries:
            forme_order_raw = pokedexEntries[base_key].get("formeOrder", [])
            forme_base_entry = battle_rules.species(
                base_key, pokedexEntries[base_key], format_code
            )
    species_pool = _species_pool(format_code, rating, month, pokemon_index)
    forme_order = _filter_forme_order(forme_order_raw, forme_base_entry, species_pool, format_code)
    species_overrides = {
        "name": display_name,
        "types": pokemon_types,
        "weightkg": pokemon_weightkg,
        "baseStats": base_stats_dict,
        "abilities": {"0": all_abilities[0] if all_abilities else ""},
    }
    if dex_entry.get("nfe") is not None:
        species_overrides["nfe"] = dex_entry.get("nfe")

    return {
        "name": display_name,
        "calcSpecies": display_name,
        "calcGeneration": 0 if champions else generation,
        "types": pokemon_types,
        "weightkg": pokemon_weightkg,
        "baseStats": base_stats_dict,
        "speciesOverrides": species_overrides,
        "level": battle_rules.level(format_code),
        "isChampions": champions,
        "averageStats": avg_stats,
        "spreads": computed_spreads,
        "allSpreads": all_computed,
        "defGroups": def_groups,
        "spdGroups": spd_groups,
        "atkGroups": atk_groups,
        "spaGroups": spa_groups,
        "topMoves": top_moves,
        "topAbility": all_abilities[0]["name"] if all_abilities else "",
        "topItem": all_items[0]["name"] if all_items else "",
        "allAbilities": all_abilities,
        "allItems": all_items,
        "topTera": top_tera,
        "formeOrder": forme_order,
        "hasUsageData": True,
        "dataRatings": [],
    }


@app.route("/api/moves/search")
def api_moves_search():
    q = request.args.get("q", "").strip().lower()
    fmt = request.args.get("format", "")
    if not q or len(q) < 2:
        return jsonify([])
    source = championsMoveDetails if is_champions_format(fmt) else moveDetails
    old_generation = battle_rules.generation(fmt) < battle_rules.CURRENT_GENERATION
    results = []
    for move_key, move_info in source.items():
        name = move_info.get("name", move_key.title())
        nl = name.lower()
        if not (nl.startswith(q) or q in nl):
            continue
        # Max Moves and generic Z-Moves take their power from another move.
        if move_info.get("isMax") or (move_info.get("isZ") and move_info.get("basePower", 0) <= 1):
            continue
        if old_generation:
            move_info = battle_rules.move(move_key, move_info, fmt)
            if not battle_rules.exists(move_info, fmt):
                continue
        results.append(build_calc_move_payload(move_key, move_info))
    starts   = sorted([r for r in results if r["name"].lower().startswith(q)], key=lambda r: r["name"])
    contains = sorted([r for r in results if not r["name"].lower().startswith(q)], key=lambda r: r["name"])
    return jsonify((starts + contains)[:15])


@app.route("/api/calc/import", methods=["POST"])
def api_calc_import():
    """Parse a pasted team (or pokepast.es link) into calc-ready sets."""
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    format_code = payload.get("format") or ""
    if not text:
        return jsonify({"error": gettext("Paste a team first.")}), 400
    if len(text) > PASTE_MAX_CHARS:
        return jsonify({"error": gettext("That paste is too long to import.")}), 413

    link = _POKEPASTE_INPUT_RE.match(text)
    if link:
        fetched = vgcpastes.get_paste_text(f"https://pokepast.es/{link.group(1)}")
        if not fetched:
            return jsonify({"error": gettext("Couldn't load that pokepast.es link.")}), 400
        text = fetched

    sets, warnings = parse_showdown_paste(text, format_code)
    if not sets:
        return jsonify({"error": gettext("No Pokémon found in that paste.")}), 400
    return jsonify({"sets": sets, "warnings": warnings})


@app.route("/api/<format_code>/<rating_threshold>/calc/<pokemon_name>")
def api_calc_data(format_code, rating_threshold="", pokemon_name=""):
    month = request.args.get("month", None)
    data = compile_calc_data(format_code, rating_threshold, pokemon_name, month)
    if data is None:
        return jsonify({"error": "No data found"}), 404
    return jsonify(data)


@app.route("/api/<format_code>/<rating_threshold>/<pokemon_name>")
@app.route("/api/<format_code>/<rating_threshold>/")
@app.route("/api/<format_code>/")
def api_pokemon_data(format_code, rating_threshold="", pokemon_name=""):
    if is_champions_game_format(format_code):
        data = compile_champions_page_data(format_code, pokemon_name)
        if data is None:
            return jsonify({"error": "No data found"}), 404
        return jsonify(add_format_lists(data))
    month = page_month(format_code)
    data = compile_page_data(format_code, rating_threshold, pokemon_name, month)
    if data is None:
        return jsonify({"error": "No data found"}), 404
    if request.args.get("calc"):
        data["pokemon_names"] = _calc_picker_names(
            data["selected_format"][0], data["selected_rating"],
            data["selected_month"], data["pokemon_names"],
        )
    return jsonify(add_format_lists(data))


@app.route("/api/past-formats")
def api_past_formats():
    """The sidebar's list of past formats, which the page asks for when it is
    first needed, and today's formats, which the page of an old month lacks."""
    latest = get_latest_month()
    rows = past_formats.listing(latest)
    if rows is None:
        return jsonify({"error": "No list of past formats"}), 503
    resp = jsonify({
        "latest": latest,
        "past": group_past_formats(rows),
        "current": group_formats(availableFormats),
    })
    # Unchanged, it costs the browser no second download.
    resp.headers["Cache-Control"] = "private, no-cache"
    resp.add_etag()
    return resp.make_conditional(request)


# ─── Mobile API v1 ───────────────────────────────────────────────────────────
# Endpoints the Android app syncs against. Payload shaping and revision rules
# live in mobile_api.py; these routes do the loading and the HTTP.
#
# Every response is ETagged and answers If-None-Match with a 304, because the
# app's whole update model is "revalidate often, download rarely" -- a launch
# that finds nothing new should cost a few hundred bytes of headers.
#
# Local months only, by design: fetch_remote_format_data() pulls and parses a
# 17-40 MB chaos dict, and a phone iterating formats could pin several at once
# on a 512 MB dyno. Unknown months 404 rather than reaching out to Smogon.

# Manifests are memoised on a stat-only signature of the month's directories:
# building one opens all ~250 _index.json files, which is too much to repeat per
# request but changes only when the data is re-split.
_manifest_cache = {}
_manifest_lock = threading.Lock()


def _mobile_response(payload, max_age, etag=None):
    """JSON + ETag, or 304 when the client's copy is already current.

    `etag` lets a caller pass one it already computed. Deriving it means
    serialising the payload, and the index pack is 2.4 MB -- doing that on every
    request, including the 304s that never send a body, was most of the cost of
    an otherwise memoised endpoint.
    """
    if etag is None:
        etag = mobile_api.payload_etag(payload)
    if request.headers.get("If-None-Match") == etag:
        resp = Response(status=304)
    else:
        resp = jsonify(payload)
    resp.headers["ETag"] = etag
    # must-revalidate: a stale format list is worse than a round trip, and the
    # round trip is a 304 nearly every time.
    resp.headers["Cache-Control"] = f"public, max-age={max_age}, must-revalidate"
    return resp


def _mobile_error(message, status):
    return jsonify({"api_version": mobile_api.API_VERSION, "error": message}), status


def _mobile_month(raw):
    """Resolve a month segment, or None if it is not one we serve locally."""
    month = raw or get_latest_month()
    if not mobile_api.is_month(month) or not is_local_month(month):
        return None
    return month


def _mobile_ratings(format_code, month):
    """Rating cutoffs for a format, from disk only.

    get_valid_rating_thresholds() falls back to get_remote_formats_for_month()
    when a format has no local directory, which is a Smogon round trip. That is
    fine for a page render; it is not fine here, where one /meta call would make
    one round trip per listed format. Anything not split locally is simply not
    offered to the app.
    """
    if not mobile_api.safe_segment(format_code):
        return []
    format_dir = os.path.join(DATA_DIRECTORY, month, format_code)
    if not os.path.isdir(format_dir):
        return []
    return sorted((d for d in os.listdir(format_dir) if d.isdigit()), key=int)


@app.route("/api/v1/meta")
def mobile_meta():
    months = get_local_months()
    payload = mobile_api.build_meta(
        months=months,
        formats_by_month=lambda m: [(f[0], f[1]) for f in get_formats_for_month(m)],
        ratings_by_format=lambda m, code: _mobile_ratings(code, m),
        default_format=DEFAULT_META,
        default_month=get_latest_month(),
        category_fn=lambda code: (
            mobile_api.CATEGORY_IN_GAME if is_champions_game_format(code)
            else mobile_api.CATEGORY_SHOWDOWN
        ),
    )
    # Formats and ratings only move when a new month lands.
    return _mobile_response(payload, max_age=3600)


@app.route("/api/v1/sync/manifest")
def mobile_manifest():
    month = _mobile_month(request.args.get("month"))
    if month is None:
        return _mobile_error("unknown month", 404)

    entries = mobile_api.scan_month(DATA_DIRECTORY, month)
    signature = mobile_api.scan_signature(entries)
    with _manifest_lock:
        cached = _manifest_cache.get(month)
        if cached and cached[0] == signature:
            payload = cached[1]
        else:
            payload = mobile_api.build_manifest(
                DATA_DIRECTORY, month, formatDisplayNames
            )
            _manifest_cache.clear()
            _manifest_cache[month] = (signature, payload)
    return _mobile_response(payload, max_age=900)


_index_pack_cache = {}
_index_pack_lock = threading.Lock()


def _build_one_index(month, format_code, rating):
    """Index payload for one dataset, or None if it has no data.

    Shared by /api/v1/index/... and the pack below, so a single dataset and the
    same dataset inside the pack are byte-identical -- the client stores pack
    entries under the single-dataset URL and must not be able to tell them apart.
    """
    index_data = fetch_index_data(format_code, rating, month)
    if not index_data or not index_data.get("pokemon"):
        return None
    # Trend arrows only mean something on the month they were computed against.
    trend_fn = None
    if month == get_latest_month():
        trend_pokemon = (load_trend_data(format_code, rating) or {}).get("pokemon", {})

        def trend_fn(name):
            vals = [v for v in (trend_pokemon.get(name) or []) if v is not None]
            if len(vals) < 2:
                return ""
            if vals[-1] > vals[-2]:
                return "up"
            return "down" if vals[-1] < vals[-2] else "same"

    try:
        index_size = os.path.getsize(os.path.join(
            DATA_DIRECTORY, month, format_code, rating, mobile_api.INDEX_FILE
        ))
    except OSError:
        index_size = 0

    return mobile_api.build_index_payload(
        index_data, month, format_code,
        formatDisplayNames.get(format_code, format_code), rating,
        sprite_fn=get_pokemon_sprite, trend_fn=trend_fn, index_size=index_size,
    )


@app.route("/api/v1/pack/indexes")
def mobile_index_pack():
    """Every species list for a month in one response.

    The app's first run and its month-boundary refresh both pull this instead of
    walking 252 endpoints. Memoised on the same stat-only signature the manifest
    uses -- building it reads every _index.json (~1.3 s cold, then free).
    """
    month = _mobile_month(request.args.get("month"))
    if month is None:
        return _mobile_error("unknown month", 404)

    entries_on_disk = mobile_api.scan_month(DATA_DIRECTORY, month)
    signature = mobile_api.scan_signature(entries_on_disk)
    with _index_pack_lock:
        cached = _index_pack_cache.get(month)
        if cached and cached[0] == signature:
            _, payload, etag = cached
        else:
            manifest = mobile_api.build_manifest(
                DATA_DIRECTORY, month, formatDisplayNames
            )
            built = []
            for fmt, rating, _path, _size, _mtime in entries_on_disk:
                one = _build_one_index(month, fmt, rating)
                if one is not None:
                    built.append((fmt, formatDisplayNames.get(fmt, fmt),
                                  rating, one))
            payload = mobile_api.build_index_pack(
                month, built, manifest["revision"]
            )
            etag = mobile_api.payload_etag(payload)
            _index_pack_cache.clear()
            _index_pack_cache[month] = (signature, payload, etag)
    return _mobile_response(payload, max_age=900, etag=etag)


def _packs_dir(month):
    return os.path.join(DATA_DIRECTORY, month, mobile_api.PACK_DIRNAME)


_pack_manifest_cache = {}
_pack_manifest_lock = threading.Lock()


def _pack_manifest(month):
    """The month's pack manifest, memoised on the file's size and mtime.

    Every pack request reads a revision out of this, so parsing it each time
    would undo the point of serving packs straight off disk.
    """
    path = os.path.join(_packs_dir(month), mobile_api.PACK_MANIFEST_NAME)
    try:
        stat = os.stat(path)
    except OSError:
        return None
    signature = (stat.st_size, stat.st_mtime_ns)
    with _pack_manifest_lock:
        cached = _pack_manifest_cache.get(month)
        if cached and cached[0] == signature:
            return cached[1]
        try:
            with open(path, "r", encoding="utf8") as fh:
                manifest = json.load(fh)
        except (OSError, ValueError):
            return None
        manifest["_by_key"] = {
            mobile_api.pack_key(p["format"], p["rating"]): p
            for p in manifest.get("packs", [])
        }
        _pack_manifest_cache.clear()
        _pack_manifest_cache[month] = (signature, manifest)
        return manifest


@app.route("/api/v1/pack/manifest")
def mobile_pack_manifest():
    """What detail packs exist for a month, with sizes and revisions.

    The app reads this to decide what to download and to notice when a pack it
    already holds has been superseded. Written by build_packs.py; absent until
    that has been run for the month.
    """
    month = _mobile_month(request.args.get("month"))
    if month is None:
        return _mobile_error("unknown month", 404)
    manifest = _pack_manifest(month)
    if manifest is None:
        return _mobile_error("no packs built for this month", 404)
    # _by_key is an index built for this process, not part of the contract.
    payload = {k: v for k, v in manifest.items() if k != "_by_key"}
    # Where to actually fetch the packs. Empty means "no published copy, use the
    # API route" -- which is what a dev machine sees.
    payload["base_url"] = PACK_BASE_URL
    payload["path_prefix"] = "%s/%s/" % (month, mobile_api.PACK_DIRNAME)
    return _mobile_response(payload, max_age=900)


@app.route("/api/v1/pack/<format_code>/<rating>/")
def mobile_detail_pack(format_code, rating):
    """Every Pokemon's detail for one dataset, as a precomputed gzipped file.

    Built offline by build_packs.py -- a 300-species format takes ~13 s to
    assemble, which is not something to do on a dyno that also serves the site.
    Here it is sendfile() on bytes that are already gzipped: the file on disk is
    the response body, so this costs no CPU regardless of how many apps ask.

    Sent with Content-Encoding: gzip rather than decompressed and re-compressed,
    which is the whole point of storing it that way.
    """
    month = _mobile_month(request.args.get("month"))
    if month is None:
        return _mobile_error("unknown month", 404)
    if not (mobile_api.safe_segment(format_code) and mobile_api.safe_segment(rating)):
        return _mobile_error("unknown format or rating", 404)

    path = os.path.join(_packs_dir(month),
                        mobile_api.pack_filename(format_code, rating))
    if not os.path.isfile(path):
        return _mobile_error("no pack for this format/rating", 404)

    # The pack's identity is the dataset revision that build_packs.py stamped
    # in, which moves only when the data is re-split. Not mtime, and not the
    # file size: a redeploy rewrites every mtime, and two different builds can
    # land on the same byte count.
    manifest = _pack_manifest(month)
    row = (manifest or {}).get("_by_key", {}).get(
        mobile_api.pack_key(format_code, rating)
    )
    if row is None:
        return _mobile_error("no pack for this format/rating", 404)
    etag = '"pack-%s"' % row["revision"]
    if request.headers.get("If-None-Match") == etag:
        resp = Response(status=304)
    else:
        resp = send_file(path, mimetype="application/json", conditional=False)
        # send_file would otherwise advertise the file as a gzip download; what
        # is wanted is JSON that happens to be gzip-encoded on the wire.
        resp.headers["Content-Encoding"] = "gzip"
    resp.headers["ETag"] = etag
    resp.headers["Cache-Control"] = "public, max-age=900, must-revalidate"
    # Proxies must not hand a gzip body to a client that asked for identity.
    resp.headers["Vary"] = "Accept-Encoding"
    return resp


@app.route("/api/v1/index/<format_code>/<rating>/")
def mobile_index(format_code, rating):
    month = _mobile_month(request.args.get("month"))
    if month is None or not mobile_api.safe_segment(format_code):
        return _mobile_error("unknown month or format", 404)
    if rating not in _mobile_ratings(format_code, month):
        return _mobile_error("unknown rating for format", 404)

    payload = _build_one_index(month, format_code, rating)
    if payload is None:
        return _mobile_error("no data for format/rating", 404)
    return _mobile_response(payload, max_age=900)


@app.route("/api/v1/pokemon/<format_code>/<rating>/<pokemon_name>")
def mobile_pokemon(format_code, rating, pokemon_name):
    month = _mobile_month(request.args.get("month"))
    if month is None or not all(
        mobile_api.safe_segment(s) for s in (format_code, rating, pokemon_name)
    ):
        return _mobile_error("unknown month, format or pokemon", 404)
    # Checked before compile_page_data so an unknown format cannot reach its
    # remote fallback path.
    if rating not in _mobile_ratings(format_code, month):
        return _mobile_error("unknown format or rating", 404)

    data = compile_page_data(
        format_code, rating, pokemon_name, month, include_species_list=False
    )
    if data is None:
        return _mobile_error("no data for pokemon", 404)
    # compile_page_data falls back to a default format when it does not
    # recognise one, which would quietly hand the app another format's numbers.
    if data["selected_format"][0] != format_code or data["selected_rating"] != rating:
        return _mobile_error("unknown format or rating", 404)
    if not mobile_api.same_species(pokemon_name, data["selected_pokemon"]):
        return _mobile_error("unknown pokemon", 404)

    payload = mobile_api.build_pokemon_payload(
        data, month, format_code, rating,
        include_graph=bool(request.args.get("graph")),
    )
    return _mobile_response(payload, max_age=900)


@app.route("/api/v1/champions/<format_code>/")
def mobile_champions_index(format_code):
    """Species list for an in-game Champions format (the app's In-Game tab)."""
    if not is_champions_game_format(format_code):
        return _mobile_error("unknown in-game format", 404)
    data = compile_champions_page_data(format_code)
    if data is None:
        return _mobile_error("no in-game data", 404)
    payload = mobile_api.build_champions_index_payload(
        data, format_code, formatDisplayNames.get(format_code, format_code)
    )
    # Shorter than the ladder endpoints: the Champions branch republishes on its
    # own schedule, and CHAMPIONS_CACHE_TTL is already 30 minutes upstream.
    return _mobile_response(payload, max_age=300)


@app.route("/api/v1/champions/<format_code>/<pokemon_name>")
def mobile_champions_pokemon(format_code, pokemon_name):
    if not is_champions_game_format(format_code):
        return _mobile_error("unknown in-game format", 404)
    if not mobile_api.safe_segment(pokemon_name):
        return _mobile_error("unknown pokemon", 404)
    data = compile_champions_page_data(format_code, pokemon_name)
    if data is None:
        return _mobile_error("no in-game data", 404)
    # Same reason as the ladder route: this compile resolves an unknown name to
    # the nearest match, and the app caches under the name it asked for.
    if not mobile_api.same_species(pokemon_name, data["selected_pokemon"]):
        return _mobile_error("unknown pokemon", 404)
    payload = mobile_api.build_pokemon_payload(
        data, data.get("selected_month", ""), format_code, "0",
        include_graph=bool(request.args.get("graph")),
    )
    return _mobile_response(payload, max_age=300)


@app.route("/search_pokemon", methods=["POST"])
def search_pokemon_route():
    default_format = DEFAULT_META
    selected_format_input = request.form.get(
        "meta_value",
        f'["{default_format}", "{formatDisplayNames.get(default_format, default_format)}"]',
    )
    selected_pokemon_input = request.form.get("pokemon_value", "No Pokemon")
    selected_rating_input = request.form.get("rating_value", "No Rating")
    print(selected_format_input, selected_pokemon_input, selected_rating_input)

    try:
        selected_format = json.loads(selected_format_input)
    except Exception:
        selected_format = [
            default_format,
            formatDisplayNames.get(default_format, default_format),
        ]

    chosen_format = (
        selected_format[0]
        if selected_format[0] in formatDisplayNames
        else default_format
    )

    # In-game Champions formats have no ratings/months — resolve the Pokémon and
    # redirect straight to its usage page.
    if is_champions_game_format(chosen_format):
        search = selected_pokemon_input if selected_pokemon_input != "No Pokemon" else ""
        data = compile_champions_page_data(chosen_format, search)
        return redirect(url_for(
            "display_pokemon_page", format_code=chosen_format,
            rating_threshold="0", pokemon_name=(data["selected_pokemon"] if data else ""),
        ))

    rating_options = get_valid_rating_thresholds(chosen_format)
    chosen_rating = (
        selected_rating_input
        if selected_rating_input in rating_options
        else rating_options[-1]
    )

    index_data = fetch_index_data(chosen_format, chosen_rating)
    pokemon_index = index_data.get("pokemon", {})
    sorted_pokemon = sorted(
        pokemon_index.keys(), key=lambda name: pokemon_index[name]["usage"], reverse=True
    )
    default_pokemon = sorted_pokemon[0] if sorted_pokemon else ""

    if selected_pokemon_input != "No Pokemon":
        matched_pokemon = fuzzy_match(selected_pokemon_input, pokemon_index.keys())
        if matched_pokemon:
            default_pokemon = matched_pokemon

    return redirect(
        url_for(
            "display_pokemon_page",
            format_code=chosen_format,
            rating_threshold=chosen_rating,
            pokemon_name=default_pokemon,
        )
    )


# ─── Replay/Teams Integration ────��───────────────────────────────────────────


def get_pokemon_sprite_num(pokemon_name):
    """Return sprite index number for a given Pokemon name (for JS-side divmod)."""
    word = pokemon_name.lower()
    word = re.sub(r"[^a-z0-9]+", "", word)
    if word in spriteIndex:
        return spriteIndex[word]
    elif word in pokedexEntries:
        return pokedexEntries[word].get("num", 0)
    return 0


def showdown_user_id(name):
    """A Showdown userid: lowercase with every non-alphanumeric stripped. The
    player-name filter below is deliberately looser (it only drops spaces);
    bot ids are matched exactly, so they need the real rule. replay_db
    indexes players by the same function, to skip bots there too."""
    return replay_db.user_id(name)


# Accounts carrying Showdown's bot rank, published by the scraper beside the
# replay lists (bot_list.py there: /users/<id>.json, group 10). Bots play a
# large share of ladder games -- they appear in roughly 45% of Reg M-C's
# replays -- so the searcher hides them unless asked. A few thousand ids,
# memoized on the file's mtime like the default replay list below, so a freshly
# fetched copy is picked up without a restart.
_bot_players = {"key": None, "ids": frozenset()}


def get_bot_players():
    """The bot userids, empty if the list has not been published yet -- which
    leaves the filter a no-op rather than breaking search."""
    try:
        filepath = get_replay_data_file("bot-players.json")
    except ReplayDataUnreachable:
        return _bot_players["ids"]
    if not filepath:
        return frozenset()
    try:
        key = (filepath, os.path.getmtime(filepath))
    except OSError:
        return _bot_players["ids"]
    if _bot_players["key"] != key:
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                ids = frozenset(json.load(f).get("bots") or [])
        except (ValueError, OSError):
            ids = frozenset()
        _bot_players["ids"] = ids
        _bot_players["key"] = key
    return _bot_players["ids"]


# Species (by species_key) whose form a replay's team list does not give. Team
# preview hides it for the first row ("Urshifu-*": onTeamPreview in Showdown's
# data/rulesets.ts). The rest differ only in looks, and the scraper writes them
# under one name (forms_no_difference in its replay-downloader-nogui.py).
_FORM_NOT_IN_TEAM_LISTS = frozenset("""
    zacian zamazenta greninja gourgeist pumpkaboo xerneas silvally urshifu dudunsparce
    alcremie basculin deerling flabebe florges gastrodon magearna maushold minior pikachu
    polteageist poltchageist sawsbuck sinistcha sinistea squawkabilly terapagos vivillon zarude
""".split())

# Forms two others can change into in battle, and the more common of the two.
_COMMON_BASE_FORM = {
    "Necrozma-Ultra": "Necrozma-Dusk-Mane",
    "Zygarde-Complete": "Zygarde",
}


@lru_cache(maxsize=4096)
def team_list_name(name):
    """What a replay's team list calls a Pokemon. The list is made at team
    preview, so it has a form taken in battle (a Mega, Zacian-Crowned) under
    the one it changes from, and some forms under their species alone. Spelled
    as the pokedex does, like the replays: Sirfetch’d with a curly apostrophe,
    where the usage stats have a straight one."""
    name = get_base_pokemon_name(name)
    entry = pokedexEntries.get(species_key(name))
    if not entry:
        return name
    if entry.get("battleOnly"):
        before = _COMMON_BASE_FORM.get(entry["name"]) or entry["battleOnly"]
        entry = pokedexEntries[species_key(before)]
    species = species_key(entry.get("baseSpecies") or entry["name"])
    # The one Basculin that is a Pokemon of its own.
    if species in _FORM_NOT_IN_TEAM_LISTS and entry["name"] != "Basculin-White-Striped":
        entry = pokedexEntries[species]
    return entry["name"]


def is_form_not_in_replays(name):
    """Whether replays have this Pokemon under another form's name, so they
    cannot be told from that form's."""
    return species_key(team_list_name(name)) != species_key(name)


def has_ladder_usage(format_code):
    """Whether the newest month has ladder stats for this format, which a new
    format has not until its first month is out."""
    return os.path.isdir(os.path.join(DATA_DIRECTORY, get_latest_month(), format_code))


def get_team_list_usage(format_code):
    """{species id: percent of ladder teams with it} in the newest month, all
    ratings, under the names replay team lists use; {} if the format has no
    ladder stats that month.

    The ladder counts a Pokemon that Mega Evolves apart from one that does not
    (Charizard-Mega-Y 13%, Charizard 0.2%), but a team list says Charizard for
    both, so a Mega's usage is added to the Pokemon it evolves from, and that
    of any form team lists have under another name to that name."""
    # Without this a format missing from the month is looked for on Smogon.
    if not has_ladder_usage(format_code):
        return {}
    usage = {}
    for name, entry in fetch_index_data(format_code, "0").get("pokemon", {}).items():
        for key in {showdown_user_id(name), showdown_user_id(team_list_name(name))}:
            usage[key] = usage.get(key, 0) + entry["usage"] * 100
    return usage


def _team_list_usage_of(name, usage):
    """One team member's share of `usage` (get_team_list_usage). The ladder
    files a cosmetic forme under its species (Keldeo-Resolute as Keldeo), so
    one it does not list takes the species' share if it is the same but for
    looks; a real forme it does not list (Raichu-Alola) was not used."""
    key = showdown_user_id(name)
    if key not in usage:
        entry = pokedexEntries.get(key) or {}
        base_key = showdown_user_id(entry.get("baseSpecies"))
        base = pokedexEntries.get(base_key) or {}
        if base and all(entry.get(k) == base.get(k) for k in ("types", "baseStats")):
            key = base_key
    return usage.get(key, 0)


def usage_scores(teams, usage):
    """Each team's Usage Score: its members' ladder usage percentages added
    up, so a team of common Pokemon scores high. None for each when there is
    no usage to go by."""
    if not usage:
        return [None for _ in teams]
    return [round(sum(_team_list_usage_of(p, usage) for p in team), 2) for team in teams]


def _is_replay_format(fmt):
    """Whether there can be replays for it: one of ours, or one the deploy has a
    list for. Anything else is not worth asking GitHub about."""
    return bool(re.fullmatch(r"[a-z0-9]+", fmt or "")) and (
        fmt in REPLAY_FORMATS
        or os.path.exists(os.path.join(REPLAY_DATA_DIR, f"search-replays-list-{fmt}.json"))
    )


def _replay_db_file(fmt):
    """The format's search database (replay_db.py), or None when none is
    published or this Python cannot read one; callers then read the JSON."""
    if lzma is None or not replay_db.AVAILABLE:
        return None
    try:
        return get_replay_data_file(replay_db.db_filename(fmt), compression="xz")
    except ReplayDataUnreachable as e:
        if e.pending:
            raise  # on its way: fetching the much larger JSON too won't be quicker
        return None


_replay_db_warned = set()


def _replay_db_unusable(db_path, error):
    """Log that a search database could not be read (once per copy of it,
    not every search), the JSON being read instead."""
    try:
        key = (db_path, os.path.getmtime(db_path))
    except OSError:
        key = (db_path, None)
    if key not in _replay_db_warned:
        _replay_db_warned.add(key)
        app.logger.warning("replay search: %s unusable, reading the JSON: %s", db_path, error)


def _replay_records(stack, meta, poke_search, filters, bot_ids):
    """find_replays' input, in the list's order: from the format's search
    database when one is published, only the replays that could pass its
    filters; else the whole JSON list. None if neither exists. Whatever is
    opened is closed with `stack`."""
    db_path = _replay_db_file(meta)
    if db_path:
        player_search = filters.get("player_search", [])
        players = ()
        if len(player_search) > 0 and player_search[0] != "":
            players = [replay_db.player_key(p) for p in player_search]
        try:
            return stack.enter_context(replay_db.replays(
                db_path,
                pokemon=poke_search or (),
                all_pokemon=bool(filters.get("filter_all_pokemon")),
                used=bool(filters.get("teamused")),
                winner=bool(filters.get("winner")),
                players=players,
                max_rating=filters.get("rating", 0),
                skip_users=bot_ids,
            ))
        except replay_db.Unusable as e:
            _replay_db_unusable(db_path, e)
    filepath = get_replay_data_file(f"search-replays-list-{meta}.json")
    if not filepath:
        return None
    return ijson.items(stack.enter_context(open(filepath, "rb")), "item")


def find_replays(poke_search, meta, replay_total=100, filters=None):
    """The first replay_total replays that pass the filters, in the list's
    order. The format's search database, when there is one, hands over only
    the replays that could pass; otherwise the JSON list is streamed with ijson
    (low memory). Either way each one goes through the checks below, so the
    results are the same."""
    if filters is None:
        filters = {
            "teamused": False,
            "rating": 0,
            "winner": False,
            "usage_score": 0,
            "player_search": [],
            "filter_all_pokemon": True,
            "filter_bots": True,
        }

    # meta comes from query args; restrict to slug characters since it is
    # interpolated into a cache path and a fetch URL.
    if not _is_replay_format(meta):
        return []

    # Resolved once per search, not per replay: the list is fetched like any
    # other replay data file.
    bot_ids = get_bot_players() if filters.get("filter_bots", True) else frozenset()
    # Scored here, not read from the replay: the scraper has no ladder stats,
    # so the usage_score it writes is always 0.
    ladder_usage = get_team_list_usage(meta)

    search_replays = []
    with ExitStack() as stack:
        replay_data = _replay_records(stack, meta, poke_search, filters, bot_ids)
        if replay_data is None:
            return []
        for replay in replay_data:
            # Drop bot games first -- two set lookups, and in some formats
            # they are nearly half the file.
            if bot_ids and any(
                showdown_user_id(p) in bot_ids for p in replay["players"]
            ):
                continue

            # Apply Pokemon search filter
            if poke_search:
                if filters.get("filter_all_pokemon"):
                    if not (
                        set(poke_search).issubset(replay["teams"][0])
                        or set(poke_search).issubset(replay["teams"][1])
                    ):
                        continue
                else:
                    if (
                        len(set(poke_search).intersection(replay["teams"][0]))
                        + len(set(poke_search).intersection(replay["teams"][1]))
                    ) == 0:
                        continue

            # Apply Player Search
            if len(filters.get("player_search", [])) > 0 and filters.get("player_search")[0] != "":
                # player_key: the spelling the search database indexes.
                players = set(
                    replay_db.player_key(p) for p in filters.get("player_search")
                )
                replay_players = set(
                    replay_db.player_key(p) for p in replay["players"]
                )
                if not (players & replay_players):
                    continue

            # Apply teamused filter
            if filters.get("teamused"):
                if filters.get("filter_all_pokemon"):
                    if not (
                        set(poke_search).issubset(replay["teamused"][0])
                        or set(poke_search).issubset(replay["teamused"][1])
                    ):
                        continue
                else:
                    if (
                        len(set(poke_search).intersection(replay["teamused"][0]))
                        + len(set(poke_search).intersection(replay["teamused"][1]))
                    ) == 0:
                        continue

            # Apply rating filter
            if filters.get("rating", 0) > 0 and replay.get("rating", 0) > filters["rating"]:
                continue

            # Apply usage score filter: either team at or under the number
            if ladder_usage and filters.get("usage_score", 0) > 0 and min(
                usage_scores(replay["teams"], ladder_usage)
            ) > filters["usage_score"]:
                continue

            # Apply winner filter
            if filters.get("winner"):
                if filters.get("filter_all_pokemon"):
                    if not (
                        (set(poke_search).issubset(replay["teams"][0]) and replay["winner_index"] == 1)
                        or (set(poke_search).issubset(replay["teams"][1]) and replay["winner_index"] == 2)
                    ):
                        continue
                else:
                    if not (
                        (len(set(poke_search).intersection(replay["teams"][0])) > 0 and replay["winner_index"] == 1)
                        or (len(set(poke_search).intersection(replay["teams"][1])) > 0 and replay["winner_index"] == 2)
                    ):
                        continue

            sprite_index_team = [
                [get_pokemon_sprite_num(p) for p in replay["teams"][0]],
                [get_pokemon_sprite_num(p) for p in replay["teams"][1]],
            ]
            teamused_raw = replay.get("teamused", [[], []])
            teamused_brought = [
                [p in teamused_raw[0] for p in replay["teams"][0]],
                [p in teamused_raw[1] for p in replay["teams"][1]],
            ]
            search_replays.append([
                replay["id"],
                replay["rating"],
                replay["winner"],
                replay["players"],
                sprite_index_team,
                replay["score"],
                replay["uploadtime"],
                usage_scores(replay["teams"], ladder_usage),
                replay["bo3_matches"],
                replay["format"],
                teamused_brought,
                replay.get("winner_index", 0),
            ])

            if len(search_replays) >= replay_total:
                break

    return search_replays


def _team_records(stack, format_name, poke_filter, filter_all_pokemon):
    """stream_team_rankings' input, in ranking order: like _replay_records,
    from the search database when it holds the rankings, else the JSON."""
    db_path = _replay_db_file(format_name)
    if db_path:
        try:
            return stack.enter_context(replay_db.teams(
                db_path, pokemon=poke_filter or (), all_pokemon=bool(filter_all_pokemon),
            ))
        except replay_db.NoRankings:
            pass
        except replay_db.Unusable as e:
            _replay_db_unusable(db_path, e)
    filepath = get_replay_data_file(f"team-rankings-{format_name}.json")
    if not filepath:
        return None
    return ijson.items(stack.enter_context(open(filepath, "rb")), "item")


def stream_team_rankings(format_name, poke_filter=None, filter_all_pokemon=True, limit=50):
    """The first `limit` ranked teams with the Pokemon in poke_filter, from the
    search database or the JSON as _team_records finds them."""
    if not _is_replay_format(format_name):
        return []

    results = []
    with ExitStack() as stack:
        team_data = _team_records(stack, format_name, poke_filter, filter_all_pokemon)
        if team_data is None:
            return []
        for team in team_data:
            if poke_filter:
                team_names = set(team["team"])
                if filter_all_pokemon:
                    if not set(poke_filter).issubset(team_names):
                        continue
                else:
                    if not set(poke_filter) & team_names:
                        continue

            results.append({
                "team": team["team"],
                "sprites": [get_pokemon_sprite_num(p) for p in team["team"]],
                "wins": team["wins"],
                "losses": team["losses"],
                "total_battles": team["total_battles"],
                "avg_rating": round(team["avg_rating"]),
                "max_rating": team["max_rating"],
                "win_rate": round(team["win_rate"] * 100, 1),
                "rank_score": round(team["rank_score"], 1),
                "replays": team["replays"][:20],
            })
            if len(results) >= limit:
                break

    return results


# Default replay list, memoized on the data file's mtime so it refreshes
# whenever a newer copy is fetched (the dyno no longer restarts on data
# updates, so a boot-time constant would go stale).
_default_replays = {"key": None, "data": []}


def get_default_replays():
    # The file find_replays will read: the search database if there is one.
    fmt = REPLAY_FORMATS[0]
    filepath = _replay_db_file(fmt) or get_replay_data_file(f"search-replays-list-{fmt}.json")
    if not filepath:
        return []
    get_bot_players()
    key = (filepath, os.path.getmtime(filepath), _bot_players["key"])
    if _default_replays["key"] != key:
        _default_replays["data"] = find_replays("", REPLAY_FORMATS[0])
        _default_replays["key"] = key
    return _default_replays["data"]


# Prefetch in the background after (re)start so the first /replays/ visitor
# doesn't wait on the download (tens of MB once decompressed).
def _prefetch_default_replays():
    try:
        get_default_replays()
    except ReplayDataUnreachable:
        pass  # the first visitor asks again


threading.Thread(target=_prefetch_default_replays, daemon=True).start()


def _tools_chrome():
    """Shared tab-bar context every /tools/ sub-page needs."""
    return {
        "selected_format": [
            DEFAULT_META, formatDisplayNames.get(DEFAULT_META, DEFAULT_META)
        ],
        "selected_rating": "0",
        "selected_pokemon": "",
    }


@app.route("/tools/")
def tools_page():
    return render_template("tools.html", tools_tab="extensions", **_tools_chrome())


@app.route("/tools/spread-solver/")
@app.route("/tools/spread-solver/<format_code>/")
def tools_solver_page(format_code=""):
    """Spread Solver: reverse-engineer EV spreads from battle observations.

    The page ships the format/rating pickers and the priors it can resolve up
    front; every damage roll is calculated in the browser against the bundled
    @smogon/calc, so a solve run never round-trips.
    """
    month = get_latest_month()
    # In-game Champions publishes stats and natures separately, so it can't
    # pair them into a spread -- the same reason /calc/ hides those formats.
    solver_formats = [
        fmt for fmt in get_formats_for_month(month)
        if not is_champions_game_format(fmt[0])
    ]
    codes = {fmt[0] for fmt in solver_formats}
    chosen = format_code if format_code in codes else DEFAULT_META
    if chosen not in codes:
        chosen = solver_formats[0][0] if solver_formats else DEFAULT_META
    format_ratings = {
        fmt[0]: get_valid_rating_thresholds(fmt[0], month) for fmt in solver_formats
    }
    ratings = format_ratings.get(chosen) or ["0"]
    return render_template(
        "tools_solver.html",
        tools_tab="solver",
        tool_i18n=_js_texts(SOLVER_UI_STRINGS),
        solver_formats=solver_formats,
        solver_format=chosen,
        solver_format_name=formatDisplayNames.get(chosen, chosen),
        solver_format_ratings=format_ratings,
        solver_format_rules={
            fmt[0]: battle_rules.summary(fmt[0]) for fmt in solver_formats
        },
        solver_rating=ratings[0],
        solver_month=month,
        vgcpastes_attribution=vgcpastes.ATTRIBUTION_TEXT,
        vgcpastes_attribution_url=vgcpastes.ATTRIBUTION_URL,
        **_tools_chrome(),
    )


# ─── Draft Scout ─────────────────────────────────────────────────────────

def _draft_formats(month):
    """Formats the draft tool can overlay usage from.

    Restricted to Gen 9 because every learnset index is built for Gen 9 rule
    sets; offering a Gen 4 ladder next to a Gen 9 movepool would pair usage
    numbers with a legality answer that does not apply to them. Which of the
    three rosters a format implies is decided by draft_tools.dex_for_format.
    """
    return [
        fmt for fmt in get_formats_for_month(month)
        if extract_generation_from_format(fmt[0]) == 9
    ]


def _draft_species_payload(species_ids, dex=draft_tools.DEFAULT_DEX):
    """Name, sprite, types, base stats and abilities for a roster."""
    species = draft_tools.load_species(dex)
    out = []
    for sid in species_ids:
        entry = species.get(sid) or {}
        name = entry.get("name", sid)
        forme = entry.get("forme") or ""
        row = {
            "id": sid,
            "name": name,
            "sprite": get_pokemon_sprite(name),
            "types": entry.get("types") or [],
            "baseStats": entry.get("baseStats") or {},
            "abilities": [
                {"id": draft_tools.to_id(a), "name": a}
                for a in (entry.get("abilities") or {}).values()
            ],
        }
        # A Mega has no learnset of its own in any generation, so its moves
        # are its base forme's. Said out loud rather than left to be assumed,
        # since the stats and typing on the same row genuinely are the Mega's.
        if forme.startswith(("Mega", "Primal")) and entry.get("baseSpecies"):
            row["inheritsFrom"] = entry["baseSpecies"]
        # Champions shows a different number in game than the stat formula
        # produces; carry it so the UI can label which is which.
        if entry.get("displayStats"):
            row["displayStats"] = entry["displayStats"]
        out.append(row)
    return out


def _draft_usage(format_code, rating, species_ids, month):
    """{species id: {move id: fraction}} for a roster, or {} where unknown.

    A species absent from the ladder is left out of the mapping entirely
    rather than mapped to an empty dict: attach_usage() reads "missing" as
    "no data" and "present but zero" as "nobody runs it", and collapsing the
    two would turn an unranked Pokemon into a claim that it runs nothing.
    """
    species = draft_tools.load_species(draft_tools.dex_for_format(format_code))
    out = {}
    for sid in species_ids:
        name = (species.get(sid) or {}).get("name", sid)
        data = fetch_pokemon_data(format_code, rating, name, month)
        if data and data.get("Moves"):
            out[sid] = draft_tools.usage_from_stats(data)
    return out


@app.route("/tools/draft/")
@app.route("/tools/draft/<format_code>/")
def tools_draft_page(format_code=""):
    """Draft Scout: movepool coverage and Speed breakpoints across two rosters.

    The page ships the format pickers, the preset catalogue and the species
    list; every roster change is answered by /tools/api/draft/scout so the
    rosters can live in the URL and be shared.
    """
    month = get_latest_month()
    formats = _draft_formats(month)
    codes = {fmt[0] for fmt in formats}
    chosen = format_code if format_code in codes else DEFAULT_META
    if chosen not in codes:
        chosen = formats[0][0] if formats else DEFAULT_META
    format_ratings = {
        fmt[0]: get_valid_rating_thresholds(fmt[0], month) for fmt in formats
    }
    ratings = format_ratings.get(chosen) or ["0"]

    # The roster follows the chosen format: Champions, National Dex and the SV
    # dex list genuinely different Pokemon, and picking from the wrong one is
    # how Runerigus and Mr. Rime went missing.
    active_dex = draft_tools.dex_for_format(chosen)
    if active_dex == "champions":
        refresh_champions_roster()
    species = _draft_species_list(active_dex)
    preset_catalog = draft_tools.preset_catalog("doubles")
    move_names = {
        mid: (moveDetails.get(mid) or {}).get("name", mid)
        for group in preset_catalog for mid in group["moves"]
    }
    return render_template(
        "tools_draft.html",
        tools_tab="draft",
        tool_i18n=_js_texts(DRAFT_UI_STRINGS),
        draft_formats=formats,
        draft_format=chosen,
        draft_format_name=formatDisplayNames.get(chosen, chosen),
        draft_format_ratings=format_ratings,
        draft_rating=ratings[0],
        draft_month=month,
        active_dex=active_dex,
        draft_species=species,
        draft_max_roster=draft_tools.MAX_ROSTER,
        draft_paste_max=PASTE_MAX_CHARS,
        draft_presets=preset_catalog,
        # Where a Pokemon's usage page lives for the format on screen. The
        # client appends the name; built here because only the server knows
        # the routing.
        draft_usage_base=url_for(
            "display_pokemon_page", format_code=chosen,
            rating_threshold=ratings[0], pokemon_name=""),
        draft_ability_presets=[
            {"id": aid, "label": label,
             "abilities": [{"id": a, "name": (abilityDetails.get(a) or {}).get("name", a)}
                           for a in ids]}
            for aid, label, ids in draft_tools.PRESET_ABILITIES
        ],
        draft_move_names=move_names,
        # Override the shared tools chrome so the nav's "Usage Stats" tab
        # follows the format picked here rather than the site default -- from
        # this page it was landing on an unrelated ladder.
        **dict(_tools_chrome(),
               selected_format=[chosen, formatDisplayNames.get(chosen, chosen)],
               selected_rating=ratings[0]),
    )


@draft_tools.per_roster
def _draft_species_list(dex, _roster):
    """Roster for a rule set, with sprites."""
    return [
        dict(s, sprite=get_pokemon_sprite(s["name"]))
        for s in draft_tools.species_list(dex)
    ]


@app.route("/tools/api/draft/species")
def tools_draft_species():
    """The species a rule set allows.

    Served rather than embedded three times over: Champions, National Dex and
    the SV dex together are ~2600 entries, and the page only ever needs the
    one whose format is selected.
    """
    dex = request.args.get("dex", draft_tools.DEFAULT_DEX)
    if dex not in draft_tools.DEXES:
        return jsonify({"error": "unknown dex"}), 400
    if dex == "champions":
        refresh_champions_roster()
    return jsonify({"dex": dex, "species": _draft_species_list(dex)})


@app.route("/tools/api/draft/resolve", methods=["GET", "POST"])
def tools_draft_resolve():
    """Turn pasted text into species ids.

    Split out from /scout so pasting a roster does not also load a usage file
    per Pokemon: resolution is the only thing the paste box needs, and the
    scout call that follows will fetch usage once for the merged roster.

    The page sends the text as a form. It used to be part of the address (GET,
    still answered for pages opened before that), and the server refuses an
    address of more than 4,094 characters: about 20 sets.
    """
    dex = request.values.get("dex", draft_tools.DEFAULT_DEX)
    if dex not in draft_tools.DEXES:
        dex = draft_tools.DEFAULT_DEX
    if dex == "champions":
        refresh_champions_roster()
    text = request.values.get("text", "")
    if len(text) > PASTE_MAX_CHARS:
        return jsonify({"error": "That paste is too long to import."}), 413
    ids, unknown = draft_tools.parse_roster(
        text.replace(",", "\n"), limit=None, dex=dex)
    room = draft_tools.MAX_ROSTER
    return jsonify({"species": _draft_species_payload(ids[:room], dex),
                    "more": ids[room:],  # named on the page as left out
                    "unknown": unknown, "dex": dex})


@app.route("/tools/api/draft/lookup")
def tools_draft_lookup():
    """Move and ability autocomplete across everything, not just the presets."""
    q = draft_tools.to_id(request.args.get("q", ""))
    if len(q) < 2:
        return jsonify([])
    out = []
    for move_id, info in (moveDetails or {}).items():
        name = info.get("name", move_id)
        if q in draft_tools.to_id(name):
            out.append({
                "kind": "move", "id": move_id, "name": name,
                "priority": info.get("priority", 0),
                "type": info.get("type", ""),
                "starts": draft_tools.to_id(name).startswith(q),
            })
    for ability_id, info in (abilityDetails or {}).items():
        name = info.get("name", ability_id)
        if q in draft_tools.to_id(name):
            out.append({
                "kind": "ability", "id": ability_id, "name": name,
                "starts": draft_tools.to_id(name).startswith(q),
            })
    out.sort(key=lambda r: (not r["starts"], r["kind"] != "move", r["name"]))
    return jsonify(out[:25])


@app.route("/tools/api/draft/scout")
def tools_draft_scout():
    """Coverage + Speed breakpoints for two rosters.

    Query: mine, theirs (comma-separated species ids or names), moves,
    abilities, fmt, rating, tailwind/scarf/para/trickroom toggles.
    """
    month = get_latest_month()
    fmt = request.args.get("fmt") or DEFAULT_META
    rating = request.args.get("rating") or "0"
    if not re.fullmatch(r"[a-z0-9]+", fmt) or not rating.isdigit():
        return jsonify({"error": "bad format"}), 400

    active_dex = draft_tools.dex_for_format(fmt)
    if active_dex == "champions":
        refresh_champions_roster()
    # Unresolved names are reported for BOTH sides. Dropping your own side's
    # silently meant a Pokemon you had added just vanished from the page --
    # and it vanishes for a real reason (Runerigus is not in the SV dex), so
    # the reason is exactly what needs saying.
    mine, mine_unknown = draft_tools.parse_roster(
        request.args.get("mine", "").replace(",", "\n"), dex=active_dex)
    theirs, theirs_unknown = draft_tools.parse_roster(
        request.args.get("theirs", "").replace(",", "\n"), dex=active_dex)
    unknown = list(dict.fromkeys(mine_unknown + theirs_unknown))

    move_ids = [m for m in (request.args.get("moves", "").split(",")) if m]
    ability_ids = [a for a in request.args.get("abilities", "").split(",") if a]
    # A preset expands into both: asking "who sets sun" and getting only Sunny
    # Day back would miss Torkoal, which is usually the answer.
    for preset in request.args.get("presets", "").split(","):
        if preset:
            move_ids.extend(draft_tools.preset_moves(preset))
            ability_ids.extend(draft_tools.preset_abilities(preset))
    move_ids = list(dict.fromkeys(move_ids))
    ability_ids = list(dict.fromkeys(ability_ids))

    # Which modifiers to ENUMERATE, not which to assume. The tool reports what
    # each option costs rather than asking the player to commit to one up
    # front -- that is the difference between "here is your Speed under
    # Tailwind" and "Tailwind is what gets you past Sneasler".
    known_mods = {m for m, _, _, _ in draft_tools.SPEED_MODIFIERS}
    my_modifiers = [m for m in request.args.get("my_mods", "").split(",")
                    if m in known_mods]
    their_modifiers = [m for m in request.args.get("their_mods", "").split(",")
                       if m in known_mods]
    theirs_mods, mine_mods = {}, {}

    # An unresolved name is usually one of two very different problems: a
    # typo, or a real Pokemon that this format's dex does not contain. Saying
    # which -- and where it does exist -- turns a dead end into a fix.
    elsewhere = {}
    for name in unknown:
        found = [d for d in draft_tools.DEXES
                 if d != active_dex and draft_tools.resolve_species(name, d)]
        if found:
            elsewhere[name] = found

    usage = _draft_usage(fmt, rating, mine + theirs, month)
    result = {
        "dex": active_dex,
        "unknownElsewhere": elsewhere,
        "usageBase": url_for("display_pokemon_page", format_code=fmt,
                            rating_threshold=rating, pokemon_name=""),
        "mine": _draft_species_payload(mine, active_dex),
        "theirs": _draft_species_payload(theirs, active_dex),
        "unknown": unknown,
        "moveNames": {
            m: (moveDetails.get(m) or {}).get("name", m) for m in move_ids
        },
        "movePriority": {
            m: (moveDetails.get(m) or {}).get("priority", 0) for m in move_ids
        },
        "conditionalPriority": draft_tools.CONDITIONAL_PRIORITY,
        "abilityNames": {
            a: (abilityDetails.get(a) or {}).get("name", a) for a in ability_ids
        },
    }
    for side, ids in (("mine", mine), ("theirs", theirs)):
        cov = draft_tools.coverage(ids, move_ids, dex=active_dex)
        result[side + "Coverage"] = draft_tools.attach_usage(cov, usage)
        result[side + "Abilities"] = draft_tools.ability_coverage(
            ids, ability_ids, dex=active_dex)

    # Speed: every one of yours planned against their whole roster, at every
    # nature rather than one the player had to choose in advance.
    result["natures"] = [0, 1]
    result["modifiers"] = [
        {"id": mid, "label": label, "kind": kind}
        for mid, label, _, kind in draft_tools.SPEED_MODIFIERS
    ]
    result["myModifiers"] = my_modifiers
    result["theirModifiers"] = their_modifiers
    result["speed"] = [
        plan for plan in (
            draft_tools.speed_plan(sid, theirs, nature=nat, mine=mine_mods,
                                   theirs=theirs_mods, dex=active_dex)
            for sid in mine for nat in (0, 1)
        ) if plan
    ]
    result["requirements"] = [
        draft_tools.speed_requirements(
            sid, theirs, dex=active_dex, my_modifiers=my_modifiers,
            their_modifiers=their_modifiers)
        for sid in mine
    ]
    result["underspeed"] = [
        u for u in (draft_tools.underspeed_plan(sid, theirs, theirs=theirs_mods,
                                                dex=active_dex)
                    for sid in mine) if u
    ]
    result["ladder"] = _draft_speed_ladder(
        mine, theirs, mine_mods, theirs_mods, active_dex)
    return jsonify(result)


def _draft_speed_ladder(mine, theirs, mine_mods, theirs_mods,
                        dex=draft_tools.DEFAULT_DEX):
    """Both rosters' Speed benchmarks merged into one sorted ladder.

    A Mega contributes its pre-Mega forme too: whether to Mega Evolve is
    decided during the game, so the slower row is a real state the ladder
    has to show rather than a hypothetical.
    """
    rows = []
    for side, ids, mods in (("theirs", theirs, theirs_mods),
                            ("mine", mine, mine_mods)):
        for sid in ids:
            for forme in draft_tools.forme_group(sid, dex):
                for b in draft_tools.benchmarks_for(forme["id"], dex=dex, **mods):
                    rows.append({**b, "side": side, "role": forme["role"]})
    rows.sort(key=lambda r: -r["speed"])
    return rows


@app.route("/replays/")
@app.route("/replays/<format_code>/")
def replays_page(format_code=None):
    chosen_format = format_code if format_code in REPLAY_FORMATS else REPLAY_FORMATS[0]
    return render_template(
        "replays.html",
        replay_formats=REPLAY_FORMATS,
        selected_replay_format=chosen_format,
        usage_formats={f for f in REPLAY_FORMATS if has_ladder_usage(f)},
        format_display_names=formatDisplayNames,
        selected_format=[DEFAULT_META, formatDisplayNames.get(DEFAULT_META, DEFAULT_META)],
        selected_rating="0",
        selected_pokemon="",
    )


# ─── VGCPastes Team Search ───────────────────────────────────────────────
def _vgcpastes_sprite(name):
    """Sprite for a sheet Pokémon name, falling back to the base form for
    Megas missing from the sprite index."""
    sprite = get_pokemon_sprite(name)
    if sprite == (0, 0) and name.lower().endswith("-mega"):
        sprite = get_pokemon_sprite(name[:-5])
    return sprite


def _item_icon_sprite(item_name):
    """Item icon (row, col) on itemicons-sheet.png, or None if unknown."""
    key = re.sub(r"[^a-z0-9]+", "", (item_name or "").lower())
    spritenum = itemDetails.get(key, {}).get("spritenum")
    if not spritenum:
        return None
    return list(divmod(spritenum, 16))


# {normalized: display} of every Pokémon and item name, for fuzzy spelling
# correction in the team search (built once; the source data is static).
_vgcpastes_vocab_mem = None


def _vgcpastes_vocab():
    global _vgcpastes_vocab_mem
    if _vgcpastes_vocab_mem is None:
        vocab = {}
        for source in (pokedexEntries, itemDetails):
            for entry in source.values():
                name = entry.get("name", "")
                key = re.sub(r"[^a-z0-9]", "", name.lower())
                if key:
                    vocab[key] = name
        _vgcpastes_vocab_mem = vocab
    return _vgcpastes_vocab_mem


def _ordinal(n):
    """1 -> "1st", 22 -> "22nd", 111 -> "111th"."""
    if n % 100 in (11, 12, 13):
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def _limitless_format_for_repo(repo_id):
    """Limitless format id for a teams repository's regulation, or None.

    Matches the repo's regulation token ("mb") against each available
    Limitless format's display name ("Regulation Set M-B"); only formats
    with cached team data qualify, so a retired regulation simply
    contributes nothing.
    """
    token = vgcpastes.REPOSITORIES.get(repo_id, {}).get("limitless_reg")
    if not token:
        return None
    for fid, disp in limitless_stats.get_available_formats().items():
        if _limitless_reg_token(fid, disp) == token:
            return fid
    return None


def _limitless_paste_text(entry):
    """Showdown-export text for a Limitless team, for the in-site viewer.

    Open teamsheets carry species/item/ability/tera/moves but no EVs or
    natures beyond what the API exposes; the text mirrors what pokepaste
    would serve so the existing client-side set parser renders it.
    """
    blocks = []
    for s in entry["team"]:
        lines = [s["pokemon"] + (f" @ {s['item']}" if s.get("item") else "")]
        if s.get("ability"):
            lines.append(f"Ability: {s['ability']}")
        if s.get("tera"):
            lines.append(f"Tera Type: {s['tera']}")
        if s.get("nature"):
            lines.append(f"{s['nature']} Nature")
        lines.extend(f"- {m}" for m in (s.get("moves") or []))
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _limitless_card(entry, index):
    """Reshape one Limitless team entry into the VGCPastes team dict shape
    so the teams API serializes both sources identically."""
    tournament = entry["tournament"] or {}
    date_iso = (tournament.get("date") or "")[:10]
    try:
        date_display = datetime.strptime(date_iso, "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        date_display = date_iso
    rank_bits = []
    if entry.get("placing"):
        rank = _ordinal(entry["placing"])
        if tournament.get("players"):
            rank += f" of {tournament['players']}"
        rank_bits.append(rank)
    record = entry.get("record") or {}
    if record.get("wins") is not None and record.get("losses") is not None:
        rec = f"{record['wins']}-{record['losses']}"
        if record.get("ties"):
            rec += f"-{record['ties']}"
        rank_bits.append(f"({rec})")
    return {
        "team_id": f"LL{index}",
        "source": "limitless",
        "description": tournament.get("name") or "Online Tournament",
        "player": entry.get("player", ""),
        "owner": "",
        "pokemon": [s["pokemon"] for s in entry["team"]],
        "items": [s.get("item") or "" for s in entry["team"]],
        "pokepaste": "",
        "has_evs": False,
        "code": "",
        "date": date_iso,
        "date_display": date_display,
        "event": "",
        "rank": " ".join(rank_bits),
        "source_link": (
            f"https://play.limitlesstcg.com/tournament/{tournament['id']}/standings"
            if tournament.get("id") else ""
        ),
        "report_link": "",
        "other_link": "",
        "paste_text": _limitless_paste_text(entry),
    }


def _limitless_slot_match(entry, terms):
    """True when all terms match one slot's search blob (Pokémon + item +
    ability + tera + nature + moves) — same slot scoping as the sheet
    search, just over the richer data open teamsheets carry."""
    return any(
        all(vgcpastes.has_term(slot, term) for term in terms)
        for slot in entry["search_slots"]
    )


def _limitless_repo_entries(repo_id, query, player_query, match_any):
    """Limitless team entries for a repository's regulation, filtered
    with the teams-page search semantics: the Pokémon query matches team
    slots only, the player query the player/tournament-name metadata.
    [] when the repo's regulation has no Limitless format with data."""
    format_id = _limitless_format_for_repo(repo_id)
    if not format_id:
        return []
    player_terms = player_query.strip().lower().split()
    groups = [g.split() for g in query.strip().lower().split(",")]
    groups = [g for g in groups if g]
    checks = []
    if groups:
        vocab = _vgcpastes_vocab()
        vocab_keys = list(vocab.keys())
        checks = [
            (g, vgcpastes._fuzzy_correct_group(g, vocab, vocab_keys))
            for g in groups
        ]
    combine = any if match_any else all
    entries = []
    for entry in limitless_stats.get_all_teams(format_id, pokedexEntries):
        _ensure_team_search_index(entry)
        if player_terms and not all(
            vgcpastes.has_term(entry["search_meta"], t) for t in player_terms
        ):
            continue
        if checks and not combine(
            _limitless_slot_match(entry, g)
            or (c is not None and _limitless_slot_match(entry, c))
            for g, c in checks
        ):
            continue
        entries.append(entry)
    return entries


@app.route("/teams/")
@app.route("/teams/<repo_id>/")
def teams_page(repo_id=vgcpastes.DEFAULT_REPOSITORY):
    if repo_id not in vgcpastes.REPOSITORIES:
        return redirect(url_for("teams_page"))
    return render_template(
        "teams.html",
        repositories=vgcpastes.repository_list(),
        selected_repo=repo_id,
        selected_repo_name=vgcpastes.REPOSITORIES[repo_id]["display"],
        code_label=vgcpastes.REPOSITORIES[repo_id]["code_label"],
        vgcpastes_attribution=vgcpastes.ATTRIBUTION_TEXT,
        vgcpastes_attribution_url=vgcpastes.ATTRIBUTION_URL,
        vgcpastes_sheet_url=vgcpastes.SHEET_URL,
        selected_format=[DEFAULT_META, formatDisplayNames.get(DEFAULT_META, DEFAULT_META)],
        selected_rating="0",
        selected_pokemon="",
    )


def _vgcpastes_team_json(t):
    """Serialize one VGCPastes-shaped team dict for the teams-page JSON
    (sheet teams and reshaped Limitless teams share this shape)."""
    return {
        "team_id": t["team_id"],
        "description": t["description"],
        "player": t["player"],
        "owner": t["owner"],
        "pokemon": [
            {
                "name": name,
                "item": t["items"][i] if i < len(t["items"]) else "",
                "sprite": list(_vgcpastes_sprite(name)),
                "item_sprite": _item_icon_sprite(
                    t["items"][i] if i < len(t["items"]) else ""
                ),
            }
            for i, name in enumerate(t["pokemon"])
        ],
        "pokepaste": t["pokepaste"],
        "has_evs": t["has_evs"],
        "code": t["code"],
        "date": t["date"],
        "date_display": t["date_display"],
        "event": t["event"],
        "rank": t["rank"],
        "source_link": t["source_link"],
        "report_link": t["report_link"],
        "other_link": t["other_link"],
        "source": t.get("source", ""),
        "paste_text": t.get("paste_text", ""),
    }


@app.route("/teams/api/<repo_id>/")
def api_vgcpastes_teams(repo_id):
    """Search VGCPastes teams. `q` splits on commas into groups; within a
    group every term must match the same team slot (Pokémon + held item),
    so "kingambit focus sash, garchomp" finds a Kingambit holding a Focus
    Sash alongside a Garchomp. `player` searches the team metadata
    (player, event, rank, team ID) separately, so Pokémon searches never
    match player names. `mode=any` accepts teams matching any group
    instead of all groups. Newest teams first; paged via offset/limit."""
    if repo_id not in vgcpastes.REPOSITORIES:
        return jsonify({"error": "Unknown repository"}), 404
    query = request.args.get("q", "")
    limit = min(whole_number(request.args.get("limit", "")) or 60, 300)
    offset = max(request.args.get("offset", type=int) or 0, 0)
    sort = request.args.get("sort", "newest")
    if sort not in ("newest", "oldest", "random"):
        sort = "newest"
    teams, total = vgcpastes.search_teams(
        repo_id,
        query,
        player_query=request.args.get("player", ""),
        require_evs=request.args.get("evs") == "1",
        require_code=request.args.get("code") == "1",
        require_report=request.args.get("report") == "1",
        match_any=request.args.get("mode") == "any",
        vocab=_vgcpastes_vocab(),
        sort=sort,
        seed=request.args.get("seed", type=int),
    )
    return jsonify({
        "total": total,
        "offset": offset,
        "code_label": vgcpastes.REPOSITORIES[repo_id]["code_label"],
        "teams": [_vgcpastes_team_json(t) for t in teams[offset:offset + limit]],
    })


@app.route("/teams/api/<repo_id>/limitless/")
def api_vgcpastes_limitless(repo_id):
    """Archetype-grouped Limitless online-tournament teams for the teams
    page's collapsible section. Identical 6-Pokémon rosters pool into one
    archetype ranked by pooled Swiss points (the tournaments hub's Top
    Teams semantics); runs inside an archetype rank by their own points.
    `q`/`player`/`mode` reuse the page's search semantics; the page's
    newest/oldest/random sort deliberately does not apply here — the
    section always leads with the best-performing teams."""
    if repo_id not in vgcpastes.REPOSITORIES:
        return jsonify({"error": "Unknown repository"}), 404
    if _limitless_format_for_repo(repo_id) is None:
        return jsonify({"available": False, "total": 0, "archetypes": []})
    entries = _limitless_repo_entries(
        repo_id,
        request.args.get("q", ""),
        request.args.get("player", ""),
        request.args.get("mode") == "any",
    )
    archetypes = limitless_stats.group_team_archetypes(entries)
    result = []
    n = 0
    for group in archetypes[:50]:
        points = group["points"]
        players = []
        for e in group["players"][:30]:
            players.append(_vgcpastes_team_json(_limitless_card(e, n)))
            n += 1
        result.append({
            "pokemon": [
                {"name": name, "sprite": list(_vgcpastes_sprite(name))}
                for name in group["pokemon"]
            ],
            "count": group["count"],
            "points": int(points) if points == int(points) else points,
            "win_rate": group["win_rate"],
            "best_placing": group["best_placing"],
            "total_players": len(group["players"]),
            "players": players,
        })
    return jsonify({"available": True, "total": len(entries), "archetypes": result})


@app.route("/teams/api/<repo_id>/paste/<team_id>")
def api_vgcpastes_paste(repo_id, team_id):
    """Return the raw Showdown text of a team's Pokepaste for the in-site
    team viewer. Pastes are immutable and cached on disk after first fetch."""
    if repo_id not in vgcpastes.REPOSITORIES:
        return jsonify({"error": "Unknown repository"}), 404
    team = vgcpastes.get_team(repo_id, team_id)
    if team is None:
        return jsonify({"error": "Unknown team"}), 404
    text = vgcpastes.get_paste_text(team["pokepaste"], repo_id)
    if text is None:
        return jsonify({"error": "Paste unavailable"}), 502
    return jsonify({"url": team["pokepaste"], "text": text})


# ─── Spread Solver (Tools) ───────────────────────────────────────────────
# Reverse-engineers a Pokémon's EVs from what its battles showed: damage dealt,
# damage taken, and who moved first. The solving runs entirely in the browser
# against the bundled @smogon/calc; the server's job is to hand the page the
# priors it reasons over -- base stats and ladder spread usage (compile_calc_data)
# plus the real EV spreads players published, scraped out of VGCPastes.

EV_CORPUS_CACHE_DIR = os.path.join("cache", "ev_corpus")
os.makedirs(EV_CORPUS_CACHE_DIR, exist_ok=True)
EV_CORPUS_TTL = 12 * 3600
# Pastes come from the published copy (vgcpastes.published_pastes), all of a
# repository in memory at once. Without it a miss costs one Pokepaste fetch per
# team, so cap how many teams a species consults and give the whole batch a
# deadline. Pastes are immutable and cached on disk forever, so the corpus
# fills in across visits rather than in one hit.
EV_CORPUS_MAX_TEAMS = 30
EV_CORPUS_WORKERS = 6
EV_CORPUS_DEADLINE = 9.0
EV_CORPUS_PARTIAL_TTL = 10 * 60


def _vgcpastes_repo_for_format(format_code):
    """VGCPastes repository whose regulation matches a usage format, or None.

    Matches the format's reg suffix (gen9championsvgc2026regmb -> "mb")
    against each repository's regulation token, the same way
    limitless_format_for() pairs a format with its Limitless counterpart.
    """
    match = re.search(r"reg([a-z0-9]+)$", normalize_format(format_code or ""))
    if not match:
        return None
    for repo_id, repo in vgcpastes.REPOSITORIES.items():
        if repo.get("limitless_reg") == match.group(1):
            return repo_id
    return None


def _ev_corpus_cache_path(repo_id, pokemon_name):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", f"{repo_id}__{pokemon_name}")
    return os.path.join(EV_CORPUS_CACHE_DIR, safe + ".json")


def _ev_corpus_cache_read(path):
    """Return the cached corpus if it is still fresh, else None. Partial
    results (a fetch deadline was hit) expire much sooner so the missing
    pastes get another chance."""
    try:
        payload = load_data_file(path)
        if not isinstance(payload, dict):
            return None
        ttl = EV_CORPUS_PARTIAL_TTL if payload.get("partial") else EV_CORPUS_TTL
        if time.time() - os.path.getmtime(path) > ttl:
            return None
        return payload
    except Exception:
        return None


def _ev_corpus_cache_write(path, payload):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        os.replace(tmp, path)
    except Exception:
        pass


def _ev_corpus_candidate_teams(repo_id, pokemon_name):
    """VGCPastes teams that published EVs and ran this Pokémon, newest first."""
    base_key = base_species_key(pokemon_name)
    required_item = _mega_required_items.get(pokemon_name.lower(), "").lower()
    matches = []
    for team in vgcpastes.get_teams(repo_id):
        if not team.get("has_evs") or not team.get("pokepaste"):
            continue
        for i, name in enumerate(team.get("pokemon", [])):
            if base_species_key(name) != base_key:
                continue
            # A Mega page wants the set that actually holds the stone; the
            # sheet's own slot name already resolves the forme, but the paste
            # lists the base species, so the item is what identifies it.
            item = team["items"][i] if i < len(team.get("items", [])) else ""
            if required_item and (item or "").lower() != required_item:
                continue
            matches.append(team)
            break
    # A paste the published copy holds is already in memory, and parsing one
    # takes half a millisecond, so every such team counts. Only pastes it
    # lacks -- all of them without it, a new team's with it -- cost a
    # pokepast.es round trip, and those stay capped.
    held = vgcpastes.published_pastes(repo_id)
    kept, live = [], 0
    for team in matches:
        if vgcpastes.paste_id(team["pokepaste"]) not in held:
            if live >= EV_CORPUS_MAX_TEAMS:
                continue
            live += 1
        kept.append(team)
    return kept


def community_ev_spreads(format_code, pokemon_name):
    """Published EV spreads for one species, grouped by identical spread.

    Returns (spreads, meta). Spreads are sorted by how many teams ran them, so
    the solver can treat a spread five players brought as a stronger prior than
    a one-off.
    """
    repo_id = _vgcpastes_repo_for_format(format_code)
    if not repo_id:
        return [], {"repo": "", "teams": 0, "partial": False}

    path = _ev_corpus_cache_path(repo_id, pokemon_name)
    cached = _ev_corpus_cache_read(path)
    if cached is not None:
        return cached.get("spreads", []), cached.get("meta", {})

    teams = _ev_corpus_candidate_teams(repo_id, pokemon_name)
    base_key = base_species_key(pokemon_name)
    required_item = _mega_required_items.get(pokemon_name.lower(), "").lower()
    deadline = time.time() + EV_CORPUS_DEADLINE

    def fetch(team):
        if time.time() > deadline:
            return None
        return team, vgcpastes.get_paste_text(team["pokepaste"], repo_id)

    fetched = []
    if teams:
        # All of these pastes are in one file. Ask for it here, where the wait
        # for it is limited, not in the pool's threads, where it is not.
        vgcpastes.published_pastes(repo_id)
        with ThreadPoolExecutor(max_workers=EV_CORPUS_WORKERS) as pool:
            fetched = [r for r in pool.map(fetch, teams) if r and r[1]]

    grouped = OrderedDict()
    for team, text in fetched:
        sets, _ = parse_showdown_paste(text, format_code)
        for entry in sets:
            if base_species_key(entry["species"]) != base_key:
                continue
            if required_item and (entry.get("item") or "").lower() != required_item:
                continue
            if not entry.get("hasSpread"):
                continue
            key = f"{entry['nature']}:{'/'.join(str(v) for v in entry['evs'])}"
            group = grouped.setdefault(key, {
                "nature": entry["nature"],
                "evs": dict(zip(STAT_KEYS, entry["evs"])),
                "ivs": dict(zip(STAT_KEYS, entry["ivs"])),
                "items": {},
                "abilities": {},
                "count": 0,
                "teams": [],
            })
            group["count"] += 1
            for field, source in (("items", "item"), ("abilities", "ability")):
                value = entry.get(source) or ""
                if value:
                    group[field][value] = group[field].get(value, 0) + 1
            if len(group["teams"]) < 6:
                group["teams"].append({
                    "player": team.get("player", ""),
                    "event": team.get("event", ""),
                    "rank": team.get("rank", ""),
                    "date": team.get("date_display", ""),
                    "pokepaste": team.get("pokepaste", ""),
                })

    spreads = sorted(grouped.values(), key=lambda g: -g["count"])
    meta = {
        "repo": repo_id,
        "repo_name": vgcpastes.REPOSITORIES[repo_id]["display"],
        "teams": len(fetched),
        "candidates": len(teams),
        "partial": len(fetched) < len(teams),
    }
    _ev_corpus_cache_write(path, {
        "spreads": spreads, "meta": meta, "partial": meta["partial"],
    })
    return spreads, meta


@app.route("/api/tools/solver-format/<format_code>")
def api_solver_format(format_code):
    """What the Spread Solver needs to open a case whose format has left its
    list: a name for the list, the month to read, the ratings and the rules.

    The month is the format's last busy one. While the index that knows it
    can't be had, it is the one the case was saved in (?month=).
    """
    past_formats.index(needed=True)
    battles = past_formats.battles(format_code)
    month = past_formats.busy_month(battles) if battles else request.args.get("month", "")
    ratings = []
    if not is_champions_game_format(format_code):
        ratings = get_valid_rating_thresholds(format_code, month)
    if not ratings:
        if upstream.missed():
            raise UsageStatsLate
        return jsonify({"error": "No data found"}), 404
    name = formatDisplayNames.get(format_code, format_code)
    return jsonify({
        "label": f"{name} · {month_label(month)}",
        "month": month,
        "ratings": ratings,
        "rules": battle_rules.summary(format_code),
    })


@app.route("/api/tools/spread-context/<format_code>/<rating_threshold>/<pokemon_name>")
def api_spread_context(format_code, rating_threshold="", pokemon_name=""):
    """Everything the Spread Solver needs about one species: base stats, the
    EV rules of its format, ladder spread usage, and published EV spreads.

    `?community=0` skips the Pokepaste corpus (the only slow half) so the page
    can render a Pokémon immediately and fill its priors in afterwards.
    """
    month = request.args.get("month", None)
    data = compile_calc_data(format_code, rating_threshold, pokemon_name, month)
    if data is None:
        return jsonify({"error": "No data found"}), 404

    champions = data.get("isChampions")
    payload = {
        key: data[key]
        for key in (
            "name", "calcSpecies", "calcGeneration", "types", "weightkg",
            "baseStats", "speciesOverrides", "level", "isChampions",
            "averageStats", "allAbilities", "allItems", "topMoves",
            "topAbility", "topItem", "topTera", "formeOrder", "hasUsageData",
        )
        if key in data
    }
    payload["sprite"] = list(_vgcpastes_sprite(data["name"]))
    payload["battle_rules"] = battle_rules.summary(format_code)
    # Champions builds spend 66 stat points (max 32 each, any increment) on a
    # different stat formula; everything else spends EVs the cartridge way.
    # Gens 1 and 2 have no limit on the total, so every stat can be full.
    if champions:
        ev_rules = {"perStat": 32, "total": 66, "step": 1, "label": "SP", "hasIvs": False}
    else:
        total = 6 * 252 if battle_rules.generation(format_code) <= 2 else 508
        ev_rules = {"perStat": 252, "total": total, "step": 4, "label": "EV", "hasIvs": True}
    payload["evRules"] = ev_rules
    payload["usageSpreads"] = [
        {"nature": s["nature"], "evs": s["evs"], "ivs": s["ivs"], "weight": s["weight"]}
        for s in data.get("allSpreads", [])[:400]
    ]

    if request.args.get("community") == "0":
        payload["communitySpreads"] = []
        payload["communityMeta"] = {"skipped": True}
    else:
        spreads, meta = community_ev_spreads(format_code, data["name"])
        payload["communitySpreads"] = spreads
        payload["communityMeta"] = meta
    return jsonify(payload)


def _replay_pokemon_filter(text):
    """The Pokemon typed in the replay searcher, separated by commas, as
    replay team lists name them; what was typed that is no Pokemon; and whether
    any of them is a form the lists do not tell apart."""
    names = []
    unknown = []
    form_lost = False
    for poke in text.split(","):
        word = poke.strip().lower()
        if not word:
            continue
        matched = fuzzy_match(word, pokedexEntries.keys())
        if matched:
            poke_name = pokedexEntries[matched]["name"]
            names.append(team_list_name(poke_name))
            form_lost = form_lost or is_form_not_in_replays(poke_name)
        else:
            unknown.append(poke.strip())
    return names, unknown, form_lost


def _replay_results(pokemon_search, all_pokemon, search):
    """The searcher's answer: what search() finds for the Pokemon typed, as a
    plain list, with headers for the notes above it.

    No team has a Pokemon that does not exist, so a name that is none finds
    nothing, unless others were typed and any of them will do."""
    names, unknown, form_lost = _replay_pokemon_filter(pokemon_search)
    found = search(names) if not unknown or (names and not all_pokemon) else []
    response = jsonify(found)
    if form_lost:
        response.headers["X-Replays-Base-Form"] = "1"
    if unknown:
        # As JSON, which is ASCII whatever was typed, and no longer than a
        # header should be.
        response.headers["X-Replays-Unknown"] = json.dumps([name[:40] for name in unknown[:6]])
    return response


@app.route("/replays/api/search")
def replay_search():
    filter_battleused = request.args.get("filter_battleused") == "true"
    filter_rating_enabled = request.args.get("filter_rating_enabled") == "true"
    filter_usage_score_enabled = request.args.get("filter_usage_score_enabled") == "true"
    filter_winner = request.args.get("filter_winner") == "true"
    filter_all_pokemon = request.args.get("filter_all_pokemon") == "true"
    # Default-on, unlike every other flag here: a missing param means the box
    # was never unchecked, so bots stay hidden.
    filter_bots = request.args.get("filter_bots", "true") != "false"

    pokemon_search = request.args.get("pokemon_search", "")
    filter_players = request.args.get("filter_players", "")
    filter_format = request.args.get("filter_format", REPLAY_FORMATS[0])
    filter_rating = request.args.get("filter_rating", "0")
    filter_usage_score = request.args.get("filter_usage_score", "0")

    filters = {
        "teamused": filter_battleused,
        "rating": 0,
        "winner": filter_winner,
        "filter_all_pokemon": filter_all_pokemon,
        "player_search": [p for p in filter_players.split(",") if p.strip()],
        "usage_score": 0,
        "filter_bots": filter_bots,
    }

    if filter_rating_enabled:
        filters["rating"] = whole_number(filter_rating) or 0
    # Decimals too: that is how the scores are shown.
    if filter_usage_score_enabled and re.fullmatch(r"\d+(\.\d+)?", filter_usage_score.strip()):
        filters["usage_score"] = float(filter_usage_score)

    return _replay_results(
        pokemon_search, filter_all_pokemon,
        lambda names: find_replays(names, filter_format, filters=filters),
    )


@app.route("/replays/api/default")
def replay_default():
    return jsonify(get_default_replays())


@app.route("/replays/api/rankings")
def replay_rankings():
    format_name = request.args.get("format", REPLAY_FORMATS[0])
    limit = min(whole_number(request.args.get("limit", "")) or 50, 200)
    pokemon_search = request.args.get("pokemon_search", "")
    filter_all_pokemon = request.args.get("filter_all_pokemon", "true") == "true"

    return _replay_results(
        pokemon_search, filter_all_pokemon,
        lambda names: stream_team_rankings(format_name, names or None, filter_all_pokemon, limit),
    )


@app.route("/replays/watch/<replay_id>")
def watch_replay(replay_id):
    return render_template("watch.html", replay_id=replay_id)


# ─── Tournament Usage Integration ─────────────────────────────────────────

TOURNAMENT_DATA_DIR = os.path.join(DATA_DIRECTORY, "tournaments")
os.makedirs(TOURNAMENT_DATA_DIR, exist_ok=True)

_tournament_formats_cache = None


def get_tournament_formats():
    """Return set of normalized format codes that have tournament data."""
    global _tournament_formats_cache
    if _tournament_formats_cache is not None:
        return _tournament_formats_cache
    tournaments = load_tournament_list()
    _tournament_formats_cache = {
        normalize_format(t["format"])
        for t in tournaments
        if t.get("format")
    }
    return _tournament_formats_cache


def load_tournament_list():
    """Load tournament index, sorted newest first. Filters out tournaments with no team data.

    Of two events on the same day the bigger comes first, and so is the one a
    tournament page opens on -- the order the scraper writes the index in.
    """
    index_path = os.path.join(TOURNAMENT_DATA_DIR, "tournaments_index.json")
    data = load_data_file(index_path)
    if not data:
        # Fallback: scan directories
        data = []
        if os.path.isdir(TOURNAMENT_DATA_DIR):
            for tid in os.listdir(TOURNAMENT_DATA_DIR):
                meta_path = os.path.join(TOURNAMENT_DATA_DIR, tid, "metadata.json")
                if os.path.exists(meta_path):
                    meta = load_data_file(meta_path)
                    if meta:
                        data.append(meta)
    # Only keep tournaments that have team data scraped
    tournaments = [t for t in data if t.get("teams_scraped", 0) > 0]
    tournaments.sort(key=lambda t: (t.get("date", ""), t.get("total_players") or 0), reverse=True)
    return tournaments


def load_tournament_aggregated(tournament_id):
    """Load aggregated usage data for a tournament."""
    path = os.path.join(TOURNAMENT_DATA_DIR, tournament_id, "aggregated.json")
    return load_data_file(path) or {}


def load_tournament_players(tournament_id):
    """Load player data for a tournament."""
    path = os.path.join(TOURNAMENT_DATA_DIR, tournament_id, "players.json")
    return load_data_file(path) or []


# Day filters are hierarchical: top8 > top16 > day2 > day1
_DAY_HIERARCHY = {"top8": 4, "top16": 3, "day2": 2, "day1": 1}


def player_passes_day_filter(player, day_filter):
    """True when the player reached at least the filtered day/cut."""
    if day_filter == "all":
        return True
    required = _DAY_HIERARCHY.get(day_filter, 0)
    return _DAY_HIERARCHY.get(player.get("day_reached", "day1"), 1) >= required


def compute_official_win_rate(players, day_filter, pokemon_name):
    """Pooled final-record win rate of teams that used a Pokemon.

    Sums the final Swiss+cut records (RK9 stores no ties) of every
    player passing the day filter whose team includes the Pokemon.
    Returns a percentage, or None when no games are recorded.
    """
    target = pokemon_name.lower()
    wins = losses = 0
    for player in players:
        if not player.get("team"):
            continue
        if not player_passes_day_filter(player, day_filter):
            continue
        if target not in (s["pokemon"].lower() for s in player["team"]):
            continue
        record = player.get("record") or {}
        wins += record.get("wins", 0) or 0
        losses += record.get("losses", 0) or 0
    total = wins + losses
    if not total:
        return None
    return round(wins / total * 100, 1)


def build_move_tooltip(move_name):
    """Build tooltip text for a move from the move database."""
    move_key = re.sub(r"[^a-z0-9]+", "", move_name.lower())
    move_info = moveDetails.get(move_key, {})
    if not move_info:
        return move_name
    bp = move_info.get("basePower", "N/A")
    if bp == 0:
        bp = "N/A"
    acc = move_info.get("accuracy", "N/A")
    if acc is True:
        acc = "N/A"
    return (
        f"{move_info.get('type', '')} ({move_info.get('category', '')})\n"
        f"Base Power: {bp}\n"
        f"Accuracy: {acc}\n"
        f"Priority: {move_info.get('priority', 0)}\n"
        f"{move_info.get('desc', 'No info.')}"
    )


def _pre_mega_entry(pokemon_name, dex_entry):
    """The pokedex entry a Mega forme evolved from, or {} if not a Mega.

    Trims the name at "-Mega" rather than trusting baseSpecies, which points
    at the species (Meowstic-F-Mega -> "Meowstic", the male forme with
    Prankster) instead of the forme that actually Mega Evolved (Meowstic-F,
    with Competitive).
    """
    trimmed = re.split(r"-Mega\b", pokemon_name, 1)[0]
    if trimmed != pokemon_name:
        entry = pokedexEntries.get(re.sub(r"[^a-z0-9]+", "", trimmed.lower()))
        if entry:
            return entry
    base = dex_entry.get("baseSpecies") or ""
    return pokedexEntries.get(re.sub(r"[^a-z0-9]+", "", base.lower())) or {}


def _correct_tournament_counts(counts, category, pokemon_name):
    """Snap typo'd decklist ability/move names to the Pokémon's legal options
    and merge the corrected counts ("Tough Skin" folds into "Rough Skin").
    Abilities that still don't resolve to a legal one are dropped (a
    Mawile-Mega slot listing Inner Focus is a data-entry mixup, not usage)."""
    drop_illegal = False
    if category == "abilities":
        # A Mega slot's decklist can list either the battling forme's ability
        # (Huge Power) or the pre-Mega one it was entered with (Intimidate),
        # so both formes' abilities are legal.
        dex = pokedexEntries.get(re.sub(r"[^a-z0-9]+", "", pokemon_name.lower())) or {}
        pre_mega = _pre_mega_entry(pokemon_name, dex)
        legal = {
            re.sub(r"[^a-z0-9]+", "", n.lower()): n
            for entry in (dex, pre_mega)
            for n in (entry.get("abilities") or {}).values()
        }
        known = _known_names(abilityDetails)
        cutoff = 0.6
        drop_illegal = bool(legal)
    else:
        legal = _champions_learnable_moves(pokemon_name)
        known = _known_names(moveDetails)
        cutoff = 0.7
    merged = {}
    for name, count in counts.items():
        fixed = correct_scanned_name(name, legal, known, cutoff)
        if drop_illegal and re.sub(r"[^a-z0-9]+", "", fixed.lower()) not in legal:
            continue
        merged[fixed] = merged.get(fixed, 0) + count
    return merged


def compile_tournament_category(poke_data, category, total_count, pokemon_name=""):
    """Convert tournament aggregated counts into display lists."""
    data = poke_data.get(category, {})
    if pokemon_name and category in ("abilities", "moves"):
        data = _correct_tournament_counts(data, category, pokemon_name)
    total = max(total_count, 1)
    sorted_keys = sorted(data.keys(), key=lambda k: data[k], reverse=True)

    if category == "items":
        result = []
        for k in sorted_keys:
            item_key = re.sub(r"[^a-z0-9]+", "", k.lower())
            info = itemDetails.get(item_key, {"name": k, "desc": "No info.", "spritenum": 0})
            result.append([
                info.get("name", k),
                "{:.1f}".format(round(data[k] / total * 100, 1)),
                info.get("desc", "No info."),
                divmod(info.get("spritenum", 0), 16),
            ])
        return result

    if category == "abilities":
        result = []
        for k in sorted_keys:
            ability_key = re.sub(r"[^a-z0-9]+", "", k.lower())
            info = abilityDetails.get(ability_key, {"name": k, "desc": "No info."})
            result.append([
                info.get("name", k),
                "{:.1f}".format(round(data[k] / total * 100, 1)),
                info.get("desc", "No info."),
            ])
        return result

    if category == "moves":
        result = []
        for k in sorted_keys:
            move_key = re.sub(r"[^a-z0-9]+", "", k.lower())
            info = moveDetails.get(move_key, {"name": k})
            result.append([
                info.get("name", k),
                "{:.1f}".format(round(data[k] / total * 100, 1)),
                build_move_tooltip(k),
            ])
        return result

    if category == "tera_types":
        return [
            [k, "{:.1f}".format(round(data[k] / total * 100, 1))]
            for k in sorted_keys
        ]

    if category == "natures":
        nature_info = {
            "Adamant": "+Atk / -SpA", "Brave": "+Atk / -Spe",
            "Lonely": "+Atk / -Def", "Naughty": "+Atk / -SpD",
            "Bold": "+Def / -Atk", "Relaxed": "+Def / -Spe",
            "Impish": "+Def / -SpA", "Lax": "+Def / -SpD",
            "Modest": "+SpA / -Atk", "Quiet": "+SpA / -Spe",
            "Mild": "+SpA / -Def", "Rash": "+SpA / -SpD",
            "Calm": "+SpD / -Atk", "Sassy": "+SpD / -Spe",
            "Gentle": "+SpD / -Def", "Careful": "+SpD / -SpA",
            "Timid": "+Spe / -Atk", "Hasty": "+Spe / -Def",
            "Jolly": "+Spe / -SpA", "Naive": "+Spe / -SpD",
            "Hardy": "Neutral", "Docile": "Neutral",
            "Serious": "Neutral", "Bashful": "Neutral", "Quirky": "Neutral",
        }
        return [
            [k, "{:.1f}".format(round(data[k] / total * 100, 1)),
             nature_info.get(k, "")]
            for k in sorted_keys
        ]

    return [
        [k, "{:.1f}".format(round(data[k] / total * 100, 1))]
        for k in sorted_keys
    ]


def compile_tournament_teammates(poke_data, total_count):
    """Build teammates list with sprites from tournament data."""
    teammates = poke_data.get("teammates", {})
    total = max(total_count, 1)
    sorted_mates = sorted(teammates.keys(), key=lambda k: teammates[k], reverse=True)
    return [
        [
            name,
            "{:.1f}".format(round(teammates[name] / total * 100, 1)),
            get_pokemon_sprite(name),
        ]
        for name in sorted_mates
    ]


def _overview_with_sprites(overview):
    """Attach sprite-sheet coordinates to every overview row.

    Sprites are stored as lists so the dict is JSON-safe as-is (the
    overview rides along in both the page context and the hub API).
    """
    if not overview:
        return None
    for stage in overview["stages"]:
        for row in stage["rows"]:
            row["sprite"] = list(get_pokemon_sprite(row["name"]))
    for transition in overview["movers"]:
        for side in ("gains", "drops"):
            for row in transition[side]:
                row["sprite"] = list(get_pokemon_sprite(row["name"]))
    return overview


def compile_tournament_page_data(tournament_id="", day_filter="all", pokemon_name=""):
    """Compile all data needed for the tournament page."""
    tournaments = load_tournament_list()
    if not tournaments:
        return None

    # Resolve tournament
    chosen = None
    if tournament_id:
        chosen = next((t for t in tournaments if t["id"] == tournament_id), None)
    if not chosen:
        chosen = tournaments[0]

    # Load aggregated data
    agg = load_tournament_aggregated(chosen["id"])
    if not agg:
        return None

    # Get data for the selected day filter; an address can name one that is none
    if day_filter not in _DAY_FILTER_LABELS:
        day_filter = "all"
    filter_data = agg.get(day_filter, agg.get("all", {}))
    pokemon_index = filter_data.get("pokemon", {})
    total_teams = filter_data.get("total_teams", 1)

    if not pokemon_index:
        return None

    # Sort Pokemon by usage
    sorted_pokemon = sorted(
        pokemon_index.keys(),
        key=lambda n: pokemon_index[n].get("usage_pct", 0),
        reverse=True,
    )

    # Resolve selected Pokemon
    selected_pokemon = sorted_pokemon[0] if sorted_pokemon else ""
    if pokemon_name:
        matched = fuzzy_match(pokemon_name, list(pokemon_index.keys()))
        if matched:
            selected_pokemon = matched

    if not selected_pokemon or selected_pokemon not in pokemon_index:
        return None

    poke_data = pokemon_index[selected_pokemon]
    usage_pct = poke_data.get("usage_pct", 0)
    usage_count = poke_data.get("usage_count", 0)
    rank = sorted_pokemon.index(selected_pokemon) + 1
    win_rate = compute_official_win_rate(
        load_tournament_players(chosen["id"]), day_filter, selected_pokemon
    )

    # Compile data lists
    moves_list = compile_tournament_category(poke_data, "moves", usage_count, selected_pokemon)
    items_list = compile_tournament_category(poke_data, "items", usage_count)
    abilities_list = compile_tournament_category(poke_data, "abilities", usage_count, selected_pokemon)
    tera_types_list = compile_tournament_category(poke_data, "tera_types", usage_count)
    natures_list = compile_tournament_category(poke_data, "natures", usage_count)
    teammates_list = compile_tournament_teammates(poke_data, usage_count)

    # Base stats and types from pokedex (pass dummy truthy dict so compile_top_data doesn't bail)
    base_stats = compile_top_data({"_": 1}, selected_pokemon, "Stats") if pokedexEntries else []
    pokemon_types = compile_top_data({"_": 1}, selected_pokemon, "Types") if pokedexEntries else []

    # Build pokemon list for sidebar
    pokemon_names = []
    for name in sorted_pokemon:
        pct = pokemon_index[name].get("usage_pct", 0)
        pokemon_names.append([
            name,
            "{:.1f}".format(pct),
            get_pokemon_sprite(name),
        ])

    # Per-stage usage overview (Day 1 / Day 2 / Top Cut with deltas and
    # biggest movers), shown in the right panel until a Pokemon is picked.
    overview = _overview_with_sprites(insights.official_stage_usage_report(agg))

    return {
        "tournaments": tournaments,
        "selected_tournament": chosen,
        "overview": overview,
        "day_filter": day_filter,
        "day_options": ["all", "day2", "top16", "top8"],
        "pokemon_names": pokemon_names,
        "selected_pokemon": selected_pokemon,
        "current_pokemon": [selected_pokemon, usage_pct, rank, get_pokemon_sprite(selected_pokemon)],
        "win_rate": "{:.1f}".format(win_rate) if win_rate is not None else "-",
        "base_stats": base_stats,
        "pokemon_types": pokemon_types,
        "moves_list": moves_list,
        "items_list": items_list,
        "abilities_list": abilities_list,
        "tera_types_list": tera_types_list,
        "natures_list": natures_list,
        "teammates_list": teammates_list,
        "total_teams": total_teams,
    }


_DAY_FILTER_LABELS = {"day2": "Day 2", "top16": "Top 16", "top8": "Top 8"}


def _hub_og_description(source, ctx, og_pokemon):
    """Link-preview description for the tournament hub (Discord/Twitter).

    Names the tournament/format and its team count; adds the selected
    Pokemon's stats when the link targets one, else the top usage pick.
    """
    teams = ctx.get("total_teams", 0)
    if source == "official":
        day = _DAY_FILTER_LABELS.get(ctx.get("day_filter", "all"))
        scope = f"{teams} {day} teams" if day else f"{teams} teams"
        head = f"{ctx['selected_tournament']['name']}: Pokemon usage stats from {scope}."
    elif source == "limitless_event":
        ev = ctx["selected_event"]
        players = ev.get("players") or 0
        played = f" ({players} players)" if players else ""
        head = f"{ev['name']}{played}: Pokemon usage stats from {teams} public teams."
    else:
        head = (
            f"{ctx['selected_format_name']}: online usage stats from {teams} teams "
            f"across {ctx['tournament_count']} Limitless tournaments "
            f"in the last {ctx['window_days']} days."
        )
    mon = ctx.get("current_pokemon")
    if not mon:
        return head
    name, pct, rank = mon[0], mon[1], mon[2]
    if og_pokemon:
        line = f" {name}: {pct:.1f}% usage (#{rank})"
        if ctx.get("win_rate") not in (None, "-"):
            line += f", {ctx['win_rate']}% win rate"
        return head + line + "."
    return head + f" Top pick: {name} ({pct:.1f}% of teams)."


def _render_tournament_hub(source, data, og_pokemon=""):
    """Render the merged tournament stats page for either data source.

    The sidebar always lists both official (RK9) tournaments and Limitless
    online formats, whichever source is currently selected. `og_pokemon`
    marks that the URL targets a specific Pokemon, which switches the
    link preview to that Pokemon's stats and sprite.
    """
    ctx = dict(data)
    if source == "official":
        ctx["official_tournaments"] = ctx.pop("tournaments")
        # Cheap: disk-cached formats + tournament list, {} on failure
        ctx["limitless_formats"] = [
            [code, disp]
            for code, disp in limitless_stats.get_available_formats().items()
        ]
    else:
        ctx["limitless_formats"] = ctx.pop("formats")
        ctx["official_tournaments"] = load_tournament_list()
    og = {"og_description": _hub_og_description(source, ctx, og_pokemon)}
    if og_pokemon and ctx.get("selected_pokemon"):
        mon = ctx["selected_pokemon"]
        if source == "official":
            card_url = url_for(
                "og_card_tournament",
                tournament_id=ctx["selected_tournament"]["id"],
                day_filter=ctx.get("day_filter", "all"),
                pokemon_name=mon, v=OG_CARD_REV, _external=True,
            )
        elif source == "limitless_event":
            card_url = url_for(
                "og_card_limitless_event",
                event_id=ctx["selected_event"]["id"], pokemon_name=mon,
                cut=ctx.get("cut") if ctx.get("cut") not in (None, "all") else None,
                v=OG_CARD_REV, _external=True,
            )
        else:
            card_url = url_for(
                "og_card_limitless",
                format_id=ctx["selected_format_id"], segment=ctx.get("segment", ""),
                pokemon_name=mon,
                cut=ctx.get("cut") if ctx.get("cut") not in (None, "all") else None,
                v=OG_CARD_REV, _external=True,
            )
        og["og_image"] = card_url
        og["og_card"] = "summary_large_image"
    return render_template(
        "tournaments.html",
        source=source,
        # No Pokemon in the URL: the right panel opens on the
        # tournament-level view (overview/events) instead of the
        # defaulted top-usage Pokemon.
        pokemon_requested=bool(og_pokemon),
        limitless_attribution=limitless_stats.ATTRIBUTION_TEXT,
        limitless_attribution_url=limitless_stats.ATTRIBUTION_URL,
        selected_format=[DEFAULT_META, formatDisplayNames.get(DEFAULT_META, DEFAULT_META)],
        selected_rating="0",
        **og,
        **ctx,
    )


def _render_tournament_hub_empty():
    return render_template(
        "tournaments.html",
        no_data=True,
        source="official",
        selected_pokemon="",
        selected_format=[DEFAULT_META, formatDisplayNames.get(DEFAULT_META, DEFAULT_META)],
        selected_rating="0",
    )


@app.route("/tournaments/")
@app.route("/tournaments/<tournament_id>/")
@app.route("/tournaments/<tournament_id>/<day_filter>/")
@app.route("/tournaments/<tournament_id>/<day_filter>/<pokemon_name>")
def tournaments_page(tournament_id="", day_filter="all", pokemon_name=""):
    # ?pokemon= is the Pokemon that was open on the usage page when Tournaments
    # was pressed there. It fills the card, but was not picked for this event,
    # so the page still opens on the event's overview.
    data = compile_tournament_page_data(
        tournament_id, day_filter, pokemon_name or request.args.get("pokemon", "")
    )
    if data is not None:
        return _render_tournament_hub("official", data, og_pokemon=pokemon_name)
    # No official data scraped: fall back to the online (Limitless) source
    ldata = compile_limitless_page_data()
    if ldata is not None:
        return _render_tournament_hub("limitless", ldata)
    return _render_tournament_hub_empty()


def _hub_json(data):
    """Convert a hub page-data dict's sprite tuples for JSON serialization."""
    result = dict(data)
    result["current_pokemon"] = list(result["current_pokemon"])
    result["current_pokemon"][3] = list(result["current_pokemon"][3])
    result["pokemon_names"] = [
        [p[0], p[1], list(p[2])] for p in result["pokemon_names"]
    ]
    result["teammates_list"] = [
        [t[0], t[1], list(t[2])] for t in result["teammates_list"]
    ]
    result["items_list"] = [
        [i[0], i[1], i[2], list(i[3])] if len(i) > 3 else i
        for i in result["items_list"]
    ]
    return result


@app.route("/tournaments/api/<tournament_id>/<day_filter>/")
@app.route("/tournaments/api/<tournament_id>/<day_filter>/<pokemon_name>")
def api_tournament_data(tournament_id, day_filter="all", pokemon_name=""):
    data = compile_tournament_page_data(tournament_id, day_filter, pokemon_name)
    if data is None:
        return jsonify({"error": "No data found"}), 404
    return jsonify(_hub_json(data))


@app.route("/tournaments/api/<tournament_id>/teams/<pokemon_name>")
def api_tournament_teams(tournament_id, pokemon_name):
    """Return teams that used a given Pokemon, sorted by placement."""
    players = load_tournament_players(tournament_id)
    day_filter = request.args.get("day", "all")

    matching_teams = []
    for player in players:
        if not player.get("team"):
            continue
        if not player_passes_day_filter(player, day_filter):
            continue
        day = player.get("day_reached", "day1")

        team_names = [slot["pokemon"] for slot in player["team"]]
        matched = pokemon_name.lower() in [n.lower() for n in team_names]
        if matched:
            matching_teams.append({
                "player": player["name"],
                "placement": player["placement"],
                "record": player.get("record", {}),
                "day_reached": day,
                "team": [
                    {
                        "pokemon": s["pokemon"],
                        "sprite": list(get_pokemon_sprite(s["pokemon"])),
                        "item": s.get("item", ""),
                        "item_sprite": _item_icon_sprite(s.get("item", "")),
                        "ability": s.get("ability", ""),
                        "tera_type": s.get("tera_type", ""),
                        "nature": s.get("nature", ""),
                        "moves": s.get("moves", []),
                    }
                    for s in player["team"]
                ],
            })

    matching_teams.sort(key=lambda t: t["placement"])
    return jsonify(matching_teams[:50])


@app.route("/tournaments/api/<tournament_id>/standings")
def api_tournament_standings(tournament_id):
    """Return player standings for a tournament, filtered by day."""
    players = load_tournament_players(tournament_id)
    day_filter = request.args.get("day", "all")

    standings = []
    for player in players:
        if not player.get("team"):
            continue
        if not player_passes_day_filter(player, day_filter):
            continue
        day = player.get("day_reached", "day1")

        team_sprites = []
        for slot in player["team"]:
            sp = get_pokemon_sprite(slot["pokemon"])
            team_sprites.append({
                "pokemon": slot["pokemon"],
                "sprite": list(sp),
                "item": slot.get("item", ""),
                "ability": slot.get("ability", ""),
                "tera_type": slot.get("tera_type", ""),
                "nature": slot.get("nature", ""),
                "moves": slot.get("moves", []),
            })

        standings.append({
            "placement": player["placement"],
            "name": player["name"],
            "record": player.get("record", {}),
            "day_reached": day,
            "team": team_sprites,
        })

    standings.sort(key=lambda s: s["placement"])
    return jsonify(standings)


@app.route("/tournaments/api/<tournament_id>/results/")
def api_tournament_results(tournament_id):
    """Return an official event's team archetypes, filtered by day.

    Players are reshaped into Limitless-style entries (placing/tera
    slot keys, empty tournament meta) so the shared grouping and
    serialization helpers apply. `q` uses the teams-page comma-group
    search syntax.
    """
    players = load_tournament_players(tournament_id)
    day_filter = request.args.get("day", "all")

    teams = []
    for player in players:
        if not player.get("team"):
            continue
        if not player_passes_day_filter(player, day_filter):
            continue
        teams.append({
            "player": player["name"],
            "placing": player["placement"],
            "record": player.get("record", {}) or {},
            "tournament": {},
            "team": [
                {
                    "pokemon": s["pokemon"],
                    "item": s.get("item", ""),
                    "ability": s.get("ability", ""),
                    "tera": s.get("tera_type", ""),
                    "nature": s.get("nature", ""),
                    "moves": s.get("moves", []),
                }
                for s in player["team"]
            ],
        })

    query = request.args.get("q", "").strip().lower()
    return jsonify(_archetype_results_json(teams, query))


# ─── Limitless Online Tournament Usage Stats ─────────────────────────────
# Aggregated usage from Limitless online VGC tournaments (attribution in
# the template). Data is fetched lazily and cached by limitless_stats.

# Placement cuts offered on the Limitless sources. Online events carry no
# day-2 information, so top-placement cuts stand in for the official
# events' day filters.
LIMITLESS_CUTS = ("32", "16", "8")


def _parse_limitless_cut(value):
    """Normalize a ?cut= value to (cut, max_placing); invalid -> ("all", None)."""
    if value in LIMITLESS_CUTS:
        return value, int(value)
    return "all", None


def _compile_limitless_pokemon_context(pokemon_index, total_teams, pokemon_name):
    """Pokemon selection + display lists shared by format and event pages.

    Mirrors the selection logic of compile_tournament_page_data, but the
    win rate comes precomputed from the Limitless aggregate.
    """
    if not pokemon_index:
        return None

    sorted_pokemon = sorted(
        pokemon_index.keys(),
        key=lambda n: pokemon_index[n].get("usage_pct", 0),
        reverse=True,
    )

    selected_pokemon = sorted_pokemon[0]
    if pokemon_name:
        matched = fuzzy_match(pokemon_name, list(pokemon_index.keys()))
        if matched:
            selected_pokemon = matched

    poke_data = pokemon_index[selected_pokemon]
    usage_pct = poke_data.get("usage_pct", 0)
    usage_count = poke_data.get("usage_count", 0)
    rank = sorted_pokemon.index(selected_pokemon) + 1
    win_rate = poke_data.get("win_rate")

    return {
        "pokemon_names": [
            [
                name,
                "{:.1f}".format(pokemon_index[name].get("usage_pct", 0)),
                get_pokemon_sprite(name),
            ]
            for name in sorted_pokemon
        ],
        "selected_pokemon": selected_pokemon,
        "current_pokemon": [selected_pokemon, usage_pct, rank, get_pokemon_sprite(selected_pokemon)],
        "win_rate": "{:.1f}".format(win_rate) if win_rate is not None else "-",
        "base_stats": compile_top_data({"_": 1}, selected_pokemon, "Stats") if pokedexEntries else [],
        "pokemon_types": compile_top_data({"_": 1}, selected_pokemon, "Types") if pokedexEntries else [],
        "moves_list": compile_tournament_category(poke_data, "moves", usage_count, selected_pokemon),
        "items_list": compile_tournament_category(poke_data, "items", usage_count),
        "abilities_list": compile_tournament_category(poke_data, "abilities", usage_count, selected_pokemon),
        "tera_types_list": compile_tournament_category(poke_data, "tera_types", usage_count),
        "natures_list": compile_tournament_category(poke_data, "natures", usage_count),
        "teammates_list": compile_tournament_teammates(poke_data, usage_count),
        "total_teams": total_teams,
    }


def compile_limitless_page_data(format_id="", segment="", pokemon_name="", cut="all"):
    """Compile all data needed for the Limitless usage stats page."""
    # Offer only formats that currently have eligible tournaments; dead
    # regulations (or deep links to them) fall back to the newest one.
    formats = limitless_stats.get_available_formats()
    if not formats:
        return None
    if format_id not in formats:
        format_id = next(iter(formats))

    bundle = limitless_stats.build_limitless_aggregate(format_id, pokedexEntries)
    if not bundle:
        return None

    # Segments are tournament-size tiers ("25", "50", ...); default to
    # the smallest, which always exists when the bundle does.
    segments = bundle.get("segments", {})
    segment_options = sorted(segments, key=int)
    if not segment_options:
        return None
    if segment not in segments:
        segment = segment_options[0]
    filter_data = segments.get(segment, {})

    # A placement cut narrows the aggregate to each tournament's top
    # finishers; an empty cut falls back to the full field.
    cut, max_placing = _parse_limitless_cut(cut)
    if max_placing is not None:
        cut_data = limitless_stats.build_limitless_cut_aggregate(
            format_id, pokedexEntries, int(segment), max_placing
        )
        if cut_data and cut_data.get("pokemon"):
            filter_data = cut_data
        else:
            cut = "all"

    ctx = _compile_limitless_pokemon_context(
        filter_data.get("pokemon", {}),
        filter_data.get("total_teams", 1),
        pokemon_name,
    )
    if ctx is None:
        return None

    ctx.update({
        "formats": [[code, disp] for code, disp in formats.items()],
        "selected_format_id": format_id,
        "selected_format_name": formats.get(format_id, format_id),
        "segment": segment,
        "segment_options": segment_options,
        "cut": cut,
        "tournament_count": len([
            t for t in bundle.get("tournaments", [])
            if (t.get("players") or 0) >= int(segment)
        ]),
        "included_tournaments": bundle.get("tournaments", []),
        "window_days": limitless_stats.WINDOW_DAYS,
        "min_players": int(segment),
        "attribution": limitless_stats.ATTRIBUTION_TEXT,
        "attribution_url": limitless_stats.ATTRIBUTION_URL,
    })
    return ctx


def compile_limitless_event_page_data(tournament_id, pokemon_name="", cut="all"):
    """Compile page data for a single Limitless online tournament."""
    bundle = limitless_stats.get_event_bundle(tournament_id, pokedexEntries)
    if not bundle:
        return None

    agg = bundle["aggregate"]
    cut, max_placing = _parse_limitless_cut(cut)
    if max_placing is not None:
        cut_agg = limitless_stats.get_event_cut_aggregate(
            tournament_id, pokedexEntries, max_placing
        )
        if cut_agg and cut_agg.get("pokemon"):
            agg = cut_agg
        else:
            cut = "all"

    ctx = _compile_limitless_pokemon_context(
        agg.get("pokemon", {}),
        agg.get("total_teams", 1),
        pokemon_name,
    )
    if ctx is None:
        return None

    # Parent format drives the sidebar highlight and the "All Events"
    # back-navigation; fall back to the newest format when the event's
    # regulation is unknown or has no browsable data.
    formats = limitless_stats.get_available_formats()
    parent_format = bundle["format_id"]
    if parent_format not in formats:
        parent_format = next(iter(formats)) if formats else ""

    # Per-cut usage overview — the online counterpart of the official
    # Day 1/Day 2/Top Cut stages (events carry no day-2 information).
    # Cut aggregates are memoized on the event's LRU bundle.
    stage_list = [("All Teams", bundle["aggregate"])]
    for placing, label in ((16, "Top 16"), (8, "Top 8")):
        stage_list.append((label, limitless_stats.get_event_cut_aggregate(
            tournament_id, pokedexEntries, placing
        )))
    overview = _overview_with_sprites(insights.stage_usage_report(stage_list))

    ctx.update({
        "formats": [[code, disp] for code, disp in formats.items()],
        "selected_format_id": parent_format,
        "selected_format_name": formats.get(parent_format, parent_format),
        "selected_event": bundle["meta"],
        "overview": overview,
        "cut": cut,
        "attribution": limitless_stats.ATTRIBUTION_TEXT,
        "attribution_url": limitless_stats.ATTRIBUTION_URL,
    })
    return ctx


@app.route("/limitless/")
@app.route("/limitless/<format_id>/")
@app.route("/limitless/<format_id>/<segment>/")
@app.route("/limitless/<format_id>/<segment>/<pokemon_name>")
def limitless_page(format_id="", segment="", pokemon_name=""):
    """Deep links to Limitless stats open the merged tournaments page."""
    data = compile_limitless_page_data(
        format_id, segment, pokemon_name, request.args.get("cut", "all")
    )
    if data is not None:
        return _render_tournament_hub("limitless", data, og_pokemon=pokemon_name)
    # Limitless data unavailable: fall back to the official source
    odata = compile_tournament_page_data()
    if odata is not None:
        return _render_tournament_hub("official", odata)
    return _render_tournament_hub_empty()


@app.route("/limitless/api/<format_id>/<segment>/")
@app.route("/limitless/api/<format_id>/<segment>/<pokemon_name>")
def api_limitless_data(format_id, segment="", pokemon_name=""):
    data = compile_limitless_page_data(
        format_id, segment, pokemon_name, request.args.get("cut", "all")
    )
    if data is None:
        return jsonify({"error": "No data found"}), 404
    return jsonify(_hub_json(data))


@app.route("/limitless/event/<tournament_id>/")
@app.route("/limitless/event/<tournament_id>/<pokemon_name>")
def limitless_event_page(tournament_id, pokemon_name=""):
    """Deep links to a single online tournament's stats."""
    data = compile_limitless_event_page_data(
        tournament_id, pokemon_name, request.args.get("cut", "all")
    )
    if data is not None:
        return _render_tournament_hub("limitless_event", data, og_pokemon=pokemon_name)
    # Unknown/uncached event: fall back to the regular source chain
    return limitless_page()


@app.route("/limitless/api/event/<tournament_id>/")
@app.route("/limitless/api/event/<tournament_id>/<pokemon_name>")
def api_limitless_event_data(tournament_id, pokemon_name=""):
    data = compile_limitless_event_page_data(
        tournament_id, pokemon_name, request.args.get("cut", "all")
    )
    if data is None:
        return jsonify({"error": "No data found"}), 404
    return jsonify(_hub_json(data))


@app.route("/limitless/api/event/<tournament_id>/teams/<pokemon_name>")
def api_limitless_event_teams(tournament_id, pokemon_name):
    """Return one event's teams using a Pokemon, sorted by placing.

    `cut` restricts to top placements (8/16/32).
    """
    bundle = limitless_stats.get_event_bundle(tournament_id, pokedexEntries)
    if not bundle:
        return jsonify([])
    _, max_placing = _parse_limitless_cut(request.args.get("cut"))
    target = pokemon_name.lower()
    matching = [
        e for e in bundle["teams"]
        if (max_placing is None or (e["placing"] or 9999) <= max_placing)
        and target in (s["pokemon"].lower() for s in e["team"])
    ]
    return jsonify([_limitless_team_entry(e) for e in matching[:50]])


@app.route("/limitless/api/event/<tournament_id>/standings")
def api_limitless_event_standings(tournament_id):
    """Return one event's standings (players with public decklists).

    `cut` restricts to top placements (8/16/32).
    """
    bundle = limitless_stats.get_event_bundle(tournament_id, pokedexEntries)
    if not bundle:
        return jsonify([])
    _, max_placing = _parse_limitless_cut(request.args.get("cut"))
    teams = bundle["teams"]
    if max_placing is not None:
        teams = [e for e in teams if (e["placing"] or 9999) <= max_placing]
    return jsonify([_limitless_team_entry(e) for e in teams])


@app.route("/limitless/api/event/<tournament_id>/results/")
def api_limitless_event_results(tournament_id):
    """Return one event's team archetypes (identical 6 grouped).

    `cut` restricts to top placements (8/16/32); `q` uses the
    teams-page comma-group search syntax.
    """
    bundle = limitless_stats.get_event_bundle(tournament_id, pokedexEntries)
    if not bundle:
        return jsonify([])
    _, max_placing = _parse_limitless_cut(request.args.get("cut"))
    teams = bundle["teams"]
    if max_placing is not None:
        teams = [e for e in teams if (e["placing"] or 9999) <= max_placing]
    query = request.args.get("q", "").strip().lower()
    return jsonify(_archetype_results_json(teams, query))


def _limitless_team_entry(entry):
    """Serialize one Limitless team entry for the JSON endpoints."""
    return {
        "player": entry["player"],
        "placing": entry["placing"],
        "record": entry["record"],
        "tournament": entry["tournament"],
        "team": [
            {
                "pokemon": s["pokemon"],
                "sprite": list(get_pokemon_sprite(s["pokemon"])),
                "item": s["item"],
                "item_sprite": _item_icon_sprite(s["item"]),
                "ability": s["ability"],
                "tera_type": s["tera"],
                "nature": s["nature"],
                "moves": s["moves"],
            }
            for s in entry["team"]
        ],
    }


@app.route("/limitless/api/<format_id>/teams/<pokemon_name>")
def api_limitless_teams(format_id, pokemon_name):
    """Return the best-performing teams using a Pokemon across all events.

    `min` filters by tournament size (player count) and `cut` by
    placement (top 8/16/32); teams are ranked by Swiss points (an 11-3
    run outranks a 4-1) rather than placing.
    """
    if format_id not in limitless_stats.get_available_formats():
        return jsonify([])
    min_players = request.args.get("min", type=int) or 0
    _, max_placing = _parse_limitless_cut(request.args.get("cut"))
    teams = limitless_stats.get_all_teams(format_id, pokedexEntries)
    target = pokemon_name.lower()
    matching = [
        e for e in teams
        if (e["tournament"].get("players") or 0) >= min_players
        and (max_placing is None or (e["placing"] or 9999) <= max_placing)
        and target in (s["pokemon"].lower() for s in e["team"])
    ]
    matching.sort(key=lambda e: (
        -limitless_stats.record_points(e["record"]),
        e["placing"] or 9999,
        -(e["tournament"].get("players") or 0),
    ))
    return jsonify([_limitless_team_entry(e) for e in matching[:50]])


def _limitless_group_matches(entry, terms):
    """True if all terms of one comma-group match the same team slot
    (Pokemon + item + ability + tera + nature + moves), or all match
    the player/tournament metadata.

    Same slot-scoping as vgcpastes._group_matches: "kingambit focus
    sash" means a Kingambit *holding* a Focus Sash, not any Focus Sash
    on the team.
    """
    for slot in entry["search_slots"]:
        if all(vgcpastes.has_term(slot, term) for term in terms):
            return True
    return all(vgcpastes.has_term(entry["search_meta"], term) for term in terms)


def _ensure_team_search_index(entry):
    """Backfill search_slots/search_meta on entries that lack them.

    Format-level Limitless teams precompute these; single-event bundles
    and reshaped RK9 players are small enough to index per request.
    """
    if "search_slots" not in entry:
        entry["search_slots"] = [
            " ".join(filter(None, [
                s["pokemon"], s.get("item"), s.get("ability"),
                s.get("tera"), s.get("nature"), *(s.get("moves") or []),
            ])).lower()
            for s in entry["team"]
        ]
        entry["search_meta"] = " ".join(filter(None, [
            entry.get("player"), (entry.get("tournament") or {}).get("name"),
        ])).lower()
    return entry


def _archetype_results_json(teams, query):
    """Filter, group and serialize team entries for a Top Teams view.

    Teams are Limitless-shaped entries (placing/record/tournament/team).
    The query uses the teams-page comma-group syntax; it filters the
    underlying teams before grouping, so counts reflect matching teams.
    """
    if query:
        groups = [g.split() for g in query.split(",")]
        groups = [g for g in groups if g]
        if groups:
            teams = [
                e for e in teams
                if all(
                    _limitless_group_matches(_ensure_team_search_index(e), g)
                    for g in groups
                )
            ]
    archetypes = limitless_stats.group_team_archetypes(teams)

    result = []
    for group in archetypes[:50]:
        points = group["points"]
        result.append({
            "pokemon": [
                {"name": name, "sprite": list(get_pokemon_sprite(name))}
                for name in group["pokemon"]
            ],
            "count": group["count"],
            "points": int(points) if points == int(points) else points,
            "win_rate": group["win_rate"],
            "best_placing": group["best_placing"],
            "total_players": len(group["players"]),
            "players": [_limitless_team_entry(e) for e in group["players"][:30]],
        })
    return result


@app.route("/limitless/api/<format_id>/results/")
def api_limitless_results(format_id):
    """Return team archetypes (identical 6 Pokemon grouped), most-used first.

    The optional search uses the teams-page comma-group syntax: groups
    split on commas, every term in a group must match the same team
    slot (or the player/tournament metadata), and teams must satisfy
    all groups. It filters the underlying teams before grouping, so
    counts reflect matching teams. `min` filters by tournament size
    (player count) and `cut` by placement (top 8/16/32).
    """
    if format_id not in limitless_stats.get_available_formats():
        return jsonify([])
    min_players = request.args.get("min", type=int) or 0
    _, max_placing = _parse_limitless_cut(request.args.get("cut"))
    teams = limitless_stats.get_all_teams(format_id, pokedexEntries)
    if min_players:
        teams = [e for e in teams if (e["tournament"].get("players") or 0) >= min_players]
    if max_placing is not None:
        teams = [e for e in teams if (e["placing"] or 9999) <= max_placing]
    query = request.args.get("q", "").strip().lower()
    return jsonify(_archetype_results_json(teams, query))


# ─── Meta Insights ────────────────────────────────────────────────────────
# Cross-source analysis reports (tournament win rate vs usage, ladder vs
# tournament usage gaps, month-over-month trend movers) built by insights.py
# from data the other pages already load — no extra fetching or caching.


def _ladder_format_for_limitless(format_id):
    """Map a Limitless format id to its Showdown ladder format code, or None.

    Inverse of limitless_format_for over the current month's formats.
    Prefers the plain (non-BO3) ladder: it has by far the larger sample
    and its trend history reaches further back.
    """
    candidates = [
        code for code, _ in availableFormats
        if limitless_format_for(code) == format_id
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda c: (c.endswith("bo3"), c))
    return candidates[0]


def _og_sprite_url(name):
    """Showdown gen5 sprite URL for a Pokemon, for link-preview thumbnails.

    PS sprite filenames are toID(baseSpecies)-toID(forme) for formes and
    toID(name) otherwise ("Urshifu-Rapid-Strike" -> urshifu-rapidstrike,
    "Chien-Pao" -> chienpao). Unknown names return None: the preview
    then simply has no thumbnail.
    """
    entry = pokedexEntries.get(re.sub(r"[^a-z0-9]+", "", name.lower()))
    if not entry:
        return None

    def to_id(s):
        return re.sub(r"[^a-z0-9]+", "", s.lower())

    if entry.get("forme") and entry.get("baseSpecies"):
        sprite_id = f"{to_id(entry['baseSpecies'])}-{to_id(entry['forme'])}"
    else:
        sprite_id = to_id(entry.get("name", name))
    return f"https://play.pokemonshowdown.com/sprites/gen5/{sprite_id}.png"


# OG stat cards: generated on demand, small LRUs keep the dyno RAM-safe
# (~150KB per card PNG, ~10KB per cached sprite).
# OG_CARD_REV is appended to og:image URLs (?v=): Discord caches embed
# images per URL, so bump it whenever card rendering changes materially.
OG_CARD_REV = 3
_og_card_mem = OrderedDict()
OG_CARD_MEM_MAX = 24
_og_sprite_png_mem = OrderedDict()
OG_SPRITE_PNG_MEM_MAX = 64


def _fetch_sprite_png(name):
    """Raw PNG bytes of a Pokemon's card art: Showdown gen5 sprite, falling
    back to the local pokemonicons sheet for mons the gen5 set lacks
    (Champions-only Megas etc.). Failures are cached as b"" so a dead CDN
    can't stall every card render."""
    cached = _og_sprite_png_mem.get(name)
    if cached is not None:
        _og_sprite_png_mem.move_to_end(name)
        return cached or None
    data = b""
    url = _og_sprite_url(name)
    if url:
        try:
            resp = requests.get(
                url, timeout=4,
                headers={"User-Agent": "MunchStats link-preview card generator"},
            )
            if resp.ok and resp.headers.get("Content-Type", "").startswith("image"):
                data = resp.content
        except requests.RequestException:
            pass
    if not data:
        row, col = get_pokemon_sprite(name)
        if (row, col) != (0, 0):
            data = og_card.icon_from_sheet(
                os.path.join("static", "pokemonicons-sheet.png"), row, col
            ) or b""
    _og_sprite_png_mem[name] = data
    while len(_og_sprite_png_mem) > OG_SPRITE_PNG_MEM_MAX:
        _og_sprite_png_mem.popitem(last=False)
    return data or None


def _og_card_facts(format_code, rating_threshold, pokemon_name, month):
    """Light-weight stats lookup for an OG card. Strict (no format/rating
    fallbacks): card URLs are built from already-resolved page params."""
    if rating_threshold in prepared_ratings(format_code, month):
        page = compile_page_data(format_code, rating_threshold, pokemon_name, month)
        facts = _ctx_card_facts(page, formatDisplayNames.get(format_code, format_code))
        return facts and {**facts, "month": month}
    index_data = fetch_index_data(format_code, rating_threshold, month)
    if not index_data or not index_data.get("pokemon"):
        return none_unless_late(month)
    pokemon_index = index_data["pokemon"]
    matched = fuzzy_match(pokemon_name, pokemon_index.keys())
    if not matched:
        return None
    poke_data = fetch_pokemon_data(format_code, rating_threshold, matched, month)
    if not poke_data:
        return None
    sorted_pokemon = sorted(
        pokemon_index.keys(), key=lambda n: pokemon_index[n]["usage"], reverse=True
    )
    moves = [
        (m[0], m[1])
        for m in compile_top_data(poke_data, matched, "Moves", format_code)[:4]
    ]
    items = compile_top_data(poke_data, matched, "Items")
    abilities = compile_top_data(poke_data, matched, "Abilities", format_code)
    return {
        "name": matched,
        "format_name": formatDisplayNames.get(format_code, format_code),
        "month": month,
        "usage_percent": round(pokemon_index[matched].get("usage", 0) * 100, 2),
        "rank": sorted_pokemon.index(matched) + 1,
        "total": len(sorted_pokemon),
        "types": compile_top_data(poke_data, matched, "Types", format_code),
        "moves": moves,
        "item": (items[0][0], items[0][1]) if items and items[0][0] != "Nothing" else None,
        "ability": (abilities[0][0], abilities[0][1]) if abilities else None,
        "sprite_png": _fetch_sprite_png(matched),
    }


def _serve_og_card(key, facts_fn):
    """LRU-cached PNG response for a card; 404 when facts are unavailable."""
    png = _og_card_mem.get(key)
    if png is None:
        facts = facts_fn()
        if facts is None:
            return "Not found", 404
        png = og_card.render_card(facts)
        _og_card_mem[key] = png
        while len(_og_card_mem) > OG_CARD_MEM_MAX:
            _og_card_mem.popitem(last=False)
    else:
        _og_card_mem.move_to_end(key)
    return Response(
        png, mimetype="image/png",
        headers={"Cache-Control": "public, max-age=21600"},
    )


def _ctx_card_facts(ctx, format_name):
    """Map a compiled page-data dict (tournament hub / champions page --
    they share key names) onto og_card facts."""
    if not ctx or not ctx.get("current_pokemon"):
        return None
    mon = ctx["current_pokemon"]
    name = ctx.get("selected_pokemon") or mon[0]

    def top_pair(lst):
        if lst and lst[0] and lst[0][0] and lst[0][0] != "Nothing":
            return (lst[0][0], lst[0][1])
        return None

    win_rate = ctx.get("win_rate")
    return {
        "name": name,
        "format_name": format_name,
        # The in-game pages have "" for the usage, which the game does not
        # show, and their rank as text.
        "usage_percent": None if mon[1] == "" else mon[1],
        "rank": whole_number(str(mon[2])),
        "total": len(ctx.get("pokemon_names") or []) or None,
        "win_rate": win_rate if win_rate not in (None, "", "-") else None,
        "types": ctx.get("pokemon_types") or [],
        "moves": [(m[0], m[1]) for m in (ctx.get("moves_list") or [])[:4]],
        "item": top_pair(ctx.get("items_list")),
        "ability": top_pair(ctx.get("abilities_list")),
        "sprite_png": _fetch_sprite_png(name),
    }


@app.route("/og-card/<format_code>/<rating_threshold>/<pokemon_name>.png")
def og_card_png(format_code, rating_threshold, pokemon_name):
    """Link-preview stat card, referenced by og:image on Pokemon deep links."""
    month = request.args.get("month") or get_latest_month()
    key = (format_code, rating_threshold, pokemon_name, month)
    return _serve_og_card(
        key, lambda: _og_card_facts(format_code, rating_threshold, pokemon_name, month)
    )


@app.route("/og-card/tournaments/<tournament_id>/<day_filter>/<pokemon_name>.png")
def og_card_tournament(tournament_id, day_filter, pokemon_name):
    def facts():
        ctx = compile_tournament_page_data(tournament_id, day_filter, pokemon_name)
        if not ctx:
            return None
        label = _DAY_FILTER_LABELS.get(ctx.get("day_filter", "all"))
        sub = ctx["selected_tournament"]["name"] + (f"  ·  {label}" if label else "")
        return _ctx_card_facts(ctx, sub)

    return _serve_og_card(("t", tournament_id, day_filter, pokemon_name), facts)


@app.route("/og-card/limitless/<format_id>/<segment>/<pokemon_name>.png")
def og_card_limitless(format_id, segment, pokemon_name):
    cut = request.args.get("cut", "all")

    def facts():
        ctx = compile_limitless_page_data(format_id, segment, pokemon_name, cut)
        if not ctx:
            return None
        sub = ctx["selected_format_name"] + " (Online)"
        if ctx.get("cut") and ctx["cut"] != "all":
            sub += f"  ·  Top {ctx['cut']}"
        return _ctx_card_facts(ctx, sub)

    return _serve_og_card(("l", format_id, segment, pokemon_name, cut), facts)


@app.route("/og-card/limitless-event/<event_id>/<pokemon_name>.png")
def og_card_limitless_event(event_id, pokemon_name):
    cut = request.args.get("cut", "all")

    def facts():
        ctx = compile_limitless_event_page_data(event_id, pokemon_name, cut)
        if not ctx:
            return None
        sub = ctx["selected_event"]["name"]
        if ctx.get("cut") and ctx["cut"] != "all":
            sub += f"  ·  Top {ctx['cut']}"
        return _ctx_card_facts(ctx, sub)

    return _serve_og_card(("e", event_id, pokemon_name, cut), facts)


@app.route("/og-card/champions/<fmt>/<pokemon_name>.png")
def og_card_champions(fmt, pokemon_name):
    def facts():
        format_code = CHAMPIONS_SLUG_TO_FORMAT.get(fmt.lower())
        if not format_code:
            return None
        ctx = compile_champions_page_data(format_code, pokemon_name)
        if not ctx:
            return None
        return _ctx_card_facts(ctx, ctx["selected_format"][1])

    return _serve_og_card(("c", fmt.lower(), pokemon_name), facts)


def _dex_base_species(name):
    """A name's pokedex baseSpecies ("Floette-Eternal" -> "Floette").

    Falls back to the name itself for base species and unknown names.
    """
    entry = pokedexEntries.get(re.sub(r"[^a-z0-9]+", "", name.lower()))
    if not entry:
        return name
    return entry.get("baseSpecies") or entry.get("name") or name


def _core_search_query(*names):
    """Slot-scoped team-results query matching the given (form) names.

    Mega forms exist in decklists only as base name + stone, so
    "Charizard-Mega-Y" becomes the group "Charizard Charizardite Y" —
    the same semantics the Teams search uses for held items. The base
    term is the pokedex baseSpecies so it substring-matches every
    decklist spelling of the holder.
    """
    groups = []
    for name in names:
        stone = _mega_required_items.get(name.lower())
        groups.append(f"{_dex_base_species(name)} {stone}" if stone else name)
    return ", ".join(groups)


# Momentum/cores reports iterate every cached team (tens of thousands of
# pair accumulations), too much per request; memoized per format/segment
# on the identity of the teams list, which limitless_stats swaps out
# whenever the underlying tournament set changes.
_team_reports_mem = OrderedDict()
TEAM_REPORTS_MEM_MAX = 8


def _insights_team_reports(format_id, segment):
    """Return (momentum, core stats) for a format/segment, memoized.

    Core stats hold the qualified rows for every core size; per-request
    sorting stays cheap while the expensive combination expansion runs
    only when the underlying tournament set changes.
    """
    teams = limitless_stats.get_all_teams(format_id, pokedexEntries)
    if not teams:
        return None, None
    key = (format_id, segment)
    memo = _team_reports_mem.get(key)
    if memo and memo["teams"] is teams:
        _team_reports_mem.move_to_end(key)
        return memo["momentum"], memo["core_stats"]

    # Slot names arrive form-resolved from limitless_stats (Mega stones
    # make Charizard-Mega-Y its own name), so no slot_name override.
    min_players = int(segment)
    seg_teams = [
        e for e in teams
        if (e["tournament"].get("players") or 0) >= min_players
    ]
    momentum = insights.tournament_momentum_report(
        seg_teams, limitless_stats.WINDOW_DAYS
    )
    core_stats = insights.core_stats(seg_teams)
    _team_reports_mem[key] = {
        "teams": teams, "momentum": momentum, "core_stats": core_stats,
    }
    while len(_team_reports_mem) > TEAM_REPORTS_MEM_MAX:
        _team_reports_mem.popitem(last=False)
    return momentum, core_stats


def compile_insights_page_data(format_id="", segment="", rating="",
                               core_size="", core_sort="", cut=""):
    """Compile all data for the meta insights page, or None when no data."""
    formats = limitless_stats.get_available_formats()
    if not formats:
        return None
    if format_id not in formats:
        format_id = next(iter(formats))

    bundle = limitless_stats.build_limitless_aggregate(format_id, pokedexEntries)
    if not bundle:
        return None
    segments = bundle.get("segments", {})
    segment_options = sorted(segments, key=int)
    if not segment_options:
        return None
    if segment not in segments:
        segment = segment_options[0]
    seg_data = segments[segment]
    pokemon_stats = seg_data.get("pokemon", {})

    momentum, core_stats = _insights_team_reports(format_id, segment)

    # Prefer the teams pass's form-resolved per-Pokemon stats (Mega
    # stones make Charizard-Mega-Y its own row); fall back to the
    # base-name aggregate if the teams list is ever unavailable.
    form_stats = core_stats.get("solo_stats") if core_stats else None
    performance = insights.performance_report(form_stats or pokemon_stats)

    # Usage-share movers from all entrants to each event's top-X
    # finishers, mirroring the tournament overview's Biggest Movers.
    if cut not in LIMITLESS_CUTS:
        cut = "16"
    cut_movers = None
    cut_data = limitless_stats.build_limitless_cut_aggregate(
        format_id, pokedexEntries, int(segment), int(cut)
    )
    if cut_data and cut_data.get("pokemon"):
        cut_movers = insights.limitless_cut_movers(
            seg_data, cut_data, f"All teams → Top {cut}"
        )

    cores = None
    if core_stats:
        if core_size not in [str(s) for s in insights.CORE_SIZES]:
            core_size = str(insights.CORE_SIZES[0])
        if core_sort not in insights.CORE_SORTS:
            core_sort = insights.CORE_SORTS[0]
        cores = {
            "rows": insights.sort_cores(
                core_stats["sizes"].get(int(core_size), []), core_sort
            ),
            "size": core_size,
            "size_options": [str(s) for s in insights.CORE_SIZES],
            "sort": core_sort,
            "min_games": core_stats["min_games"],
            "min_teams": core_stats["min_teams"],
            "min_top_usage": core_stats["min_top_usage"],
        }

    # The ladder-side reports need the matching Showdown ladder format;
    # both use the same rating cutoff (defaulting to the highest, whose
    # players are closest in skill to tournament entrants).
    ladder_format = _ladder_format_for_limitless(format_id)
    divergence = None
    trend = None
    rating_options = []
    if ladder_format:
        rating_options = get_valid_rating_thresholds(ladder_format)
        if rating_options:
            if rating not in rating_options:
                rating = rating_options[-1]
            ladder_index = fetch_index_data(ladder_format, rating)
            ladder_pokemon = (ladder_index or {}).get("pokemon") or {}
            if ladder_pokemon:
                # Both sources list Mega formes separately (the ladder
                # natively, the tournament side resolved from held
                # stones), so they join per-form with no collapsing.
                divergence = insights.divergence_report(
                    ladder_pokemon, form_stats or pokemon_stats
                )
            trend = insights.trend_report(load_trend_data(ladder_format, rating))

    if not (performance or momentum or cores or divergence or trend):
        return None

    # Decorate every report row with its sprite-sheet coordinates.
    for report, keys in (
        (performance, ("over", "under")),
        (momentum, ("rising", "falling")),
        (divergence, ("tournament_favored", "ladder_favored")),
        (trend, ("rising", "falling")),
        (cut_movers, ("gains", "drops")),
    ):
        for key in keys if report else ():
            for row in report.get(key) or []:
                row["sprite"] = get_pokemon_sprite(row["name"])
    for row in cores["rows"] if cores else ():
        row["sprites"] = [get_pokemon_sprite(n) for n in row["names"]]
        row["label"] = " + ".join(row["names"])
        # Deep link into the Team Results search for this exact core.
        row["query"] = _core_search_query(*row["names"])

    ladder_display = formatDisplayNames.get(ladder_format, ladder_format) if ladder_format else ""
    tab_format = ladder_format or DEFAULT_META
    return {
        "formats": [[code, disp] for code, disp in formats.items()],
        "selected_format_id": format_id,
        "selected_format_name": formats.get(format_id, format_id),
        "segment": segment,
        "segment_options": segment_options,
        "rating": rating if rating_options else "",
        "rating_options": rating_options,
        "ladder_format": ladder_format or "",
        "ladder_format_name": ladder_display,
        "latest_month": get_latest_month(),
        "performance": performance,
        "momentum": momentum,
        "cores": cores,
        "divergence": divergence,
        "trend": trend,
        "cut_movers": cut_movers,
        "cut": cut,
        "cut_options": list(LIMITLESS_CUTS),
        "cut_min_usage": insights.MIN_MOVER_USAGE,
        "total_teams": seg_data.get("total_teams", 0),
        "tournament_count": len([
            t for t in bundle.get("tournaments", [])
            if (t.get("players") or 0) >= int(segment)
        ]),
        "window_days": limitless_stats.WINDOW_DAYS,
        "min_players": int(segment),
        "attribution": limitless_stats.ATTRIBUTION_TEXT,
        "attribution_url": limitless_stats.ATTRIBUTION_URL,
        # Tab-bar links shared with every page template.
        "selected_format": [tab_format, formatDisplayNames.get(tab_format, tab_format)],
        "selected_rating": rating or "0",
        "selected_pokemon": "",
    }


@app.route("/insights/")
@app.route("/insights/<format_id>/")
def insights_page(format_id=""):
    """Meta insight reports for a VGC regulation.

    Query params: ?min= tournament-size tier, ?rating= ladder cutoff,
    ?cores= core size (2-6), ?sort= core sort (wr/usage/lift),
    ?cut= top-cut size (8/16/32).
    """
    data = compile_insights_page_data(
        format_id,
        request.args.get("min", ""),
        request.args.get("rating", ""),
        request.args.get("cores", ""),
        request.args.get("sort", ""),
        request.args.get("cut", ""),
    )
    if data is None:
        return render_template(
            "insights.html",
            no_data=True,
            selected_format=[DEFAULT_META, formatDisplayNames.get(DEFAULT_META, DEFAULT_META)],
            selected_rating="0",
            selected_pokemon="",
        )
    return render_template("insights.html", **data)


# ─── Pokemon Detail Page: Tournament & Replay Integration ────────────────


def _top_teams_source_format(format_code):
    """Resolve the page format to the format used for Top Teams lookups.

    The Champions in-game Doubles ladder plays the current VGC regulation,
    so its page shows the current reg's tournament teams — CURRENT_VGC_FORMAT,
    not DEFAULT_META, which trails it while Smogon catches up. In-game Singles
    has no tournament scene.
    """
    if format_code in CHAMPIONS_GAME_FORMATS:
        return normalize_format(CURRENT_VGC_FORMAT) if format_code == "championsdoubles" else None
    return format_code


def _limitless_reg_token(format_id, display_name):
    """Regulation token ("ma", "i") identifying a Limitless format."""
    m = re.search(
        r"regulation\s+(?:set\s+)?([a-z\-]+)\s*$", (display_name or "").lower()
    )
    token = m.group(1) if m else format_id
    return re.sub(r"[^a-z0-9]", "", token.lower())


def limitless_format_for(format_code):
    """Map a usage-page VGC format code to its Limitless format id, or None.

    Matches the page's reg suffix (gen9championsvgc2026regmb -> "mb")
    against each Limitless format's regulation ("Regulation Set M-B").
    Non-VGC formats (BSS, Smogon tiers) have no Limitless counterpart.
    """
    code = normalize_format(format_code or "")
    if "vgc" not in code:
        return None
    m = re.search(r"reg([a-z0-9]+)$", code)
    if not m:
        return None
    token = m.group(1)
    for fid, disp in limitless_stats.get_vgc_formats().items():
        if _limitless_reg_token(fid, disp) == token:
            return fid
    return None


def has_top_teams_data(format_code):
    """True when the Top Teams section has RK9 or Limitless teams to show."""
    source = _top_teams_source_format(format_code)
    if not source:
        return False
    if normalize_format(source) in get_tournament_formats():
        return True
    return limitless_format_for(source) in limitless_stats.get_available_formats()


@app.route("/api/pokemon-teams/<format_code>/<pokemon_name>")
def api_pokemon_tournament_teams(format_code, pokemon_name):
    """Return top tournament teams that used a given Pokemon.

    Merges RK9 majors with Limitless online events, ranked by Swiss
    points, then tournament size, then placement — a deep run at a big
    event outranks a short one at a small event.
    """
    source_format = _top_teams_source_format(format_code)
    if not source_format:
        return jsonify([])

    base_key = base_species_key(pokemon_name)
    required_item = _mega_required_items.get(pokemon_name.lower(), "").lower()

    all_teams = []

    tournaments = load_tournament_list()
    matching = [
        t for t in tournaments
        if t.get("format") and tournament_format_matches(t["format"], source_format)
    ][:5]
    for tourney in matching:
        players = load_tournament_players(tourney["id"])
        for player in players:
            if not player.get("team"):
                continue
            # Slots carry form-resolved names (Charizard-Mega-Y), so match
            # on base species; the required-item check below then narrows
            # a Mega page to its own stone.
            matched_slot = None
            for slot in player["team"]:
                if base_species_key(slot["pokemon"]) == base_key:
                    matched_slot = slot
                    break
            if not matched_slot:
                continue
            # If viewing a Mega/Primal, verify the held item matches
            if required_item and matched_slot.get("item", "").lower() != required_item:
                continue
            record = player.get("record", {}) or {}
            all_teams.append({
                "player": player["name"],
                "placement": player["placement"],
                "record": record,
                "day_reached": player.get("day_reached", "day1"),
                "tournament_name": tourney["name"],
                "tournament_date": tourney.get("date", ""),
                "tournament_id": tourney["id"],
                "tournament_players": tourney.get("total_players", 0),
                "points": limitless_stats.record_points(record),
                "source": "rk9",
                "team": [
                    {
                        "pokemon": s["pokemon"],
                        "sprite": list(get_pokemon_sprite(s["pokemon"])),
                        "item": s.get("item", ""),
                        "item_sprite": _item_icon_sprite(s.get("item", "")),
                        "ability": s.get("ability", ""),
                        "tera_type": s.get("tera_type", ""),
                        "nature": s.get("nature", ""),
                        "moves": s.get("moves", []),
                    }
                    for s in player["team"]
                ],
            })

    lformat = limitless_format_for(source_format)
    if lformat and lformat in limitless_stats.get_available_formats():
        for e in limitless_stats.get_all_teams(lformat, pokedexEntries):
            # Limitless slots carry form-resolved names (Charizard-Mega-Y),
            # so match on base species; the required-item check then
            # narrows a Mega page to its own stone.
            matched_slot = None
            for slot in e["team"]:
                if base_species_key(slot["pokemon"]) == base_key:
                    matched_slot = slot
                    break
            if not matched_slot:
                continue
            if required_item and (matched_slot.get("item") or "").lower() != required_item:
                continue
            entry = _limitless_team_entry(e)
            record = e.get("record") or {}
            all_teams.append({
                "player": entry["player"],
                "placement": entry["placing"],
                "record": record,
                "day_reached": "day1",
                "tournament_name": e["tournament"].get("name", ""),
                "tournament_date": e["tournament"].get("date", ""),
                "tournament_id": e["tournament"].get("id", ""),
                "tournament_players": e["tournament"].get("players") or 0,
                "points": limitless_stats.record_points(record),
                "source": "limitless",
                "team": entry["team"],
            })

    all_teams.sort(key=lambda t: (
        -t["points"],
        -(t["tournament_players"] or 0),
        t["placement"] or 9999,
    ))
    return jsonify(all_teams[:12])


@app.route("/api/pokemon-replays/<format_code>/<pokemon_name>")
def api_pokemon_replays(format_code, pokemon_name):
    """Return recent high-level replays featuring a given Pokemon."""
    if format_code not in REPLAY_FORMATS:
        return jsonify([])
    replays = find_replays([team_list_name(pokemon_name)], format_code, replay_total=10)
    return jsonify(replays)


# ─── Contact Form ────────────────────────────────────────────────────────

TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "")
TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "")
# Gmail account used both as SMTP login and as the recipient. The visitor's
# optional address only ever goes in Reply-To, never From (DMARC).
CONTACT_EMAIL_ADDRESS = os.environ.get("CONTACT_EMAIL_ADDRESS", "")
CONTACT_EMAIL_APP_PASSWORD = os.environ.get("CONTACT_EMAIL_APP_PASSWORD", "")

CONTACT_CATEGORIES = ["bug", "app", "feature", "improvement", "translation", "other"]
CONTACT_MAX_MESSAGE_LEN = 5000
CONTACT_MIN_MESSAGE_LEN = 10

# Submission times per IP address, oldest last submission first. Size-bounded
# (single worker, no Redis), and an address is forgotten an hour after its last
# submission. The privacy page states both limits: keep it in step.
_contact_rate = OrderedDict()
_contact_rate_lock = threading.Lock()
_contact_rate_timer = None
_CONTACT_RATE_MAX_IPS = 1000
_CONTACT_RATE_LIMIT = 3        # submissions...
_CONTACT_RATE_WINDOW = 3600    # ...per hour per IP


def contact_form_enabled():
    return bool(
        TURNSTILE_SITE_KEY
        and TURNSTILE_SECRET_KEY
        and CONTACT_EMAIL_ADDRESS
        and CONTACT_EMAIL_APP_PASSWORD
    )


# Cloudflare's addresses, from https://www.cloudflare.com/ips/ (read 2026-12-31;
# they change every few years). If one is missing here, visitors who come through
# it share one limit, so the form turns some away rather than letting more in.
CLOUDFLARE_NETWORKS = [ipaddress.ip_network(n) for n in (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
    "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
    "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
    "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32",
    "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32",
)]


def _parse_ip(text):
    """The address in a header value, or None if it is not one."""
    try:
        ip = ipaddress.ip_address((text or "").strip())
    except ValueError:
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


def _contact_client_ip():
    """The address of whoever is sending the form, as far as it can be trusted.

    Cloudflare fronts munchstats.com and passes the visitor's address in
    CF-Connecting-IP. But the Heroku address of the app stays reachable beside
    it, and there anyone can send that header with any address in it, a new one
    for every message. So it only counts when the request came from Cloudflare.
    Who it came from is the last entry of X-Forwarded-For: Heroku's router adds
    that one itself. (Don't use that entry for a visitor who did come through
    Cloudflare: it is one of their servers, a different one each time.)"""
    forwarded = request.headers.get("X-Forwarded-For", "")
    sender = _parse_ip(forwarded.split(",")[-1]) or _parse_ip(request.remote_addr)
    if sender is None:
        return "unknown"
    if any(sender in network for network in CLOUDFLARE_NETWORKS):
        visitor = _parse_ip(request.headers.get("CF-Connecting-IP"))
        if visitor is not None:
            return str(visitor)
    return str(sender)


def _contact_rate_key(ip):
    """What the limit counts by. An IPv6 connection is given a whole block of
    addresses (a /64) and can send from any of them, so the block counts as one."""
    address = _parse_ip(ip)
    if address is not None and address.version == 6:
        return str(ipaddress.ip_network((address, 64), strict=False))
    return ip


def _contact_rate_expire_in(seconds):
    """Start the one timer that forgets addresses. Call with the lock held."""
    global _contact_rate_timer
    _contact_rate_timer = threading.Timer(seconds, _contact_rate_expire)
    _contact_rate_timer.daemon = True
    _contact_rate_timer.start()


def _contact_rate_expire():
    """Forget every address whose hour is up, and come back when the next one
    is due. This runs on a timer because nothing else would remove the last
    few addresses until someone wrote again or the server restarted."""
    global _contact_rate_timer
    with _contact_rate_lock:
        _contact_rate_timer = None
        now = time.time()
        while _contact_rate:
            last_submission = next(iter(_contact_rate.values()))[-1]
            if now - last_submission < _CONTACT_RATE_WINDOW:
                _contact_rate_expire_in(last_submission + _CONTACT_RATE_WINDOW - now)
                break
            _contact_rate.popitem(last=False)


def _contact_rate_limited(ip):
    with _contact_rate_lock:
        now = time.time()
        times = [t for t in _contact_rate.get(ip, []) if now - t < _CONTACT_RATE_WINDOW]
        if len(times) >= _CONTACT_RATE_LIMIT:
            _contact_rate[ip] = times
            return True
        times.append(now)
        _contact_rate[ip] = times
        _contact_rate.move_to_end(ip)
        while len(_contact_rate) > _CONTACT_RATE_MAX_IPS:
            _contact_rate.popitem(last=False)
        if _contact_rate_timer is None:
            _contact_rate_expire_in(_CONTACT_RATE_WINDOW)
        return False


def _verify_turnstile(token, ip):
    if not token:
        return False
    try:
        resp = requests.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={
                "secret": TURNSTILE_SECRET_KEY,
                "response": token,
                "remoteip": ip,
            },
            timeout=10,
        )
        return resp.status_code == 200 and resp.json().get("success", False)
    except Exception:
        return False


def _email_looks_valid(address):
    return len(address) <= 200 and re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", address) is not None


def _inbox_form_error():
    """Rate limit, then captcha -- the contact form's gate. Returns the
    error to show, or None when the submission may go out. Run it after a
    form's own checks, so a typo doesn't use up one of the hour's sends."""
    ip = _contact_client_ip()
    if _contact_rate_limited(_contact_rate_key(ip)):
        return gettext("Too many messages from this connection. Please try again later.")
    if not _verify_turnstile(request.form.get("cf-turnstile-response", ""), ip):
        return gettext("Captcha verification failed. Please try again.")
    return None


def _send_to_inbox(subject, body_lines, reply_email):
    msg = EmailMessage()
    msg["From"] = CONTACT_EMAIL_ADDRESS
    msg["To"] = CONTACT_EMAIL_ADDRESS
    msg["Subject"] = subject
    if reply_email:
        msg["Reply-To"] = reply_email
    msg.set_content("\n".join(body_lines))
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as smtp:
        smtp.starttls()
        smtp.login(CONTACT_EMAIL_ADDRESS, CONTACT_EMAIL_APP_PASSWORD)
        smtp.send_message(msg)


def _send_contact_email(category, message, reply_email, page, lang="en"):
    _send_to_inbox(
        f"[MunchStats] {category.capitalize()} report",
        [
            f"Category: {category}",
            f"Reply email: {reply_email or '(none)'}",
            f"Page: {page or '(not given)'}",
            f"Language: {lang}",
            "",
            message,
        ],
        reply_email,
    )


@app.route("/contact/", methods=["GET", "POST"])
def contact_page():
    ctx = {
        "enabled": contact_form_enabled(),
        "site_key": TURNSTILE_SITE_KEY,
        "categories": CONTACT_CATEGORIES,
        "sent": False,
        "error": None,
        "form": {"category": "bug", "message": "", "email": "", "page": ""},
    }
    if request.method == "GET":
        # A link can fill the form in: the app's "Report a bug" opens it on
        # "Mobile app" with its version and device, and a crash with the error.
        category = request.args.get("category", "")
        if category in CONTACT_CATEGORIES:
            ctx["form"]["category"] = category
        ctx["form"]["page"] = request.args.get("page", "")[:300]
        ctx["form"]["message"] = request.args.get("message", "")[:CONTACT_MAX_MESSAGE_LEN]
    if request.method == "GET" or not ctx["enabled"]:
        return render_template("contact.html", **ctx)

    form = {
        "category": request.form.get("category", "other"),
        "message": request.form.get("message", "").strip(),
        "email": request.form.get("email", "").strip(),
        "page": request.form.get("page", "").strip(),
    }
    if form["category"] not in CONTACT_CATEGORIES:
        form["category"] = "other"
    ctx["form"] = form

    # Honeypot: bots fill the hidden field; pretend it worked.
    if request.form.get("website", ""):
        ctx["sent"] = True
        return render_template("contact.html", **ctx)

    if len(form["message"]) < CONTACT_MIN_MESSAGE_LEN:
        ctx["error"] = gettext("Please write a few more details in the message.")
        return render_template("contact.html", **ctx)
    if form["email"] and not _email_looks_valid(form["email"]):
        ctx["error"] = gettext("That email address doesn't look valid.")
        return render_template("contact.html", **ctx)

    ctx["error"] = _inbox_form_error()
    if ctx["error"]:
        return render_template("contact.html", **ctx)

    try:
        _send_contact_email(
            form["category"],
            form["message"][:CONTACT_MAX_MESSAGE_LEN],
            form["email"],
            form["page"][:300],
            lang=str(get_locale()),
        )
    except Exception:
        ctx["error"] = gettext("Something went wrong sending your message. Please try again later.")
        return render_template("contact.html", **ctx)

    ctx["sent"] = True
    ctx["form"] = {"category": "bug", "message": "", "email": "", "page": ""}
    return render_template("contact.html", **ctx)


# ─── Android App ─────────────────────────────────────────────────────────
# The app's page: what it does, screenshots, and the Play Store link. The
# banner base.html shows Android visitors links to the same listing. (The
# tester application that used to be here ended when the app was released.)

PLAY_STORE_URL = "https://play.google.com/store/apps/details?id=com.munchstats.app"
app.jinja_env.globals["play_store_url"] = PLAY_STORE_URL


@app.route("/app/")
def app_page():
    return render_template("app.html")


# ─── Error Handlers & Index ──────────────────────────────────────────────


@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(413)
def request_too_large(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "That paste is too long to import."}), 413
    return e


@app.errorhandler(ReplayDataUnreachable)
def replay_data_unreachable(e):
    """Say so, instead of answering that no replays were found."""
    return jsonify({"error": "Replay data can't be reached right now."}), 503


@app.errorhandler(UsageStatsLate)
def usage_stats_late(e):
    """Stay at the address asked for and say so, instead of showing another
    format or answering that there are no stats."""
    format_code = (request.view_args or {}).get("format_code", "")
    month = request.args.get("month", "")
    if request.path.startswith("/api/"):
        body = jsonify({"error": "The stats did not arrive in time."})
    elif request.path.startswith("/og-card/"):
        body = "Not ready yet"
    else:
        body = render_template(
            "late.html",
            late_format=formatDisplayNames.get(format_code),
            late_month=month if mobile_api.is_month(month) else None,
            calc_only=request.path.startswith("/calc/"),
            # Where the tabs lead
            selected_format=[DEFAULT_META, ""], selected_rating="0", selected_pokemon="",
        )
    return body, 503, {"Retry-After": "60", "Cache-Control": "no-store"}


@app.errorhandler(500)
def internal_server_error(e):
    try:
        return render_template("500.html"), 500
    except Exception:
        # The translations may be what broke. In English it needs none, and
        # rendered like this it needs nothing else worked out for it either.
        return app.jinja_env.get_template("500.html").render(_=lambda text: text), 500


@app.route("/", methods=["GET"])
def index():
    if is_champions_game_format(LANDING_FORMAT):
        return champions_page(CHAMPIONS_GAME_FORMATS[LANDING_FORMAT].lower())
    return display_pokemon_page(LANDING_FORMAT)


def dev_server_options(env=None):
    """Host, port and debugger setting for `python app.py`.

    Binds every interface by default so a phone on the same Wi-Fi can reach the
    dev server: the mobile app points at this during development instead of
    munchstats.com, and "localhost" on a phone means the phone. HOST=127.0.0.1
    goes back to loopback-only.

    use_debugger is off whenever the port is reachable from the network.
    Werkzeug's debugger executes arbitrary Python from the browser -- fine on
    loopback, an open door on shared Wi-Fi. The reloader stays on either way.

    Split out from the __main__ block below so the rule is testable without
    starting a server.
    """
    env = os.environ if env is None else env
    host = env.get("HOST", "0.0.0.0")
    try:
        port = int(env.get("PORT", "5000"))
    except ValueError:
        port = 5000
    return {
        "host": host,
        "port": port,
        "use_debugger": host in ("127.0.0.1", "localhost", "::1"),
    }


if __name__ == "__main__":
    opts = dev_server_options()
    print(f" * Mobile app should reach this at http://<this machine's IP>:{opts['port']}")
    app.run(debug=True, threaded=True, **opts)
