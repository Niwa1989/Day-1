"""Session timing independent of the graphical interface."""
from enum import Enum
import math
import time


class State(Enum):
    READY = "ready"
    RUNNING = "running"
    FINISHED = "finished"


class Session:
    def __init__(self, duration, clock=time.monotonic):
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Длительность должна быть положительной")
        self.duration = duration
        self.clock = clock
        self.state = State.READY
        self.started_at = None
        self.finished_elapsed = None

    def start(self):
        if self.state is State.READY:
            self.started_at = self.clock()
            self.state = State.RUNNING

    @property
    def elapsed(self):
        if self.state is State.READY:
            return 0.0
        if self.state is State.FINISHED:
            return self.finished_elapsed
        return min(self.duration, max(0.0, self.clock() - self.started_at))

    @property
    def remaining(self):
        return max(0.0, self.duration - self.elapsed)

    def finish(self):
        if self.state is State.RUNNING:
            self.finished_elapsed = self.elapsed
            self.state = State.FINISHED

