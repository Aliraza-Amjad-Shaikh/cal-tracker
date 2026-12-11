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

## Roadmap

- **V1:** Core agent loop (food check, web search, structured output) - done
- **V2:** Cache, quantity handling, multi-source cross-check, tests
- **V3:** LangGraph workflow with database-first lookup
- **V4:** Diet tracking with a bot or app interface
- **V5:** Recommendations and observability
