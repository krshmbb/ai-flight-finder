from __future__ import annotations

from typing import Dict, Optional

from .amadeus_client import AmadeusClient

_IATA_CACHE: Dict[str, str] = {}


def _is_iata(value: str) -> bool:
    return len(value) == 3 and value.isalpha()


def resolve_iata(
    value: str,
    provider: str,
    client: Optional[AmadeusClient] = None,
) -> str:
    cleaned = value.strip()
    if _is_iata(cleaned):
        return cleaned.upper()
    if provider == "stub":
        return cleaned

    key = cleaned.lower()
    if key in _IATA_CACHE:
        return _IATA_CACHE[key]
    if client is None:
        raise ValueError("Amadeus client is required for location lookup")
    data = client.search_locations(cleaned)
    items = data.get("data", [])
    if not items:
        raise ValueError(f"Unable to resolve IATA code for '{value}'")
    code = items[0].get("iataCode")
    if not code:
        raise ValueError(f"Unable to resolve IATA code for '{value}'")
    resolved = str(code).upper()
    _IATA_CACHE[key] = resolved
    return resolved
