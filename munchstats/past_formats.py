"""Past formats: usage data made ready ahead of time.

Smogon keeps every month since November 2014, but only as whole files: one
format at one rating is 2 to 8 MB to download and far more in memory. And
nobody remembers which month a format was last played in. So for every format
that is over, its last busy month is prepared in advance, and the site lists
them by name.

scripts/build_past_formats.py prepares them, a workflow runs it and publishes
the result to the past-formats branch, and this module reads that:

    index.json                               every format's battles in every month
    <month>/<format>__<rating>.c.json.gz     a past format in its last busy month

Each of those files is a compact pack (compact_packs.py), the kind the app
already downloads for the current month: what the page shows of every Pokemon,
in 100 to 700 KB. Any other month of a past format is still read from Smogon.

index.json:
    {"version": 2, "latest": "2026-11", "ratings": [["0", "1500", ...], ...],
     "formats": {"gen9vgc2023regulatione": {
         "months": [["2023-09", 1182190, 0], ...],    battles, place in "ratings"
         "ready": ["2023-12", ["0", "1500", ...]]}}}  month and ratings prepared

stats/past_formats.json has the names of the formats Showdown has dropped, and
the formats where it dealt the teams ("dealt"): usage says nothing about those,
because nobody chose the Pokemon.

Nothing here imports Flask.
"""

import gzip
import json
import os
import threading
import time

import requests

from munchstats import compact_packs, upstream
from munchstats.mobile_api import pack_filename

# Raise it when the packs should change, and the next run makes them all again.
VERSION = 2

# PAST_FORMATS_URL can point at a local directory server for development.
DATA_URL = os.environ.get(
    "PAST_FORMATS_URL",
    "https://raw.githubusercontent.com/PizzaTimeJoshua/munchstats/past-formats/",
)
CACHE_DIR = os.path.join("cache", "past_formats")
INDEX_TTL = 30 * 60  # the check is conditional: unchanged costs no download

names = {}     # format -> display name, for formats meta_names.json never had
_dealt = set()


def load(data_directory):
    """Read stats/past_formats.json."""
    global names, _dealt
    try:
        with open(os.path.join(data_directory, "past_formats.json"), encoding="utf-8") as file:
            found = json.load(file)
    except (OSError, ValueError) as error:
        print("Warning: could not read past_formats.json: %s" % error)
        return
    names, _dealt = found["names"], set(found["dealt"])


# ─── Which formats, and which month ──────────────────────────────────────────

# A format nobody played is not worth a line in the list.
MIN_BATTLES = 100
# The last month in a format's history is often its leftovers: VGC 2023
# Regulation E had 479,956 battles in December 2023 and 3,414 in January 2024.
# The last busy month is the last one with this share of its best month's.
BUSY_SHARE = 0.10
# Smogon still publishes some formats that are over, because a few people play
# on. Below this share of the best month they count as past formats as well.
QUIET_SHARE = 0.01
# "[Gen 9 Champions] OU", misspelled by Showdown for its first days.
LEFT_OUT = {"gen9champoinsou"}


def busy_month(battles):
    """The month a past format opens on. Takes {month: battles}."""
    best = max(battles.values())
    return max(month for month, count in battles.items() if count >= BUSY_SHARE * best)


def is_past(code, battles, latest):
    """Whether a format is over, as of the month `latest`."""
    best = max(battles.values(), default=0)
    if best < MIN_BATTLES or code in LEFT_OUT or code in _dealt:
        return False
    return battles.get(latest, 0) < QUIET_SHARE * best


def pack_path(code, month, rating):
    """Where a pack is, on the branch and in the cache."""
    return "%s/%s" % (month, compact_packs.compact_filename(pack_filename(code, rating)))


# ─── The index ───────────────────────────────────────────────────────────────

_parsed = {"stamp": None, "index": None}
_parsed_lock = threading.Lock()


def _cached(name):
    return os.path.join(CACHE_DIR, *name.split("/"))


def index(needed=False):
    """{"formats": {code: {"battles": {month: n}, "places": one for each of those
    months, "ready": [month, ratings]}}, "ratings": what each place stands for,
    "months": every month}, or None while there is none to be had.

    `needed` is for an answer that is nothing without it; a page that only adds
    to itself with it waits less."""
    path, checked = _cached("index.json"), _cached("index.etag")
    try:
        fresh = time.time() - os.path.getmtime(checked) < INDEX_TTL
    except OSError:
        fresh = False
    if not fresh:
        upstream.refresh(
            "past formats", _fetch_index, have_copy=os.path.exists(path) or not needed,
        )
    try:
        stat = os.stat(path)
    except OSError:
        return None
    stamp = (stat.st_mtime_ns, stat.st_size)
    with _parsed_lock:
        if _parsed["stamp"] != stamp:
            try:
                with open(path, encoding="utf-8") as file:
                    found = _arrange(json.load(file))
            except (OSError, ValueError, KeyError):
                return _parsed["index"]
            _parsed.update(stamp=stamp, index=found)
        return _parsed["index"]


def _arrange(found):
    """The file's contents, by format. It stays in memory, so what repeats is
    kept once: 150 months and a few lists of ratings serve 12,000 entries."""
    formats, months = {}, {}
    for code, entry in found["formats"].items():
        formats[code] = {
            "battles": {
                months.setdefault(month, month): count for month, count, _ in entry["months"]
            },
            "places": bytes(place for _, _, place in entry["months"]),
            "ready": entry.get("ready"),
        }
    return {"formats": formats, "ratings": found["ratings"], "months": sorted(months)}


def _fetch_index():
    path, checked = _cached("index.json"), _cached("index.etag")
    etag = ""
    if os.path.exists(path) and os.path.exists(checked):
        with open(checked, encoding="utf-8") as file:
            etag = file.read().strip()
    reply = requests.get(
        DATA_URL + "index.json", timeout=10,
        headers={"If-None-Match": etag} if etag else {},
    )
    if reply.status_code == 200:
        _arrange(reply.json())  # raises if it is anything else
        _store(path, reply.content)
        etag = reply.headers.get("ETag", "")
    elif reply.status_code not in (304, 404):
        return False
    # 404: nothing is published yet. A copy built on this computer stays.
    _store(checked, etag.encode())
    return True


def _store(path, content):
    """Write in one go: a visitor can be reading the old file meanwhile."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as file:
        file.write(content)
    os.replace(path + ".tmp", path)


def _format(code):
    found = index()
    return (found["formats"].get(code) if found else None) or {}


def listing(latest):
    """[[format, month it opens on, battles that month], ...]: every format
    that is over as of `latest` and prepared, the newest and then the busiest
    first. None if there is no index."""
    found = index(needed=True)
    if not found:
        return None
    rows = [
        [code, entry["ready"][0], entry["battles"].get(entry["ready"][0], 0)]
        for code, entry in found["formats"].items()
        if entry["ready"] and is_past(code, entry["battles"], latest)
    ]
    rows.sort(key=lambda row: (row[1], row[2]), reverse=True)
    return rows


def opens_on(code, latest):
    """The month a past format opens on, or None if it is not one."""
    entry = _format(code)
    if entry.get("ready") and is_past(code, entry["battles"], latest):
        return entry["ready"][0]
    return None


def battles(code):
    """{month: battles} for a format, {} if the index does not know it."""
    return _format(code).get("battles", {})


def months():
    """Every month in the index."""
    found = index()
    return found["months"] if found else []


def formats_in(month):
    """{format: [ratings]} for a month, or None if the index does not have it,
    or may not have all of it: Smogon puts a month up over several hours."""
    found = index()
    if not found or month not in found["months"][:-1]:
        return None
    return {
        code: found["ratings"][entry["places"][list(entry["battles"]).index(month)]]
        for code, entry in found["formats"].items() if month in entry["battles"]
    }


# ─── A format's packs ────────────────────────────────────────────────────────

def ratings(code, month):
    """The ratings prepared for a format in a month, [] if it is another month."""
    ready = _format(code).get("ready")
    return ready[1] if ready and ready[0] == month else []


# Unpacking is all work for the processor, which the threads share: one at a
# time takes no longer, and 8 visitors need the memory of one.
_unpacking = threading.Lock()


def look_up(code, month, rating, choose):
    """({name: usage}, a name, its payload) from a prepared pack, or None if
    there is none to be had. choose() gets every name, the most used first, and
    returns the one to read."""
    if rating not in ratings(code, month):
        return None
    name = pack_path(code, month, rating)
    path = _cached(name)
    if not os.path.exists(path):
        upstream.refresh(
            ("past format", name), lambda: _fetch_pack(name), have_copy=False,
        )
    try:
        with _unpacking, gzip.open(path, "rt", encoding="utf-8") as file:
            return compact_packs.look_up(file.read(), choose)
    except (OSError, EOFError, ValueError, KeyError, IndexError):
        return None


def _fetch_pack(name):
    reply = requests.get(DATA_URL + name, timeout=(5, 15))
    if reply.status_code != 200:
        return reply.status_code == 404
    gzip.decompress(reply.content)  # raises if it came damaged: it has a checksum
    _store(_cached(name), reply.content)
    return True
