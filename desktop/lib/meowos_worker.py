"""Coalescing background worker used by the Meow OS shell.

Jobs with the same key replace stale pending work. The empty-queue check and
`busy = False` transition are atomic, so a submitter can never leave a job
stranded between worker shutdown and a new worker start.
"""
from __future__ import annotations

import sys
import threading


class Worker:
    def __init__(self, on_error=None):
        self.jobs = {}
        self.lock = threading.Lock()
        self.busy = False
        self.on_error = on_error

    def submit(self, name, job):
        with self.lock:
            self.jobs.pop(name, None)
            self.jobs[name] = job
            if self.busy:
                return
            self.busy = True
        threading.Thread(target=self.drain, daemon=True).start()

    def drain(self):
        while True:
            with self.lock:
                if not self.jobs:
                    self.busy = False
                    return
                job = self.jobs.pop(next(iter(self.jobs)))
            try:
                job()
            except Exception as error:
                if self.on_error is not None:
                    self.on_error(error)
                else:
                    print('meowos-dock:', error, file=sys.stderr)
