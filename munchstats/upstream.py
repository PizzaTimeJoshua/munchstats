"""Asking other sites for newer data without letting a slow one slow this one.

The site keeps copies of files that others publish: the replay, Limitless,
Champions and teams data on GitHub, and Smogon's older months. A source that is
down costs little, because the request fails at once. One that accepts the
request and then says nothing holds whoever asked until the timeout, and with 8
threads it took only 8 such visitors to stop every page, including the ones
that need nothing from that source.

refresh() is how a page asks for a newer copy:

- The work runs in its own thread, once at a time for each thing, however many
  visitors want it. It finishes and is kept even if they stop waiting.
- A page waits WAIT_WITH_COPY seconds at most when it has an older copy to show,
  and WAIT_WITHOUT_COPY when it has nothing. That is for the whole page, not for
  each file it needs. Heroku gives up on a request at 30 seconds.
- Past the first second, only MAX_WAITING visitors wait at once, so the other
  threads stay free for everyone else.
- A failure is remembered for RETRY_AFTER seconds instead of being tried again
  by the next visitor. If the source was slow to fail, nothing else is asked of
  it in that time either, and then one request goes first to see if it is back.
- A page that had to do without something it has no copy of can tell: missed().
  "There is none" and "it has not come" look the same otherwise.

Outside a page view (the warm-up threads, the publishing scripts) nobody is
waiting for a page, so the work simply runs in the caller's thread, every time
it is asked for.
"""

import logging
import threading
import time

WAIT_WITH_COPY = 3
WAIT_WITHOUT_COPY = 15
FREE_WAIT = 1
MAX_WAITING = 4
RETRY_AFTER = 120
SLOW_FAILURE = 4  # seconds after which a failure counts as the source being slow

GITHUB = "GitHub"
SMOGON = "Smogon"
# Refreshes running at once for each source. Smogon's are the heavy ones: one
# month of a big format is 30 MB of text and more once parsed, and the dyno has
# 512 MB, so no more than two of those at a time.
MAX_RUNNING = {GITHUB: 4, SMOGON: 2}

log = logging.getLogger(__name__)

_lock = threading.Lock()
_jobs = {}     # key -> the _Job running for it
_retry_at = {}  # key, or source, that failed -> when it may be asked again
_running = {source: threading.BoundedSemaphore(n) for source, n in MAX_RUNNING.items()}
_waiting = threading.BoundedSemaphore(MAX_WAITING)
_visit = threading.local()


class _Job:
    __slots__ = ("answered", "done", "started")

    def __init__(self):
        self.answered = False
        self.done = threading.Event()
        self.started = time.monotonic()


def begin_visit():
    """This thread is now answering a visitor. app.py calls it per request."""
    _visit.active = True
    _visit.waited = 0.0
    _visit.missed = False


def end_visit():
    _visit.active = False


def missed():
    """Whether this page went without something there is no copy of, because its
    source did not answer, or not in time. Asking again soon can bring it."""
    return getattr(_visit, "missed", False)


def refresh(key, work, have_copy, source=GITHUB):
    """Run work(), which fetches and stores one thing, and wait for it as long
    as the rules above allow. Returns False if it is still running.

    work() returns True if the source gave an answer, including "there is no
    such file", and False (or raises) if it did not. Read the stored copy
    afterwards: it is the new one or still the old one."""
    visiting = getattr(_visit, "active", False)
    now = time.monotonic()
    with _lock:
        job = _jobs.get(key)
        started = job is None
        if started:
            if visiting and not _may_ask(key, source, now):
                _visit.missed = _visit.missed or not have_copy
                return True
            job = _jobs[key] = _Job()
    if not visiting:
        if started:
            _run(key, work, source, job)
        else:
            job.done.wait()
        return True
    if started:
        threading.Thread(
            target=_run_in_turn, args=(key, work, source, job), daemon=True
        ).start()
    _wait(job, WAIT_WITH_COPY if have_copy else WAIT_WITHOUT_COPY)
    finished = job.done.is_set()
    if not have_copy and not (finished and job.answered):
        _visit.missed = True
    return finished


def _may_ask(key, source, now):
    """Whether enough time has passed since the last failure. Call with the
    lock held."""
    if _retry_at.get(key, 0) > now or _retry_at.get(source, 0) > now:
        return False
    if source in _retry_at:
        # It was slow last time. This request finds out if it is back, and
        # until then the others keep to their copies.
        _retry_at[source] = now + RETRY_AFTER
    return True


def _wait(job, limit):
    """Wait for the job, counting from when it started and against the time
    this page has already spent waiting."""
    def wait(seconds):
        begun = time.monotonic()
        job.done.wait(max(0, min(
            seconds, limit - _visit.waited, job.started + limit - begun)))
        _visit.waited += time.monotonic() - begun

    wait(job.started + FREE_WAIT - time.monotonic())
    if not job.done.is_set() and _waiting.acquire(blocking=False):
        try:
            wait(limit)
        finally:
            _waiting.release()


def _run_in_turn(key, work, source, job):
    with _running[source]:
        _run(key, work, source, job)


def _run(key, work, source, job):
    begun = time.monotonic()
    answered, error = False, None
    try:
        answered = bool(work())
    except Exception as e:
        error = e
    finally:
        job.answered = answered
        now = time.monotonic()
        slow = not answered and now - begun >= SLOW_FAILURE
        with _lock:
            _jobs.pop(key, None)
            if answered:
                _retry_at.pop(key, None)
                _retry_at.pop(source, None)
            else:
                # Old failures would pile up, one for each thing ever missed.
                for old in [k for k, at in _retry_at.items() if at <= now and k not in MAX_RUNNING]:
                    del _retry_at[old]
                _retry_at[key] = now + RETRY_AFTER
                if slow:
                    _retry_at[source] = now + RETRY_AFTER
        job.done.set()
    if not answered:
        log.warning("no answer from %s for %s after %.1fs%s, using the copy we have",
                    source, key, now - begun, ": %s" % error if error else "")
