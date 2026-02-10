# FlightFinder

Minimal, clean FlightFinder CLI skeleton with OpenAI tool-calling and optional Amadeus pricing.

**What it does**
- Parses CLI args
- Samples dates across a window
- Calls a flight search tool (stub or Amadeus)
- Ranks results by price
- Prints placeholder offers

**CLI usage**
```bash
python3 -m flightfinder.main \
  --from NYC \
  --to LON \
  --start 2026-03-01 \
  --end 2026-03-10 \
  --ai-api-key test_key \
  --provider stub
```

**Amadeus provider usage**
```bash
export AMADEUS_CLIENT_ID=\"your_id\"
export AMADEUS_CLIENT_SECRET=\"your_secret\"
python3 -m flightfinder.main \\
  --from \"New York\" \\
  --to London \\
  --start 2026-03-01 \\
  --end 2026-03-10 \\
  --provider amadeus \\
  --ai-api-key test_key
```

**Local setup**
```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .[dev]
```

**Run tests**
```bash
pytest -q
```

**Required args**
- `--from`
- `--to`
- `--start` (YYYY-MM-DD)
- `--end` (YYYY-MM-DD)

**Optional args**
- `--trip` one_way|round_trip (default one_way)
- `--cabin` economy|premium|business|first (default economy)
- `--max-stops` 0|1|2 (default 1)
- `--currency` USD (default USD)
- `--dates-sample` int (default 5)
- `--max-results` int (default 5)
- `--json` (boolean)
- `--debug` (boolean)
- `--ai-api-key` (string)
- `--model` (default gpt-4o-mini)
- `--max-tool-rounds` int (default 3)
- `--provider` stub|amadeus (default stub)
- `--amadeus-client-id` (optional)
- `--amadeus-client-secret` (optional)
- `--adults` int (default 1)

**Key handling behavior**
- API key is required.
- `--ai-api-key` overrides `AI_API_KEY` and `FLIGHTFINDER_AI_API_KEY`.
- The key is never logged or printed.

**Amadeus credentials**
- Required when `--provider amadeus`.
- `--amadeus-client-id` overrides `AMADEUS_CLIENT_ID`.
- `--amadeus-client-secret` overrides `AMADEUS_CLIENT_SECRET`.
- `AMADEUS_BASE_URL` overrides the default test base URL.
- The secrets are never logged or printed.

**Tool contract: `search_flights`**
- Inputs: origin, destination, departure_date, constraints
- Output: list of `FlightOffer`
- The tool can use the stub provider or Amadeus Flight Offers Search.

**Definition of done**
- `python -m flightfinder.main ...` runs end-to-end with stubbed results.
- CLI validates inputs and exits 0 on success.
- JSON output works with `--json`.
- Tests pass with pytest.

**Non-goals**
- No scraping
- No persistence across runs
