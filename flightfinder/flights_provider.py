from __future__ import annotations

from datetime import date
import re
from typing import Dict, List, Optional, Tuple

from .amadeus_client import AmadeusClient
from .iata import resolve_iata
from .models import FlightConstraints, FlightOffer, RuntimeConfig


AIRLINES = ["OA", "SE", "NR"]


def _price_seed(dep_date: date, origin: str, destination: str) -> int:
    return (
        dep_date.toordinal()
        + sum(ord(c) for c in origin.upper())
        + sum(ord(c) for c in destination.upper())
    )


def search_flights_provider(
    origin: str,
    destination: str,
    departure_date: date,
    constraints: FlightConstraints,
    runtime: RuntimeConfig,
) -> List[FlightOffer]:
    """Provider selection for flight search."""
    cache_key = (
        runtime.provider,
        origin,
        destination,
        departure_date.isoformat(),
        constraints.cabin,
        constraints.max_stops,
        constraints.currency,
        runtime.adults,
    )
    cached = _SEARCH_CACHE.get(cache_key)
    if cached is not None:
        return cached
    if runtime.provider == "amadeus":
        offers = _search_amadeus(origin, destination, departure_date, constraints, runtime)
    else:
        offers = _search_stub(origin, destination, departure_date, constraints)
    _SEARCH_CACHE[cache_key] = offers
    return offers


_SEARCH_CACHE: Dict[Tuple[object, ...], List[FlightOffer]] = {}
_AMADEUS_CLIENTS: Dict[Tuple[str, str, str], AmadeusClient] = {}


def _search_stub(
    origin: str,
    destination: str,
    departure_date: date,
    constraints: FlightConstraints,
) -> List[FlightOffer]:
    seed = _price_seed(departure_date, origin, destination)
    base = 200 + (seed % 150)
    offers: List[FlightOffer] = []
    for i in range(3):
        price = base + i * 35 + constraints.max_stops * 20
        duration = 420 + i * 45 + constraints.max_stops * 30
        stops = min(constraints.max_stops, i)
        offers.append(
            FlightOffer(
                total_price=float(price),
                currency=constraints.currency,
                airline=AIRLINES[i % len(AIRLINES)],
                depart_time=f"{departure_date.isoformat()}T08:0{i}Z",
                arrive_time=f"{departure_date.isoformat()}T15:3{i}Z",
                duration_minutes=duration,
                stops=stops,
                booking_url=None,
            )
        )
    return offers


def _search_amadeus(
    origin: str,
    destination: str,
    departure_date: date,
    constraints: FlightConstraints,
    runtime: RuntimeConfig,
) -> List[FlightOffer]:
    if not runtime.amadeus_client_id or not runtime.amadeus_client_secret:
        raise ValueError("Amadeus credentials are required.")
    base_url = runtime.amadeus_base_url or "https://test.api.amadeus.com"
    client_key = (runtime.amadeus_client_id, runtime.amadeus_client_secret, base_url)
    client = _AMADEUS_CLIENTS.get(client_key)
    if client is None:
        client = AmadeusClient(
            runtime.amadeus_client_id,
            runtime.amadeus_client_secret,
            base_url=base_url,
        )
        _AMADEUS_CLIENTS[client_key] = client
    origin_code = resolve_iata(origin, provider="amadeus", client=client)
    destination_code = resolve_iata(destination, provider="amadeus", client=client)
    data = client.search_flight_offers(
        origin_iata=origin_code,
        destination_iata=destination_code,
        departure_date=departure_date.isoformat(),
        adults=runtime.adults,
        cabin=constraints.cabin,
        max_stops=constraints.max_stops,
        currency=constraints.currency,
    )
    return _parse_amadeus_offers(data)


def _parse_duration_minutes(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", value)
    if not match:
        return None
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    return hours * 60 + minutes


def _parse_amadeus_offers(payload: Dict[str, object]) -> List[FlightOffer]:
    offers: List[FlightOffer] = []
    data = payload.get("data", [])
    if not isinstance(data, list):
        return offers
    for offer in data:
        if not isinstance(offer, dict):
            continue
        price_info = offer.get("price", {})
        itineraries = offer.get("itineraries", [])
        validating = offer.get("validatingAirlineCodes", [])
        if not price_info or not itineraries or not validating:
            continue
        total = price_info.get("grandTotal")
        currency = price_info.get("currency")
        if total is None or currency is None:
            continue
        first_itin = itineraries[0] if itineraries else None
        if not isinstance(first_itin, dict):
            continue
        segments = first_itin.get("segments", [])
        if not segments:
            continue
        first_seg = segments[0] if segments else None
        last_seg = segments[-1] if segments else None
        if not isinstance(first_seg, dict) or not isinstance(last_seg, dict):
            continue
        depart = (first_seg.get("departure") or {}).get("at")
        arrive = (last_seg.get("arrival") or {}).get("at")
        if not depart or not arrive:
            continue
        duration = _parse_duration_minutes(first_itin.get("duration"))
        if duration is None:
            continue
        stops = max(len(segments) - 1, 0)
        airline = str(validating[0])
        offers.append(
            FlightOffer(
                total_price=float(total),
                currency=str(currency),
                airline=airline,
                depart_time=str(depart),
                arrive_time=str(arrive),
                duration_minutes=duration,
                stops=stops,
                booking_url=None,
            )
        )
    return offers
