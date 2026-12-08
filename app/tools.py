"""Search tools for Cal Tracker.

Layers:
  tavily_search()    - provider: calls Tavily, returns a list of SearchResult
  format_results()   - turns results into compact text for the LLM
  search_nutrition   - the @tool the agent calls

Step 4 adds a second provider (DuckDuckGo) and failover between them.
"""

import logging
from dataclasses import dataclass

from ddgs import DDGS

from langchain_core.tools import tool
from tavily import TavilyClient

from app.config import get_settings
from app.errors import SearchError

logger = logging.getLogger(__name__)

# --- Search tuning knobs ----------------------------------------------------
MAX_RESULTS = 5
SNIPPET_CHARS = 800
SEARCH_DEPTH = "basic"
QUERY_TEMPLATE = "{food} nutrition facts calories protein carbs fat per serving"
NO_RESULTS = "NO_RESULTS"


@dataclass(frozen=True)
class SearchResult:
    """One search hit in a provider-independent shape."""

    title: str
    url: str
    content: str


def _trim(text: str, limit: int) -> str:
    """Cut text to at most `limit` characters, ending on a word boundary."""
    text = " ".join(text.split())  # collapse newlines and repeated spaces
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "…"


def tavily_search(query: str) -> list[SearchResult]:
    """Search Tavily. Raises SearchError on any provider failure."""
    api_key = get_settings().tavily_api_key
    if api_key is None:
        raise SearchError("Tavily API key is not configured.")

    try:
        client = TavilyClient(api_key=api_key)
        response = client.search(
            query=query,
            search_depth=SEARCH_DEPTH,
            max_results=MAX_RESULTS,
        )
    except Exception as exc:  # provider boundary: wrap whatever went wrong
        raise SearchError(f"Tavily search failed: {exc}") from exc

    results = []
    for item in response.get("results", []):
        content = (item.get("content") or "").strip()
        url = (item.get("url") or "").strip()
        if not content or not url:
            continue
        results.append(
            SearchResult(
                title=(item.get("title") or "").strip(),
                url=url,
                content=_trim(content, SNIPPET_CHARS),
            )
        )
    return results

def ddgs_search(query: str) -> list[SearchResult]:
    """Search DuckDuckGo (no API key needed). Raises SearchError on failure."""
    try:
        hits = DDGS().text(query, max_results=MAX_RESULTS)
    except Exception as exc:  # provider boundary: wrap whatever went wrong
        # ddgs signals "nothing found" with an exception; treat it as empty.
        if "no results" in str(exc).lower():
            return []
        raise SearchError(f"DuckDuckGo search failed: {exc}") from exc

    results = []
    for item in hits or []:
        content = (item.get("body") or "").strip()
        url = (item.get("href") or "").strip()
        if not content or not url:
            continue
        results.append(
            SearchResult(
                title=(item.get("title") or "").strip(),
                url=url,
                content=_trim(content, SNIPPET_CHARS),
            )
        )
    return results

def format_results(results: list[SearchResult]) -> str:
    """Format results as numbered, URL-labelled blocks for the LLM."""
    blocks = [
        f"[{i}] {r.title}\nURL: {r.url}\n{r.content}"
        for i, r in enumerate(results, start=1)
    ]
    return "\n\n".join(blocks)


@tool
def search_nutrition(food_name: str) -> str:
    """Search the web for the nutrition facts (calories, protein, carbs, fat,
    fiber, sugar, sodium) of a food or dish.

    Input: the name of the food only, e.g. 'chicken biryani'.
    Returns numbered search results, each with a URL and a text snippet.
    Returns 'NO_RESULTS' if nothing useful was found.
    """
    food = food_name.strip()
    if not food:
        return NO_RESULTS

    results = tavily_search(QUERY_TEMPLATE.format(food=food))
    if not results:
        return NO_RESULTS
    return format_results(results)