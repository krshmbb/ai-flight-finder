from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from typing import List

from .agent import run_agent
from .models import AgentResult, FlightConstraints, RuntimeConfig, SearchParams


ENV_API_KEY = "FLIGHTFINDER_AI_API_KEY"
ENV_API_KEY_ALT = "AI_API_KEY"
ENV_AMADEUS_ID = "AMADEUS_CLIENT_ID"
ENV_AMADEUS_SECRET = "AMADEUS_CLIENT_SECRET"
ENV_AMADEUS_BASE_URL = "AMADEUS_BASE_URL"


def _parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Date must be YYYY-MM-DD") from exc


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="flightfinder")
    parser.add_argument("--from", dest="origin", required=True)
    parser.add_argument("--to", dest="destination", required=True)
    parser.add_argument("--start", type=_parse_date, required=True)
    parser.add_argument("--end", type=_parse_date, required=True)
    parser.add_argument(
        "--trip",
        choices=["one_way", "round_trip"],
        default="one_way",
    )
    parser.add_argument(
        "--cabin",
        choices=["economy", "premium", "business", "first"],
        default="economy",
    )
    parser.add_argument("--max-stops", type=int, choices=[0, 1, 2], default=1)
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--dates-sample", type=int, default=5)
    parser.add_argument("--max-results", type=int, default=5)
    parser.add_argument("--adults", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--ai-api-key", dest="ai_api_key")
    parser.add_argument("--model", default="gpt-4o-mini")
    parser.add_argument("--max-tool-rounds", type=int, default=3)
    parser.add_argument("--provider", choices=["stub", "amadeus"], default="stub")
    parser.add_argument("--amadeus-client-id")
    parser.add_argument("--amadeus-client-secret")
    return parser


def _validate(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.start > args.end:
        parser.error("start date must be on or before end date")
    if args.dates_sample < 1:
        parser.error("dates-sample must be >= 1")
    if args.max_results < 1:
        parser.error("max-results must be >= 1")
    if args.max_tool_rounds < 1:
        parser.error("max-tool-rounds must be >= 1")
    if args.adults < 1:
        parser.error("adults must be >= 1")


def _format_table(result: AgentResult) -> str:
    lines: List[str] = [result.explanation, ""]
    header = f"{'PRICE':>8}  {'AIR':<3}  {'DEPART':<16}  {'ARRIVE':<16}  {'DUR':>4}  {'STOPS':>5}"
    lines.append(header)
    for o in result.offers:
        lines.append(
            f"{o.total_price:>8.2f}  {o.airline:<3}  {o.depart_time:<16}  {o.arrive_time:<16}  {o.duration_minutes:>4}  {o.stops:>5}"
        )
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    _validate(parser, args)

    ai_api_key = args.ai_api_key or os.getenv(ENV_API_KEY_ALT) or os.getenv(ENV_API_KEY)
    if not ai_api_key:
        parser.error(
            f"AI API key is required. Provide --ai-api-key or set {ENV_API_KEY_ALT}/{ENV_API_KEY}."
        )

    constraints = FlightConstraints(
        trip=args.trip,
        cabin=args.cabin,
        max_stops=args.max_stops,
        currency=args.currency,
    )
    params = SearchParams(
        origin=args.origin,
        destination=args.destination,
        start_date=args.start,
        end_date=args.end,
        constraints=constraints,
        dates_sample=args.dates_sample,
        max_results=args.max_results,
        adults=args.adults,
    )
    amadeus_client_id = args.amadeus_client_id or os.getenv(ENV_AMADEUS_ID)
    amadeus_client_secret = args.amadeus_client_secret or os.getenv(ENV_AMADEUS_SECRET)
    if args.provider == "amadeus" and (not amadeus_client_id or not amadeus_client_secret):
        parser.error(
            "Amadeus credentials are required. Provide --amadeus-client-id/--amadeus-client-secret "
            f"or set {ENV_AMADEUS_ID}/{ENV_AMADEUS_SECRET}."
        )
    runtime = RuntimeConfig(
        provider=args.provider,
        amadeus_client_id=amadeus_client_id,
        amadeus_client_secret=amadeus_client_secret,
        amadeus_base_url=os.getenv(ENV_AMADEUS_BASE_URL),
        model=args.model,
        max_tool_rounds=args.max_tool_rounds,
        adults=args.adults,
    )

    try:
        result = run_agent(params, runtime=runtime, ai_api_key=ai_api_key, debug=args.debug)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(_format_table(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
