# Cal Tracker

An AI agent that takes a food name (English, Hinglish, or regional) and returns
structured nutrition data: calories, protein, carbs, fat, fiber, sugar, and sodium.

**Status:** V1 complete. See [Roadmap](#roadmap).

## How it works

```
user input
    |
    v
Food gate (LLM)            Is this a food? Normalizes "vada paav" -> "Vada Pav".
    |                      Non-food input stops here, before any search.
    v
Research agent (LLM+tool)  Always searches the web. Tavily first, DuckDuckGo as
    |                      fallback on errors or empty results.
    v
Structuring (LLM)          Converts the findings into a validated Pydantic schema.
    |                      Retried once, with the error fed back, if validation fails.
    v
Output                     Table, or JSON with --json
```

- The agent must search on every lookup. The code checks the message history
  and retries once if the model skipped the tool.
- Output is never free text. Every result passes Pydantic validation:
  range checks, macro-versus-calorie consistency, and automatic confidence rules.
- Every failure becomes a friendly message with a stable error code. Nothing
  shows a raw traceback unless you ask with `--debug`.

## Setup

Requires Python 3.10 or newer, an OpenAI API key, and optionally a Tavily key.

```powershell
git clone https://github.com/<your-username>/cal-tracker.git
cd cal-tracker
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

On macOS or Linux, activate with `source venv/bin/activate` and copy with `cp .env.example .env`.

Open `.env` and fill in `OPENAI_API_KEY`. Add `TAVILY_API_KEY` for better search
results. Without it, the app uses DuckDuckGo only. Do not use quotes around values.

## Usage

```powershell
python main.py "vada paav"          # one lookup, table output (quotes optional)
python main.py "vada paav" --json   # JSON output
python main.py "dalcha" --debug     # show search activity and error details
python main.py                      # interactive mode; type exit to quit
```

### Sample output

<!-- Paste the real output of: python main.py banana -->

### JSON output

Every result uses the same envelope, on success and on failure:

```json
{
  "status": "ok",
  "error_code": null,
  "message": "Nutrition facts for Banana.",
  "data": { "food": "...", "serving_size": "...", "calories": 0, "...": "..." }
}
```

`status` is `ok`, `not_food`, or `error`. `data` is `null` unless `status` is `ok`.

### Error codes

| Code | Meaning |
|---|---|
| `NOT_FOOD` | The input isn't a food |
| `NO_RESULTS` | Searches found nothing usable |
| `SEARCH_UNAVAILABLE` | Every search provider failed |
| `NO_SEARCH` | The agent didn't search, even after a reminder |
| `AGENT_STUCK` | The agent exceeded its step limit |
| `LLM_AUTH` | OpenAI rejected the key, permission, or model name |
| `LLM_BAD_REQUEST` | OpenAI rejected the request, e.g. a model that doesn't support the features used |
| `LLM_UNAVAILABLE` | Rate limit, no credits, or a connection problem |
| `BAD_MODEL_OUTPUT` | The AI's output failed validation, even after a retry |
| `INTERNAL_ERROR` | A bug; run with `--debug` |

Exit codes: `0` success, `1` not a food or lookup failed, `2` configuration or usage error.

## Output fields

`food`, `serving_size`, `serving_grams`, `calories`, `protein_g`, `carbs_g`, `fat_g`,
`fiber_g`, `sugar_g`, `sodium_mg`, `sources`, `confidence` (high, medium, low),
`is_estimate`, `assumptions`.

Fiber, sugar, and sodium are never estimated. If no source states them, they are `null`.
Notes starting with `[Auto-check]` in `assumptions` were added by code validation,
not by the AI.

## Project layout

```
main.py              CLI entry point
app/
  config.py          settings loaded from .env
  llm.py             LLM factory (provider switch)
  schemas.py         FoodCheck and NutritionInfo, with validation rules
  prompts.py         gate, research, and structuring prompts
  tools.py           search tool: Tavily, DuckDuckGo fallback, failover
  gate.py            food-or-not check
  agent.py           research agent and structuring stage
  pipeline.py        gate -> agent -> structuring, error mapping
  formatter.py       table and JSON rendering
  errors.py          custom exceptions
```
## Known limitations (V1)

- **Source choice can be wrong for regional or ambiguous names.** The agent
  summarizes what the search returns faithfully, but the top results lean
  toward calorie-tracker sites. A plain "haleem" can come back as the
  vegetarian version, and "chai" can match a coffee-chain drink. The chosen
  variant is stated in `assumptions`. Planned for V2 (multi-source cross-check).
- **Confidence is conservative.** A result built from fewer than two distinct
  websites is capped at `medium`, and in practice most results land there.
  V2's cross-check is meant to make confidence meaningful.
- **No quantity handling.** "2 plates of biryani" returns the numbers for one
  serving under the name "Biryani". Planned for V2.
- **No caching.** Every lookup runs a full search and takes about 10 seconds.
  Planned for V2 and V3.
- **One model tested.** Only `gpt-4.1-mini` has been tested. Reasoning models
  such as the gpt-5 family reject tool calls on the Chat Completions endpoint
  and are not supported yet. OpenAI is the only provider so far.
- **The fallback search is weaker.** DuckDuckGo returns shorter snippets than
  Tavily, so results are more often incomplete when Tavily is unavailable.
- **No automated tests yet.** V1 was verified manually. Tests start in V2.


## Roadmap

- **V1:** Core agent loop (food check, web search, structured output) - done
- **V2:** Cache, quantity handling, multi-source cross-check, tests
- **V3:** LangGraph workflow with database-first lookup
- **V4:** Diet tracking with a bot or app interface
- **V5:** Recommendations and observability
