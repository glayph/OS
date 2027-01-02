"""Coalescing background worker used by the Meow OS shell.

Jobs with the same key replace stale pending work. A single persistent daemon
thread waits on a Condition so repeated submits never churn OS threads.
"""
from __future__ import annotations

import sys
import threading


class Worker:
    def __init__(self, on_error=None):
        self.jobs = {}
        self.lock = threading.Lock()
        self._cond = threading.Condition(self.lock)
        self.busy = False
        self._thread = None
        self.on_error = on_error

    def submit(self, name, job):
        with self._cond:
            self.jobs.pop(name, None)
            self.jobs[name] = job
            self.busy = True
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._loop, daemon=True)
                self._thread.start()
            self._cond.notify()

    def _run_job(self, job):
        try:
            job()
        except Exception as error:
            if self.on_error is not None:
                self.on_error(error)
            else:
                print('meowos-dock:', error, file=sys.stderr)

    def _loop(self):
        while True:
            with self._cond:
                while not self.jobs:
                    self.busy = False
                    self._cond.wait()
                job = self.jobs.pop(next(iter(self.jobs)))
            self._run_job(job)

    def drain(self):
        while True:
            with self._cond:
                if not self.jobs:
                    self.busy = False
                    return
                job = self.jobs.pop(next(iter(self.jobs)))
            self._run_job(job)
