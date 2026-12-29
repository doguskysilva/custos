from collections import OrderedDict
from uuid import UUID


class SeenEvents:
    """The most recent event ids, up to a limit. Kept in memory only."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._ids: OrderedDict[UUID, None] = OrderedDict()

    def add(self, event_id: UUID) -> bool:
        """Remember the id. Return False if it was already seen."""
        if event_id in self._ids:
            return False
        self._ids[event_id] = None
        if len(self._ids) > self._limit:
            self._ids.popitem(last=False)
        return True
