from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

from .flights_provider import search_flights_provider
from .models import FlightConstraints, FlightOffer, RuntimeConfig

SEARCH_FLIGHTS_TOOL_SCHEMA: Dict[str, Any] = {
    "type": "function",
    "name": "search_flights",
    "description": "Search for flight offers for a single departure date.",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {
            "origin": {"type": "string"},
            "destination": {"type": "string"},
            "departure_date": {
                "type": "string",
                "description": "Date in YYYY-MM-DD format.",
            },
            "constraints": {
                "type": "object",
                "properties": {
                    "trip": {"type": "string"},
                    "cabin": {"type": "string"},
                    "max_stops": {"type": "integer"},
                    "currency": {"type": "string"},
                },
                "required": ["trip", "cabin", "max_stops", "currency"],
                "additionalProperties": False,
            },
        },
        "required": ["origin", "destination", "departure_date", "constraints"],
        "additionalProperties": False,
    },
}


def search_flights(
    origin: str,
    destination: str,
    departure_date: date,
    constraints: FlightConstraints,
    runtime: RuntimeConfig,
    debug: bool = False,
) -> List[FlightOffer]:
    """Tool contract for flight search.

    TODO: Add caching, retry, and provider selection logic.
    """
    _ = debug
    _ = debug
    return search_flights_provider(
        origin,
        destination,
        departure_date,
        constraints,
        runtime=runtime,
    )


def search_flights_tool(
    origin: str,
    destination: str,
    departure_date: str,
    constraints: Dict[str, Any],
    runtime: RuntimeConfig,
    debug: bool = False,
) -> List[Dict[str, Any]]:
    dep_date = date.fromisoformat(departure_date)
    flight_constraints = FlightConstraints(
        trip=str(constraints["trip"]),
        cabin=str(constraints["cabin"]),
        max_stops=int(constraints["max_stops"]),
        currency=str(constraints["currency"]),
    )
    offers = search_flights(
        origin=origin,
        destination=destination,
        departure_date=dep_date,
        constraints=flight_constraints,
        runtime=runtime,
        debug=debug,
    )
    return [offer.to_dict() for offer in offers]


def dispatch_tool(
    name: str,
    arguments: Dict[str, Any],
    runtime: RuntimeConfig,
    debug: bool = False,
) -> Any:
    if name == "search_flights":
        return search_flights_tool(debug=debug, runtime=runtime, **arguments)
    raise ValueError(f"Unknown tool: {name}")
