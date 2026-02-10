from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date
from typing import Optional, List


@dataclass(frozen=True)
class FlightConstraints:
    trip: str
    cabin: str
    max_stops: int
    currency: str


@dataclass(frozen=True)
class RuntimeConfig:
    provider: str
    amadeus_client_id: Optional[str]
    amadeus_client_secret: Optional[str]
    amadeus_base_url: Optional[str]
    model: str
    max_tool_rounds: int
    adults: int


@dataclass(frozen=True)
class SearchParams:
    origin: str
    destination: str
    start_date: date
    end_date: date
    constraints: FlightConstraints
    dates_sample: int
    max_results: int
    adults: int


@dataclass(frozen=True)
class FlightOffer:
    total_price: float
    currency: str
    airline: str
    depart_time: str
    arrive_time: str
    duration_minutes: int
    stops: int
    booking_url: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class AgentResult:
    offers: List[FlightOffer]
    explanation: str

    def to_dict(self) -> dict:
        return {
            "explanation": self.explanation,
            "offers": [offer.to_dict() for offer in self.offers],
        }
