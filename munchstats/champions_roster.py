"""Which Pokemon are in Pokemon Champions, their stats and the moves they learn.

It comes from Showdown's Champions learnsets. The monthly update bundles a copy
with the site (stats/champions_index_static.json). A new regulation teaches
Pokemon new moves and adds new Pokemon between two updates, and then a list a
few weeks old is wrong: the in-game pages took a Pokemon's most used move for a
misread one and hid it, and Draft Scout did not know Heatran. So app.py also
hands over the learnsets published every day, and add() puts in what is new.

Nothing here fetches.
"""

import json
import os
import threading

BUNDLED = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "stats", "champions_index_static.json")

# Champions battles Floette in its Eternal form; every other species maps to
# its own dex entry.
STAT_SOURCE_OVERRIDES = {"floette": "floetteeternal"}

# Forms Champions fields that Showdown's champions learnsets do not list
# separately, because they share their base species' movepool. Their base STATS
# still differ (the Gourgeist sizes are the whole point of telling them apart),
# so each takes its own dex entry and the base's moves. Listed explicitly rather
# than generated from every form in the dex, so this cannot invent a form the
# game does not have.
FORM_MOVE_SOURCE = {
    "floette": "floetteeternal",
    "gourgeistsmall": "gourgeist",
    "gourgeistlarge": "gourgeist",
    "gourgeistsuper": "gourgeist",
    "greninjabond": "greninja",
    "mausholdfour": "maushold",
    "squawkabillyyellow": "squawkabilly",
    "tatsugiridroopy": "tatsugiri",
    "tatsugiristretchy": "tatsugiri",
    "vivillonfancy": "vivillon",
}

HP_BONUS, OTHER_BONUS = 75, 20
STAT_KEYS = [("hp", "hp"), ("attack", "atk"), ("defense", "def"),
             ("sp_attack", "spa"), ("sp_defense", "spd"), ("speed", "spe")]

# Showdown's file had 263 lists in the first month and only grows. Fewer than
# this is a broken file, not a smaller game.
MIN_LEARNSETS = 200


class Roster:
    """{species id: entry}. Never changed: add() makes a new one, so whatever
    was worked out from a roster is out of date when current() is another."""
    __slots__ = ("pokemon",)

    def __init__(self, pokemon):
        self.pokemon = pokemon


_lock = threading.Lock()
_current = None


def current():
    """The newest roster we know."""
    global _current
    if _current is None:
        with _lock:
            if _current is None:
                _current = Roster(_bundled())
    return _current


def _bundled():
    try:
        with open(BUNDLED, "r", encoding="utf-8") as f:
            return json.load(f).get("pokemon") or {}
    except (OSError, ValueError):
        return {}


def learnsets_in(rules):
    """{species id: [move ids]} from the Showdown rules file published for the
    app (scripts/build_builder_rules.mjs), or None if it does not hold them."""
    try:
        learnsets = {
            sid: list(entry["learnset"])
            for sid, entry in rules["data"]["Learnsets"].items()
            if entry.get("learnset")
        }
    except (AttributeError, KeyError, TypeError):
        return None
    return learnsets if len(learnsets) >= MIN_LEARNSETS else None


def add(learnsets, dex, moves):
    """Put in the Pokemon and moves these learnsets have and we do not.

    Nothing is taken out. Showdown has removed a move (3 of them, once), but the
    bundled list can also be the newer of the two, and a move too many until the
    next monthly update does less harm than hiding one that is really used."""
    global _current
    have = current()
    with _lock:
        have = _current or have
        pokemon = dict(have.pokemon)
        for sid, entry in build(learnsets, dex, moves).items():
            known = pokemon.get(sid)
            if known is None:
                pokemon[sid] = entry
                continue
            names = set(known.get("learnableMoveNames") or [])
            if not names.issuperset(entry["learnableMoveNames"]):
                pokemon[sid] = dict(known, learnableMoveNames=sorted(
                    names.union(entry["learnableMoveNames"])))
        if any(pokemon[sid] is not have.pokemon.get(sid) for sid in pokemon):
            _current = Roster(pokemon)


def build(learnsets, dex, moves):
    """{species id: entry} worked out from {species id: [move ids]}.

      types       identical to the standard dex for all 236 species
      baseStats   the standard dex with HP +75 and every other stat +20
      movepools   the learnsets

    The +75/+20 rule was checked against every species and holds exactly; the
    single apparent exception is Floette, which battles with Floette-Eternal's
    stats. Showdown's learnsets are used as published and are incomplete for
    some species, so a move missing here means "not listed by Showdown", not
    "illegal in game" -- treat it as a hint, never as proof."""
    entries = {}
    for sid, move_ids in sorted(learnsets.items()):
        src = dex.get(STAT_SOURCE_OVERRIDES.get(sid, sid)) or dex.get(sid)
        if src:
            entries[sid] = _entry(sid, src, move_ids, moves)
    for form_id, move_src in FORM_MOVE_SOURCE.items():
        if form_id in entries:
            continue
        # Honour the stat override here too: Floette's moves come from the
        # Eternal entry and so must its stats, or it lands on the ordinary
        # Floette line and every number is wrong.
        src = dex.get(STAT_SOURCE_OVERRIDES.get(form_id, form_id))
        move_ids = learnsets.get(move_src)
        if src and move_ids:
            entries[form_id] = dict(
                _entry(form_id, src, move_ids, moves), movesFrom=move_src)
    return entries


def _entry(sid, src, move_ids, moves):
    base = src.get("baseStats") or {}
    stats = {
        ours: base.get(theirs, 0) + (HP_BONUS if ours == "hp" else OTHER_BONUS)
        for ours, theirs in STAT_KEYS
    }
    return {
        "showdownId": sid,
        "showdownName": src.get("name", sid),
        "types": src.get("types") or [],
        "baseStats": stats,
        "baseStatTotal": sum(stats.values()),
        "learnableMoveNames": sorted(
            (moves.get(m) or {}).get("name", m) for m in move_ids
        ),
    }
