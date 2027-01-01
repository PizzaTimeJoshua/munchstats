"""Prepare the usage data of past formats (munchstats/past_formats.py).

Reads Smogon's whole history, works out the last busy month of every format
that is over, and makes that month's packs, as build_packs.py does for the
current one, plus the index the site's list comes from. What was done before is
kept: a run without a new month on Smogon ends in seconds, and a new month costs
its battle counts and the few formats that ended.

The update-past-formats workflow runs this each month and publishes the result
to the past-formats branch. Run here, it writes into the site's own cache, so a
local site shows the result at once.

    python scripts/build_past_formats.py
    python scripts/build_past_formats.py --formats gen9vgc2023regulatione,gen7ou
    python scripts/build_past_formats.py --out ../past --jobs 4
"""

import argparse
import gzip
import json
import multiprocessing
import os
import re
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

import requests

# Workers import app.py for its data layer, not to serve traffic.
os.environ.setdefault("MUNCHSTATS_NO_WARM", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from munchstats import compact_packs, mobile_api, old_months, past_formats  # noqa: E402

SMOGON = "https://www.smogon.com/stats/"
# A month with a game update in the middle is published in parts. The site
# reads the first part there is (_fetch_remote_format_data), and so does this.
PARTS = ("", "-DLC1", "-DLC2", "-H1", "-H2")
TRIES = 4

_session = None


def get(path, **kwargs):
    """A page of Smogon's, or None if there is none. Raises if it won't answer."""
    global _session
    if _session is None:
        _session = requests.Session()
        _session.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16))
    for attempt in range(TRIES):
        try:
            reply = _session.get(SMOGON + path, timeout=60, **kwargs)
            if reply.status_code == 404:
                return None
            if reply.status_code in (200, 206):
                return reply
            problem = reply.status_code
        except requests.RequestException as error:
            problem = error
        time.sleep(3 * (attempt + 1))
    raise RuntimeError("no answer from Smogon for %s: %s" % (path, problem))


def first_part(path):
    """The first of a month's parts that has `path`: (folder, reply)."""
    month, rest = path.split("/", 1)
    for part in PARTS:
        reply = get(month + part + "/" + rest)
        if reply is not None:
            return month + part, reply
    return None, None


def list_months():
    found = re.findall(r'href="(\d{4}-\d{2})(?:-[A-Z]+\d)?/"', get("").text)
    if not found:
        raise RuntimeError("no months in Smogon's list")
    return sorted(set(found))


def read_month(month, known):
    """{format: (battles, [ratings])} for a month. `known` has the counts that
    were read before."""
    folder, listing = first_part(month + "/chaos/")
    if folder is None:
        return {}
    ratings = {}
    for code, rating in re.findall(r'href="([a-z0-9]+)-(\d+)\.json(?:\.gz)?"', listing.text):
        ratings.setdefault(code, set()).add(rating)

    def count(code):
        if code in known:
            return known[code]
        # The count is in the first lines of the usage table: 300 bytes of it do.
        part = {"Range": "bytes=0-299", "Accept-Encoding": "identity"}
        for ending in (".txt", ".txt.gz"):
            reply = get("%s/%s-0%s" % (folder, code, ending), headers=part)
            if reply is not None:
                head = reply.content[:300]
                if ending == ".txt.gz":
                    head = zlib.decompressobj(31).decompress(head)
                return int(re.search(rb"Total battles: (\d+)", head).group(1))
        return 0

    with ThreadPoolExecutor(8) as pool:
        counts = list(pool.map(count, ratings))
    return {
        code: (battles, sorted(ratings[code], key=int))
        for code, battles in zip(ratings, counts)
    }


def build(job):
    """Make one format's packs. Returns (format, month, ratings, bytes, error)."""
    code, month, ratings, out = job
    done, size = [], 0
    try:
        for rating in ratings:
            pack = make_pack(code, month, rating)
            if pack is None:
                continue
            # As the page and the app will read it, and only if it comes back
            # exactly: encode() checks.
            compact = compact_packs.encode(json.loads(json.dumps(pack)))
            _, packed = compact_packs.gzipped(compact)
            path = os.path.join(out, *past_formats.pack_path(code, month, rating).split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".tmp", "wb") as file:
                file.write(packed)
            os.replace(path + ".tmp", path)
            done.append(rating)
            size += len(packed)
        return code, month, done, size, None if done else "nobody counted at any rating"
    except Exception as error:
        return code, month, [], 0, "%s: %s" % (type(error).__name__, error)


def make_pack(code, month, rating):
    """What the usage page shows of every Pokemon, or None if there are none."""
    import app  # here, so that only the workers load the site's data

    source = load(month, code, rating)
    battles = (source.get("info") or {}).get("number of battles", 0)
    usage = {}
    for name, entry in source["data"].items():
        raw = entry.get("Raw count") or 0
        usage[name] = entry.get("usage") or 0
        # Null where no battle carried any weight (app.fetch_index_data).
        if not usage[name] and raw and battles:
            usage[name] = raw / (battles * 2)
    pokemon = {}
    for rank, name in enumerate(sorted(usage, key=usage.get, reverse=True), 1):
        entry = app.fix_no_ability(code, name, source["data"][name])
        page = {
            **app.compile_pokemon_details(entry, name, code),
            "current_pokemon": [
                name, round(usage[name] * 100, 2), rank, app.get_pokemon_sprite(name)],
            "is_transformed": app.is_form_not_in_replays(name),
        }
        pokemon[name] = mobile_api.build_pokemon_payload(
            page, month, code, rating, include_graph=True)
    if not pokemon:
        return None
    return {
        "api_version": mobile_api.API_VERSION, "month": month, "format": code,
        "format_name": app.formatDisplayNames.get(code, code), "rating": rating,
        "battles": battles, "species_count": len(pokemon), "pokemon": pokemon,
    }


def load(month, code, rating):
    """One of Smogon's files, whole, in the shape of today's."""
    path = "%s/chaos/%s-%s.json" % (month, code, rating)
    folder, reply = first_part(path + ".gz")
    if reply is not None:
        found = json.loads(gzip.decompress(reply.content))
    else:
        folder, reply = first_part(path)
        if reply is None:
            raise RuntimeError("Smogon has no " + path)
        found = reply.json()

    def report():
        for ending in (".txt", ".txt.gz"):
            reply = get("%s/%s-%s%s" % (folder, code, rating, ending))
            if reply is not None:
                return reply.content
        return None

    return old_months.modernize(found, month, report)


def write_index(path, history, ready, latest):
    """history is {month: {format: (battles, [ratings])}}, ready is {format:
    [month, [ratings]]}."""
    ratings, formats = [], {}
    for month in sorted(history):
        for code, (battles, found) in sorted(history[month].items()):
            if found not in ratings:
                ratings.append(found)
            formats.setdefault(code, {"months": []})["months"].append(
                [month, battles, ratings.index(found)])
    for code, entry in ready.items():
        if code in formats:
            formats[code]["ready"] = entry
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as file:
        json.dump({
            "version": past_formats.VERSION, "latest": latest, "ratings": ratings,
            "formats": dict(sorted(formats.items())),
        }, file, separators=(",", ":"))
    os.replace(path + ".tmp", path)


def read_index(path):
    """What an earlier run found and made: (history, ready)."""
    try:
        with open(path, encoding="utf-8") as file:
            found = json.load(file)
    except FileNotFoundError:
        return {}, {}
    history, ready = {}, {}
    for code, entry in found["formats"].items():
        for month, battles, place in entry["months"]:
            history.setdefault(month, {})[code] = (battles, found["ratings"][place])
        if "ready" in entry and found["version"] == past_formats.VERSION:
            ready[code] = entry["ready"]
    return history, ready


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=past_formats.CACHE_DIR)
    parser.add_argument("--formats", help="only these, comma-separated")
    parser.add_argument("--jobs", type=int, default=min(4, multiprocessing.cpu_count()),
                        help="files worked on at once (default: up to 4)")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    index_path = os.path.join(args.out, "index.json")
    past_formats.load("stats")
    history, ready = read_index(index_path)
    started = time.time()

    months = list_months()
    latest = months[-1]
    for month in months:
        # The newest month is read again each time: Smogon puts a month up over
        # several hours, and the last run may have seen half of it.
        if month not in history or month == latest:
            known = {code: battles for code, (battles, _) in history.get(month, {}).items()}
            history[month] = read_month(month, known)
            print("%s: %d formats" % (month, len(history[month])), flush=True)

    counts = {}
    for month, formats in history.items():
        for code, (battles, _) in formats.items():
            counts.setdefault(code, {})[month] = battles
    only = set(args.formats.split(",")) if args.formats else None
    jobs = []
    for code, battles in sorted(counts.items()):
        if not past_formats.is_past(code, battles, latest) or (only and code not in only):
            continue
        month = past_formats.busy_month(battles)
        if ready.get(code, [None])[0] != month:
            jobs.append((code, month, history[month][code][1], args.out))
    print("%d past formats to prepare, %d ready" % (len(jobs), len(ready)), flush=True)

    failed, size = [], 0
    if jobs:
        with multiprocessing.Pool(min(args.jobs, len(jobs))) as pool:
            for done, result in enumerate(pool.imap_unordered(build, jobs), 1):
                code, month, ratings, packed, error = result
                if error:
                    failed.append("%s %s: %s" % (code, month, error))
                else:
                    ready[code] = [month, ratings]
                    size += packed
                if done % 20 == 0 or done == len(jobs):
                    write_index(index_path, history, ready, latest)
                    print("  %d of %d, %.0f MB, %d s" % (
                        done, len(jobs), size / 2**20, time.time() - started), flush=True)
    write_index(index_path, history, ready, latest)
    print("%d past formats ready" % len(ready))
    # The ones that failed are not listed on the site, and the next run tries
    # them again.
    for line in failed:
        print("FAILED " + line)
    sys.exit(1 if failed and len(failed) == len(jobs) else 0)


if __name__ == "__main__":
    main()
