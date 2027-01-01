"""What a format is played with.

Two questions the format's name alone cannot answer:

* its level, and whether it is singles or doubles. Showdown sets both per
  format, and neither follows from the name: Doubles OU is played at level 100,
  VGC at 50, Little Cup at 5; BSS is singles and Metronome Battle is doubles.
  stats/format_rules.json holds Showdown's answer for every format Smogon has
  published stats for.

* what its Pokémon and moves were like. stats/pokedex.json and stats/moves.json
  describe the current generation. stats/old_gens.json holds what was different
  in each earlier one, newest first: Gen 3 is today's data with the changes of
  Gens 8, 7, 6, 5, 4 and 3 applied in that order.

Both files are rewritten by scripts/update_all_data.py.
"""

import json
import os
import re

CURRENT_GENERATION = 9
# Smogon named formats without a generation ("ou", "vgc2015") while Gen 6 was
# the current one. Every format since carries its "genN".
UNPREFIXED_GENERATION = 6

# Moves were physical or special by type until Gen 4 split them one by one.
_SPECIAL_TYPES = {
    "Fire", "Water", "Grass", "Electric", "Ice", "Psychic", "Dark", "Dragon",
}

_format_rules = {}
_old_gens = {}


def load(data_directory):
    """Read both data files. A missing one leaves the fallbacks in charge."""
    global _format_rules, _old_gens
    _format_rules = _read(os.path.join(data_directory, "format_rules.json"))
    _old_gens = _read(os.path.join(data_directory, "old_gens.json"))


def _read(path):
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError) as error:
        print(f"Warning: could not read {path}: {error}")
        return {}


# ─── Format rules ────────────────────────────────────────────────────────────

def generation(format_code):
    """The generation a format is played in, as a number from 1 to 9."""
    match = re.match(r"gen(10|\d)", (format_code or "").lower())
    if not match:
        return UNPREFIXED_GENERATION if format_code else CURRENT_GENERATION
    return max(1, min(int(match.group(1)), CURRENT_GENERATION))


def guess_rules(format_code):
    """[level, game type] read off a name, for a format the file does not know.

    That is a format new since the last data update, or one Showdown ran for
    only a few days.
    """
    name = (format_code or "").lower()

    def has(*words):
        return any(word in name for word in words)

    if re.search(r"lc(suspecttest)?$", name) or has("littlecup"):
        level = 5
    elif has("vgc", "bss", "champions", "battlestadium", "battlespot", "gbu",
             "battlefestival"):
        level = 50
    else:
        level = 100
    doubles = has("doubl", "vgc", "2v2", "triples", "metronome", "partnersincrime")
    return [level, "doubles" if doubles else "singles"]


def _rules(format_code):
    return _format_rules.get((format_code or "").lower()) or guess_rules(format_code)


def level(format_code):
    """The level a format's Pokémon battle at."""
    return _rules(format_code)[0]


def is_doubles(format_code):
    """True unless the format is a singles one.

    Triples and free-for-alls count as doubles: a move that hits several
    Pokémon is weakened in them in the same way.
    """
    return _rules(format_code)[1] != "singles"


def summary(format_code):
    """The same facts for the browser."""
    return {
        "generation": generation(format_code),
        "level": level(format_code),
        "doubles": is_doubles(format_code),
    }


# ─── Pokémon and moves as they were ──────────────────────────────────────────

def _datasets(format_code):
    """The change lists to apply for a format, in order."""
    gen = generation(format_code)
    names = [f"gen{n}" for n in range(CURRENT_GENERATION - 1, gen - 1, -1)]
    # A game with changes of its own inside a generation, such as gen8bdsp.
    rules = _rules(format_code)
    if len(rules) > 2:
        names.append(rules[2])
    return [_old_gens[name] for name in names if name in _old_gens]


def _as_it_was(kind, key, entry, format_code):
    changes = [
        change for dataset in _datasets(format_code)
        if (change := dataset.get(kind, {}).get(key))
    ]
    if not entry or not changes:
        return entry
    merged = dict(entry)
    for change in changes:
        merged.update(change)
    return merged


def species(key, entry, format_code):
    """A pokedex entry with the stats and typing it had in a format's generation."""
    return _as_it_was("species", key, entry, format_code)


def move(key, entry, format_code):
    """A move entry with the power, type and category it had back then."""
    entry = _as_it_was("moves", key, entry, format_code)
    if entry and generation(format_code) <= 3 and entry.get("category") != "Status":
        category = "Special" if entry.get("type") in _SPECIAL_TYPES else "Physical"
        if entry.get("category") != category:
            entry = {**entry, "category": category}
    return entry


def exists(entry, format_code):
    """Whether a Pokémon or move can be used in a format of Gens 1 to 8.

    Takes an entry from species() or move(). National Dex formats bring back
    what its own generation left out ("Past").
    """
    missing = entry.get("isNonstandard")
    if not missing:
        return True
    return missing == "Past" and bool(
        re.search("nationaldex|natdex", (format_code or "").lower())
    )
