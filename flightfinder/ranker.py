from __future__ import annotations

from typing import List

from .models import FlightOffer


def rank_offers(offers: List[FlightOffer]) -> List[FlightOffer]:
    return sorted(
        offers,
        key=lambda o: (o.total_price, o.stops, o.duration_minutes),
    )
