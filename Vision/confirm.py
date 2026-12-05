"""Raise one event only when detections persist, then stay quiet for a while."""
from collections import deque


class Confirmer:
    def __init__(self, window=15, needed=10, cooldown_s=120):
        self.hits, self.needed, self.cooldown_s, self.last = deque(maxlen=window), needed, cooldown_s, None

    def update(self, detected, now):
        self.hits.append(bool(detected))
        if sum(self.hits) < self.needed or (self.last is not None and now - self.last < self.cooldown_s):
            return False
        self.last = now
        self.hits.clear()
        return True
