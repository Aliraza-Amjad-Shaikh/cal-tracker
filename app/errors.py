"""Custom exceptions for Cal Tracker.

Stages raise these. pipeline.py maps them to friendly messages.
"""


class ConfigError(Exception):
    """Raised when configuration is missing or invalid."""


class SearchError(Exception):
    """Raised when a search provider fails (bad key, quota, network, timeout)."""


class NoSearchPerformedError(Exception):
    """The agent answered without calling the search tool, even after a retry."""


class NoResultsError(Exception):
    """Every search the agent ran came back empty (NO_RESULTS)."""