"""Custom exceptions for Cal Tracker.

Step 7 adds the rest of the pipeline exceptions and maps each one
to a friendly CLI message.
"""


class SearchError(Exception):
    """Raised when a search provider fails (bad key, quota, network, timeout)."""

class NoSearchPerformedError(Exception):
    """The agent answered without calling the search tool, even after a retry."""


class NoResultsError(Exception):
    """Every search the agent ran came back empty (NO_RESULTS)."""