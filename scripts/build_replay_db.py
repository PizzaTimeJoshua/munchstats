"""Build each format's replay search database (munchstats/replay_db.py) from
the search-replays-list and team-rankings JSONs in --src.

    python scripts/build_replay_db.py --src site-data/stats/replays

The update-replay-stats workflow runs it after each scrape; see replay_db for
what the databases hold and how the site reads them.
"""
import os
import sys

# Run as a file (python scripts/...): put the repo root, not scripts/, first
# on the path, so the munchstats package imports.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from munchstats import replay_db  # noqa: E402

if __name__ == "__main__":
    replay_db.main()
