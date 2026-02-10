from __future__ import annotations

from typing import Any, Dict

from flightfinder.amadeus_client import AmadeusClient
from flightfinder.flights_provider import _parse_amadeus_offers
from flightfinder.iata import resolve_iata


class FakeClient:
    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload

    def search_locations(self, keyword: str) -> Dict[str, Any]:
        _ = keyword
        return self.payload


def test_iata_passthrough():
    assert resolve_iata("NYC", provider="stub") == "NYC"
    assert resolve_iata("jfk", provider="stub") == "JFK"


def test_iata_resolves_city_with_amadeus():
    client = FakeClient({"data": [{"iataCode": "LON"}]})
    assert resolve_iata("London", provider="amadeus", client=client) == "LON"


def test_iata_resolves_city_with_http_client():
    class FakeHTTP:
        def __init__(self):
            self.token_calls = 0
            self.location_calls = 0

        def post(self, url: str, data: Dict[str, Any]):
            self.token_calls += 1
            assert url.endswith("/v1/security/oauth2/token")
            return _FakeResponse({"access_token": "tok", "expires_in": 3600})

        def get(self, url: str, params: Dict[str, Any], headers: Dict[str, Any]):
            self.location_calls += 1
            assert url.endswith("/v1/reference-data/locations")
            assert headers["Authorization"] == "Bearer tok"
            return _FakeResponse({"data": [{"iataCode": "NYC"}]})

    class _FakeResponse:
        def __init__(self, payload: Dict[str, Any]):
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> Dict[str, Any]:
            return self._payload

    http = FakeHTTP()
    client = AmadeusClient("id", "secret", http_client=http)
    assert resolve_iata("New York", provider="amadeus", client=client) == "NYC"
    assert http.token_calls == 1
    assert http.location_calls == 1


def test_parse_amadeus_offers():
    payload = {
        "data": [
            {
                "price": {"grandTotal": "123.45", "currency": "USD"},
                "validatingAirlineCodes": ["AA"],
                "itineraries": [
                    {
                        "duration": "PT7H15M",
                        "segments": [
                            {
                                "departure": {"at": "2026-03-01T08:00:00"},
                                "arrival": {"at": "2026-03-01T11:00:00"},
                            },
                            {
                                "departure": {"at": "2026-03-01T12:00:00"},
                                "arrival": {"at": "2026-03-01T15:15:00"},
                            },
                        ],
                    }
                ],
            }
        ]
    }
    offers = _parse_amadeus_offers(payload)
    assert len(offers) == 1
    offer = offers[0]
    assert offer.total_price == 123.45
    assert offer.currency == "USD"
    assert offer.airline == "AA"
    assert offer.duration_minutes == 435
    assert offer.stops == 1
