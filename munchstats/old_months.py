"""Smogon's older files, brought to the shape of today's.

Smogon keeps every month since November 2014 and has changed what it writes
twice. Read like a file of today, an older one gives wrong numbers:

- Until July 2015 a file does not say how much each Pokemon was used. The text
  report beside it does.
- Until March 2021 "Teammates" is not how often two Pokemon were on a team
  together, but how much more often than by chance:

      times together - (my teams x the other's usage)

  so it can be negative, and the highest are not the most common partners.
  Adding the second part back gives the times together, as files have it since.
"""

import gzip
import re

USAGE_SINCE = "2015-08"
TIMES_TOGETHER_SINCE = "2021-04"

# Old files list every Pokemon, including those never together, which come out
# a hair from 0 because usage is rounded. Below this share is never.
NEVER = 5e-6

_REPORT_ROW = re.compile(r"^ ?\| *\d+ *\| *(.+?) *\| *([\d.]+)% *\|", re.M)


def modernize(found, month, read_report):
    """Change one of Smogon's files, already parsed, to today's shape.

    read_report() is asked for the text report of the same format and rating
    only if it is needed, and returns its bytes, or None if there is none."""
    species = found["data"]
    if month < USAGE_SINCE:
        usage = report_usage(read_report())
        for name, entry in species.items():
            entry["usage"] = usage.get(name, 0)
    if month < TIMES_TOGETHER_SINCE:
        for entry in species.values():
            teams = sum(entry["Abilities"].values())
            together = {
                mate: more + teams * (species.get(mate, {}).get("usage") or 0)
                for mate, more in entry["Teammates"].items()
            }
            entry["Teammates"] = {
                mate: times for mate, times in together.items() if times > teams * NEVER
            }
    return found


def report_usage(report):
    """{Pokemon: share of teams, 0 to 1} from one of Smogon's text reports."""
    if report is None:
        raise ValueError("no text report to read the usage from")
    if report[:2] == b"\x1f\x8b":
        report = gzip.decompress(report)
    usage = {
        name: float(percent) / 100
        for name, percent in _REPORT_ROW.findall(report.decode("utf-8"))
    }
    if not usage:
        raise ValueError("no Pokemon in the text report")
    return usage
