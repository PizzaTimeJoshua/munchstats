"""Replay search databases: one SQLite file per format holding its replay list
and team rankings, so a search reads only the replays that can match it rather
than the whole list.

The update-replay-stats workflow builds them from the search-replays-list and
team-rankings JSONs the scraper writes, compresses them with xz, and publishes
them to the replay-data branch beside the gzipped JSONs:

    python scripts/build_replay_db.py --src site-data/stats/replays --out site-data/stats/replays

app.py fetches one like any other replay data file and reads it through
replays() and teams() below. The JSONs stay published: they are what the site
reads for a format with no usable database, and what older deploys read.

A database narrows a search; it does not decide it. replays() and teams() return
every record that could pass app.py's filters (a superset), in the list's own
order, as the same dicts ijson makes from the JSON, and app.py runs its own
checks on each exactly as before. So results are the same either way; the
records that cannot match are just never read. Whatever the SQL leaves out
(say, more names than MAX_IN_VALUES) is still filtered correctly, only by
app.py, and any narrowing added here must never drop a record those checks
would keep.
"""
import argparse
import glob
import gzip
import json
import os
import re
import sys
import time
from decimal import Decimal
from pathlib import Path

try:
    import sqlite3
except ImportError:  # a Python built without it: app.py reads the JSON
    sqlite3 = None

AVAILABLE = sqlite3 is not None

# Bump when the tables change. app.py reads only databases of this version and
# falls back to the JSON for any other, so a deploy and a published database
# that disagree fall back to the old search instead of breaking it.
SCHEMA_VERSION = 1

# Past this many names, a filter is left to app.py instead of being written out
# as SQL parameters, which SQLite caps per statement. Skipping a filter here
# is always safe; see above.
MAX_IN_VALUES = 200

SCHEMA = """
-- Kept narrow, so a filter on rating scans a few bytes a replay
-- rather than every record's JSON; replay_doc holds that.
CREATE TABLE replay (
    rid INTEGER PRIMARY KEY,   -- position in the list, from 1: the list's order
    rating NUMERIC,            -- the record's rating; NULL if not a number
    usage_min NUMERIC,         -- min(usage_score); unused, app.py scores teams itself
    winner_side INTEGER        -- 0 or 1 for winner_index 1 or 2, else NULL
);
CREATE TABLE replay_doc (
    rid INTEGER PRIMARY KEY,
    doc TEXT NOT NULL          -- the record itself, as JSON
);
CREATE TABLE mon (
    name_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE  -- as the lists spell it, e.g. "Floette-Eternal"
);
-- Each Pokemon on each side's team ("teams").
CREATE TABLE slot (
    name_id INTEGER NOT NULL,
    rid INTEGER NOT NULL,
    side INTEGER NOT NULL,
    PRIMARY KEY (name_id, rid, side)
) WITHOUT ROWID;
-- Each Pokemon each side brought to the battle ("teamused").
CREATE TABLE used (
    name_id INTEGER NOT NULL,
    rid INTEGER NOT NULL,
    side INTEGER NOT NULL,
    PRIMARY KEY (name_id, rid, side)
) WITHOUT ROWID;
-- Each player's name as the player filter compares it: player_key().
CREATE TABLE player (
    name_key TEXT NOT NULL,
    rid INTEGER NOT NULL,
    PRIMARY KEY (name_key, rid)
) WITHOUT ROWID;
-- Each player's Showdown userid, user_id(), by replay: for skipping bots.
CREATE TABLE player_uid (
    rid INTEGER NOT NULL,
    uid TEXT NOT NULL,
    PRIMARY KEY (rid, uid)
) WITHOUT ROWID;
CREATE TABLE team (
    tid INTEGER PRIMARY KEY,   -- position in the rankings, from 1
    doc TEXT NOT NULL
);
CREATE TABLE team_mon (
    name_id INTEGER NOT NULL,
    tid INTEGER NOT NULL,
    PRIMARY KEY (name_id, tid)
) WITHOUT ROWID;
"""

# Rows are written to these unordered first and copied into the real tables
# sorted, which is much faster than inserting into a WITHOUT ROWID table out of
# key order.
STAGING = """
CREATE TEMP TABLE slot_in (name_id INTEGER, rid INTEGER, side INTEGER);
CREATE TEMP TABLE used_in (name_id INTEGER, rid INTEGER, side INTEGER);
CREATE TEMP TABLE player_in (name_key TEXT, rid INTEGER);
CREATE TEMP TABLE player_uid_in (rid INTEGER, uid TEXT);
CREATE TEMP TABLE team_mon_in (name_id INTEGER, tid INTEGER);
"""
UNSTAGE = """
INSERT OR IGNORE INTO slot SELECT name_id, rid, side FROM slot_in ORDER BY 1, 2, 3;
INSERT OR IGNORE INTO used SELECT name_id, rid, side FROM used_in ORDER BY 1, 2, 3;
INSERT OR IGNORE INTO player SELECT name_key, rid FROM player_in ORDER BY 1, 2;
INSERT OR IGNORE INTO player_uid SELECT rid, uid FROM player_uid_in ORDER BY 1, 2;
INSERT OR IGNORE INTO team_mon SELECT name_id, tid FROM team_mon_in ORDER BY 1, 2;
DROP TABLE slot_in;
DROP TABLE used_in;
DROP TABLE player_in;
DROP TABLE player_uid_in;
DROP TABLE team_mon_in;
"""

BATCH = 5000


def db_filename(fmt):
    """The published name, before compression: "replays-gen9ou.sqlite"."""
    return "replays-%s.sqlite" % fmt


def player_key(name):
    """A player name as the searcher's player filter matches it: lowercased,
    spaces dropped. app.py's filter calls this too, so the two cannot drift."""
    return name.lower().replace(" ", "")


def user_id(name):
    """A Showdown userid: lowercase with every non-alphanumeric stripped, the
    form the bot list is in. app.py's showdown_user_id is this."""
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower())


class Unusable(Exception):
    """The database cannot answer this: another schema version, no rankings in
    it, or not a readable SQLite file. app.py reads the JSON instead."""


class NoRankings(Unusable):
    """Built without team rankings, as formats without them are: nothing
    wrong, the rankings JSON (if any) answers instead."""


# ─── Building ────────────────────────────────────────────────────────────────


def _number(value):
    """value if it is an int or a float (bool excluded), else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _usage_min(record):
    """min(usage_score), or None unless all are numbers. Nothing reads it now:
    the scraper's scores are always 0, so app.py works them out from the
    ladder stats (usage_scores). The column stays until the next schema
    version, since dropping it would change SCHEMA_VERSION on its own."""
    scores = record.get("usage_score", [600, 600])
    if not isinstance(scores, list) or not scores:
        return None
    numbers = [_number(s) for s in scores]
    if any(n is None for n in numbers):
        return None
    return min(numbers)


def _winner_side(record):
    """The side app.py's winner filter credits: 0 for winner_index 1, 1 for
    2, None for anything else (no winner)."""
    index = record.get("winner_index")
    return 0 if index == 1 else 1 if index == 2 else None


def _dump(record):
    # Not ASCII-escaped: ijson (here and in app.py) rejects a string SQLite
    # could not store (an unpaired surrogate), so every one here is valid UTF-8.
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"))


def _load(doc):
    # ijson reads non-integers as Decimal, so the JSON path hands app.py
    # Decimals (team rankings' win_rate and rank_score). Matching that keeps
    # what the site returns byte-identical.
    return json.loads(doc, parse_float=Decimal)


def _open_json(path):
    return gzip.open(path, "rb") if path.endswith(".gz") else open(path, "rb")


def _fill(conn, list_path, rankings_path):
    import ijson  # only the build needs it; the site has it anyway

    names = {}

    def name_id(name):
        if name not in names:
            names[name] = len(names) + 1
        return names[name]

    conn.executescript(SCHEMA + STAGING)

    rows, docs, slots, used, players, uids = [], [], [], [], [], []

    def flush_replays():
        conn.executemany("INSERT INTO replay VALUES (?, ?, ?, ?)", rows)
        conn.executemany("INSERT INTO replay_doc VALUES (?, ?)", docs)
        conn.executemany("INSERT INTO slot_in VALUES (?, ?, ?)", slots)
        conn.executemany("INSERT INTO used_in VALUES (?, ?, ?)", used)
        conn.executemany("INSERT INTO player_in VALUES (?, ?)", players)
        conn.executemany("INSERT INTO player_uid_in VALUES (?, ?)", uids)
        del rows[:], docs[:], slots[:], used[:], players[:], uids[:]

    replay_count = 0
    with _open_json(list_path) as f:
        # use_float: the floats are written back out as Python's shortest
        # repr, the same text the scraper's json.dump wrote, so _load()'s
        # Decimal equals the one ijson makes from the JSON.
        for rid, record in enumerate(ijson.items(f, "item", use_float=True), 1):
            rows.append((rid, _number(record.get("rating", 0)), _usage_min(record),
                         _winner_side(record)))
            docs.append((rid, _dump(record)))
            for side, team in enumerate(record.get("teams") or []):
                slots.extend((name_id(p), rid, side) for p in team)
            for side, brought in enumerate(record.get("teamused") or []):
                used.extend((name_id(p), rid, side) for p in brought)
            for p in record.get("players") or []:
                players.append((player_key(p), rid))
                uids.append((rid, user_id(p)))
            replay_count = rid
            if len(rows) >= BATCH:
                flush_replays()
    flush_replays()

    team_count = 0
    if rankings_path:
        teams, team_mons = [], []

        def flush_teams():
            conn.executemany("INSERT INTO team VALUES (?, ?)", teams)
            conn.executemany("INSERT INTO team_mon_in VALUES (?, ?)", team_mons)
            del teams[:], team_mons[:]

        with _open_json(rankings_path) as f:
            for tid, record in enumerate(ijson.items(f, "item", use_float=True), 1):
                teams.append((tid, _dump(record)))
                team_mons.extend((name_id(p), tid) for p in record.get("team") or [])
                team_count = tid
                if len(teams) >= BATCH:
                    flush_teams()
        flush_teams()

    conn.executemany("INSERT INTO mon VALUES (?, ?)", ((i, n) for n, i in names.items()))
    conn.executescript(UNSTAGE)
    return replay_count, team_count


def build(list_path, rankings_path, out_path):
    """Write one format's database from its replay list and, when
    rankings_path names a file, its team rankings. The same input gives the
    same bytes, so an unchanged format keeps its ETag. Returns
    (replays, teams)."""
    tmp = "%s.tmp-%d" % (out_path, os.getpid())
    try:
        conn = sqlite3.connect(tmp)
        try:
            conn.execute("PRAGMA journal_mode = OFF")
            conn.execute("PRAGMA synchronous = OFF")
            counts = _fill(conn, list_path, rankings_path)
            conn.execute("PRAGMA user_version = %d" % SCHEMA_VERSION)
            conn.commit()
            conn.execute("VACUUM")
        finally:
            conn.close()
        os.replace(tmp, out_path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return counts


# ─── Reading ─────────────────────────────────────────────────────────────────


def _connect(path):
    if sqlite3 is None:
        raise Unusable("this Python has no sqlite3 module")
    # Read-only, and immutable: no locks and no change checks. Safe because a
    # database is only ever replaced whole by a rename (get_replay_data_file),
    # never written in place, and a connection open across a rename keeps
    # reading the file it opened.
    uri = Path(path).resolve().as_uri() + "?mode=ro&immutable=1"
    conn = None
    try:
        conn = sqlite3.connect(uri, uri=True)
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.Error as e:
        if conn is not None:
            conn.close()
        raise Unusable(str(e))
    if version != SCHEMA_VERSION:
        conn.close()
        raise Unusable("schema version %s, not %s" % (version, SCHEMA_VERSION))
    return conn


class Records:
    """The records a query found, decoded, in order. Use it in a with block
    (or call close()) to release the database; it also closes once it has
    been read to the end."""

    def __init__(self, conn, sql=None, args=()):
        self._conn = conn
        self._cursor = conn.execute(sql, args) if sql else None

    def __iter__(self):
        return self

    def __next__(self):
        row = self._cursor.fetchone() if self._cursor is not None else None
        if row is None:
            self.close()
            raise StopIteration
        return _load(row[0])

    def close(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = self._cursor = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _marks(values):
    return ",".join("?" * len(values))


def _name_ids(conn, names):
    """The ids of those of `names` that some list mentions. Fewer ids than
    names means a name that is on no team at all."""
    return [r[0] for r in conn.execute(
        "SELECT name_id FROM mon WHERE name IN (%s)" % _marks(names), names)]


# slot and used hold one row per (name, replay, side), so counting a replay
# side's rows among the names gives how many of the names that side has.
_ALL_ON_ONE_SIDE = ("r.rid IN (SELECT rid FROM {table} WHERE name_id IN ({marks})"
                    " GROUP BY rid, side HAVING COUNT(*) = ?)")
_ANY_ON_EITHER_SIDE = "r.rid IN (SELECT rid FROM {table} WHERE name_id IN ({marks}))"
_WINNER_SLOTS = ("SELECT s.rid FROM slot s"
                 " JOIN replay w ON w.rid = s.rid AND w.winner_side = s.side"
                 " WHERE s.name_id IN ({marks})")
_ALL_ON_WINNER = "r.rid IN (" + _WINNER_SLOTS + " GROUP BY s.rid HAVING COUNT(*) = ?)"
_ANY_ON_WINNER = "r.rid IN (" + _WINNER_SLOTS + ")"


def _query(path, build_query):
    conn = _connect(path)
    try:
        sql, args = build_query(conn)
        return Records(conn, sql, args)
    except sqlite3.Error as e:
        conn.close()
        raise Unusable(str(e))
    except BaseException:
        conn.close()
        raise


def replays(path, pokemon=(), all_pokemon=True, used=False, winner=False,
            players=(), max_rating=0, skip_users=()):
    """The replays app.py's find_replays still has to check, in the list's
    order. It filters as app.py does, by the same arguments:

    - pokemon / all_pokemon: one side's team has all of them, or (not
      all_pokemon) either side's team has any of them;
    - used: the same of what a side brought to the battle;
    - winner: the same of the winning side's team;
    - players: a player whose player_key() is one of these;
    - max_rating: a rating at most this (0 means no limit);
    - skip_users: no player whose user_id() is one of these (the bot list,
      as app.py holds it at the time; bots crowd the top of the list).

    Empty arguments filter nothing, except one case that follows app.py: with
    no Pokemon named, its brought and winner checks under "any" look for an
    empty intersection, so they pass nothing. (Under "all" an empty set is a
    subset of every team, so only the winner check still needs a winner.)
    Raises Unusable."""

    def build_query(conn):
        where, args = [], []
        names = sorted(set(pokemon))
        if not names:
            if (used or winner) and not all_pokemon:
                return None, ()
            if winner:
                where.append("r.winner_side IS NOT NULL")
        elif len(names) <= MAX_IN_VALUES:
            ids = _name_ids(conn, names)
            if not ids or (all_pokemon and len(ids) < len(names)):
                return None, ()  # a name on no team, or no known name: no match
            marks = _marks(ids)
            count = [len(ids)] if all_pokemon else []
            team_filter = _ALL_ON_ONE_SIDE if all_pokemon else _ANY_ON_EITHER_SIDE
            for table in ["slot"] + (["used"] if used else []):
                where.append(team_filter.format(table=table, marks=marks))
                args += ids + count
            if winner:
                where.append((_ALL_ON_WINNER if all_pokemon else _ANY_ON_WINNER).format(marks=marks))
                args += ids + count
        keys = sorted(set(players))
        if keys and len(keys) <= MAX_IN_VALUES:
            where.append("r.rid IN (SELECT rid FROM player WHERE name_key IN (%s))" % _marks(keys))
            args += keys
        if max_rating > 0:
            where.append("(r.rating IS NULL OR r.rating <= ?)")
            args.append(max_rating)
        if skip_users:
            # Hundreds of ids, past any sensible parameter count: a temp table
            # on this connection (a read-only one can still write those).
            conn.execute("CREATE TEMP TABLE skip_uid (uid TEXT PRIMARY KEY)")
            conn.executemany("INSERT OR IGNORE INTO skip_uid VALUES (?)",
                             ((uid,) for uid in skip_users))
            # CROSS JOIN fixes the loop order: a replay's two players, each
            # looked up in skip_uid, not every skipped id looked up in turn.
            where.append("NOT EXISTS (SELECT 1 FROM player_uid u CROSS JOIN skip_uid s"
                         " WHERE u.rid = r.rid AND s.uid = u.uid)")
        sql = "SELECT d.doc FROM replay r JOIN replay_doc d ON d.rid = r.rid"
        if where:
            sql += " WHERE " + " AND ".join(where)
        return sql + " ORDER BY r.rid", args

    return _query(path, build_query)


def teams(path, pokemon=(), all_pokemon=True):
    """The ranked teams app.py's stream_team_rankings still has to check, in
    ranking order: those with all (all_pokemon) or any of `pokemon`. Raises
    Unusable, including for a database built without rankings, so app.py
    reads the rankings JSON instead."""

    def build_query(conn):
        if conn.execute("SELECT NOT EXISTS (SELECT 1 FROM team)").fetchone()[0]:
            raise NoRankings("no team rankings in this database")
        sql, args = "SELECT doc FROM team", []
        names = sorted(set(pokemon))
        if names and len(names) <= MAX_IN_VALUES:
            ids = _name_ids(conn, names)
            if not ids or (all_pokemon and len(ids) < len(names)):
                return None, ()
            if all_pokemon:
                sql += (" WHERE tid IN (SELECT tid FROM team_mon WHERE name_id IN (%s)"
                        " GROUP BY tid HAVING COUNT(*) = ?)" % _marks(ids))
                args = ids + [len(ids)]
            else:
                sql += " WHERE tid IN (SELECT tid FROM team_mon WHERE name_id IN (%s))" % _marks(ids)
                args = ids
        return sql + " ORDER BY tid", args

    return _query(path, build_query)


# ─── Command line ────────────────────────────────────────────────────────────


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Build each format's replay search database from the "
        "search-replays-list-<format>.json (and team-rankings-<format>.json) in --src.")
    parser.add_argument("--src", required=True, help="folder holding the replay JSONs")
    parser.add_argument("--out", help="folder to write replays-<format>.sqlite to (default: --src)")
    parser.add_argument("--format", action="append", dest="formats",
                        help="only this format (repeatable)")
    opts = parser.parse_args(argv)
    if sqlite3 is None:
        sys.exit("this Python has no sqlite3 module")
    out = opts.out or opts.src
    os.makedirs(out, exist_ok=True)

    lists = {}
    # Sorted so a plain .json comes before its .json.gz, and wins.
    for list_path in sorted(glob.glob(os.path.join(opts.src, "search-replays-list-*.json*"))):
        m = re.fullmatch(r"search-replays-list-([a-z0-9]+)\.json(\.gz)?", os.path.basename(list_path))
        if m and not (opts.formats and m.group(1) not in opts.formats):
            lists.setdefault(m.group(1), list_path)

    built = 0
    failed = []
    for fmt, list_path in sorted(lists.items()):
        rankings = None
        for suffix in (".json", ".json.gz"):
            candidate = os.path.join(opts.src, "team-rankings-%s%s" % (fmt, suffix))
            if os.path.exists(candidate):
                rankings = candidate
                break
        out_path = os.path.join(out, db_filename(fmt))
        started = time.time()
        try:
            replay_count, team_count = build(list_path, rankings, out_path)
        except Exception as e:
            # One bad list costs its own format a database, not every format
            # after it. The site reads the JSON for a format without one.
            print("%-40s FAILED: %s: %s" % (db_filename(fmt), type(e).__name__, e),
                  file=sys.stderr)
            failed.append(fmt)
            continue
        print("%-40s %7d replays %6d teams %7.1f MB  %5.1fs" % (
            db_filename(fmt), replay_count, team_count,
            os.path.getsize(out_path) / 1e6, time.time() - started))
        built += 1
    if failed:
        sys.exit("no database for: " + ", ".join(failed))
    if not built:
        print("no search-replays-list-*.json in %s" % opts.src)
