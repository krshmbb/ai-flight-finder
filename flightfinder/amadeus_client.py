from __future__ import annotations

import time
from typing import Any, Dict, Optional

import httpx


class AmadeusClient:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        base_url: str = "https://test.api.amadeus.com",
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._base_url = base_url.rstrip("/")
        self._http = http_client or httpx.Client(timeout=15.0)
        self._token: Optional[str] = None
        self._token_expiry: float = 0.0

    def _token_header(self) -> Dict[str, str]:
        token = self._get_token()
        return {"Authorization": f"Bearer {token}"}

    def _get_token(self) -> str:
        now = time.time()
        if self._token and now < self._token_expiry - 30:
            return self._token
        resp = self._http.post(
            f"{self._base_url}/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = str(data.get("access_token", ""))
        expires_in = float(data.get("expires_in", 0))
        self._token_expiry = now + expires_in
        return self._token

    def search_flight_offers(
        self,
        origin_iata: str,
        destination_iata: str,
        departure_date: str,
        adults: int,
        cabin: str,
        max_stops: int,
        currency: str,
    ) -> Dict[str, Any]:
        travel_class = {
            "economy": "ECONOMY",
            "premium": "PREMIUM_ECONOMY",
            "business": "BUSINESS",
            "first": "FIRST",
        }.get(cabin, "ECONOMY")
        params = {
            "originLocationCode": origin_iata,
            "destinationLocationCode": destination_iata,
            "departureDate": departure_date,
            "adults": adults,
            "travelClass": travel_class,
            "maxNumberOfStops": max_stops,
            "currencyCode": currency,
        }
        resp = self._http.get(
            f"{self._base_url}/v2/shopping/flight-offers",
            params=params,
            headers=self._token_header(),
        )
        resp.raise_for_status()
        return resp.json()

    def search_locations(self, keyword: str) -> Dict[str, Any]:
        params = {
            "keyword": keyword,
            "subType": "CITY,AIRPORT",
        }
        resp = self._http.get(
            f"{self._base_url}/v1/reference-data/locations",
            params=params,
            headers=self._token_header(),
        )
        resp.raise_for_status()
        return resp.json()
