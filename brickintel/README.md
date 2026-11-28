# BrickIntel AI v2.4
Standalone student research prototype. No dependencies beyond Python 3.9+ and Ollama. Existing Spring Boot website remains unchanged.

## Start (macOS)
From this folder:

```sh
python3 app.py
# If brickintel-v2 does not already exist: ollama create brickintel-v2 -f Modelfile
```

Manually type `http://127.0.0.1:8766/` into your browser. V1 uses 8765, Spring Boot uses 8080. The already-installed `qwen3:4b-instruct` is reused; if missing run `ollama pull qwen3:4b-instruct`. Keep Ollama running. No extra libraries or API keys are required for local demo functionality. Live BrickLink queries require the existing working Spring Boot backend and its configured credentials.

## What is custom?
- `retrieval.py` implements weighted lexical retrieval from a 10-record local descriptive catalog. This is lexical RAG, not vector search. Metadata is hand-curated, not a verified market database.
- `analytics.py` calculates returns, concentration and variable selling costs deterministically.
- `tools.py` defines allowlisted functions using Ollama tool schemas. The model can select functions; common fee and live-price questions also have a labeled deterministic fallback.
- `market_data.py` connects read-only to `http://127.0.0.1:8080/api/bricklink/price/{setNumber}`. Recognized fields include BrickLink's `avg_price`, `qty_avg_price`, and others. The Java camelCase schema supplied by the user is supported. Historical sales summaries are computed in Python. Direct quote questions use a deterministic formatter after model or fallback tool selection, preventing the LLM from rewriting verified price facts. Unavailable/unrecognized responses are explicit.
- `app.py` orchestrates retrieval, local model calls, tool execution and HTTP endpoints.
- `index.html` displays answers and expandable actual execution evidence, distinguishing automatic retrieval, model-selected tools and backend fallback.

## Demonstration
1. Analyze my portfolio and its biggest concentration risk. Expected demo value $2,100, return 20%, Icons 46.67%.
2. If I sell everything with a 12% fee and $40 shipping, what is my profit? Expected $58 before tax.
3. Compare Titanic and Millennium Falcon using the catalog. The latter is not in the sample portfolio; no price should be invented.
4. Get the live BrickLink price for 10294. Requires Spring Boot; inspect the trace for returned statistics or explicit unavailability.
5. Expand Evidence & tool execution to show the functions actually used.

## Testing
Run `python3 -m unittest -v test_brickintel test_investment_score test_account test_session`. Tests check arithmetic, retrieval, HTTP route parsing, mocked model tool calls, fallback routing and market response parsing. Actual Ollama generation and the live Spring Boot bridge must be tested on your Mac.

## Scope
No model training or fine-tuning. No validated investment ranking algorithm; V2.2 adds an experimental single-set score. Historical transaction summaries are supported when the backend provides sale records. Demo portfolio amounts are illustrative; account mode uses website-reported holdings and values. Do not claim this prototype is embedded in the main website or provides authenticated account access or that its outputs are investment advice. Independent student project, not affiliated with the LEGO Group.

## V2.2 — experimental BrickIntel Investment Score
Ask `Calculate the BrickIntel investment score for Titanic 10294.` or use the new button. The deterministic route retrieves the same Java endpoint, calculates a score and displays exact inputs and contributions in the evidence log. The LLM also has an allowlisted `investment_score` tool for other queries. Explicit score requests are backend-routed, not presented as native model decisions. No AI model rebuild needed.

Three equally scaled 0–100 factors are weighted 40/30/30. Momentum = clamp(50 + 2 × percentage change in median of last five vs preceding five sales). Consistency = clamp(100 − 2 × sample coefficient of variation in percent). Activity = clamp(10 × count of valid transactions in the last 90 UTC calendar days including today). Clamp bounds are 0 and 100. The score is the weighted sum before rounding. Minimum 10 valid dated transactions; missing statistics or unavailable backend produce no score. Future-dated records are excluded. No assumption of comparable currency or condition is made silently; missing metadata makes the score provisional. No validated investment ranking, return forecast, or buy/sell signal. Activity is recorded sample activity only. Five-sale windows do not measure fixed-time returns. The rubric is manually designed and has not been backtested. Do not use it to compare sets with unverified comparable data.

## V2.4 — Sign in with Brick Wallet

1. Start your existing Spring Boot server (port 8080) and Ollama.
2. Stop earlier BrickIntel versions with Control+C. Extract this folder and run `python3 app.py` from it.
3. Manually enter `http://127.0.0.1:8766/` in the browser. Sign in with the same username and password you use on Brick Wallet. No account ID is needed. Click Refresh after adding holdings on Brick Wallet. Sign out / use demo returns to the original sample portfolio.
4. Ask "Analyze my portfolio" or "Calculate the BrickIntel investment score for my largest holding." To query history, ask "Show my portfolio history over 6 months." The latter uses the authenticated backend's reconstructed history of currently held sets, not historical account balances. Supported periods: 1M, 3M, 6M, 12M.

### Architecture verified against GitHub main
- GET /api/csrf (token and headerName); POST /api/session/login (JSON username/password and CSRF header); GET /api/session/me; GET /api/portfolio; POST /api/session/logout (fresh CSRF header). Each browser session has its own in-memory upstream cookie jar, with a local HttpOnly SameSite=Strict session cookie. No passwords persisted or supplied to Ollama. No account-ID override. Session expires after one hour idle; the Java session may expire earlier. Loopback-only; not suitable for public deployment.
- Portfolio DTO uses totalCost, currentValue, and sets. Only allowlisted holding fields enter the AI context; nested user records and password hashes are discarded. Each question retrieves a fresh snapshot. Java's MarketValueRefreshService uses daily cached prices and falls back to saved market values when unavailable, so fresh upstream quotes are not guaranteed. Condition is retained and matching holdings determine default NEW/USED lookup; mixed or unknown condition requires an explicit selection. Java does not return currency in its price guide, so do not assume it.
- No Java repository files changed. Source: https://github.com/iharres/CSCI321_Project (main, frontend/script.js and frontend/main/script.js, SessionAuthController, CsrfController, SecurityConfig, LegoController, Portfolio, LegoSet, MarketValueRefreshService, PortfolioHistoryService, PriceHistoryService, BrickLinkService).
- Tests use a local mock Java server and simulated model responses, not a live PostgreSQL database or live Ollama inference. Confirm against the actual running Java application. If login fails, check whether port 8080 is running the same commit and note the returned HTTP status. Never share credentials or cookies.
- Backend security follow-up: User.java exposes getPassword() and LegoSet exposes getUser(); check whether serialization exposes password hashes and hide them in Java using DTOs or Jackson annotations. BrickIntel does not forward this nested object.
