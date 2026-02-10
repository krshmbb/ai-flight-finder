import json
import os
from typing import Any, Dict, List

import pytest

from flightfinder import agent as agent_module
from flightfinder.main import main


class FakeResponse:
    def __init__(self, output: List[Dict[str, Any]] | None = None, output_text: str | None = None):
        self.output = output or []
        self.output_text = output_text


class FakeResponses:
    def __init__(self):
        self.calls: List[Dict[str, Any]] = []

    def create(self, **kwargs: Any):
        self.calls.append(kwargs)
        if len(self.calls) == 1:
            return FakeResponse(
                output=[
                    {
                        "type": "function_call",
                        "name": "search_flights",
                        "arguments": json.dumps(
                            {
                                "origin": "NYC",
                                "destination": "LON",
                                "departure_date": "2026-03-01",
                                "constraints": {
                                    "trip": "one_way",
                                    "cabin": "economy",
                                    "max_stops": 1,
                                    "currency": "USD",
                                },
                            }
                        ),
                        "call_id": "call_1",
                    }
                ]
            )
        final = {
            "explanation": "Searched 1 sample date across the window and ranked by total price.",
            "offers": [
                {
                    "total_price": 250.0,
                    "currency": "USD",
                    "airline": "OA",
                    "depart_time": "2026-03-01T08:00Z",
                    "arrive_time": "2026-03-01T15:30Z",
                    "duration_minutes": 450,
                    "stops": 0,
                    "booking_url": None,
                }
            ],
        }
        return FakeResponse(output_text=json.dumps(final))


class FakeOpenAI:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.responses = FakeResponses()


def _patch_openai(monkeypatch: pytest.MonkeyPatch) -> FakeResponses:
    fake = FakeOpenAI("test_key")
    monkeypatch.setattr(agent_module, "OpenAI", lambda api_key: fake)
    return fake.responses


BASE_ARGS = [
    "--from",
    "NYC",
    "--to",
    "LON",
    "--start",
    "2026-03-01",
    "--end",
    "2026-03-10",
]


def test_missing_key_exits_2():
    os.environ.pop("AI_API_KEY", None)
    os.environ.pop("FLIGHTFINDER_AI_API_KEY", None)
    with pytest.raises(SystemExit) as exc:
        main(BASE_ARGS)
    assert exc.value.code == 2


def test_key_from_env_succeeds(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    responses = _patch_openai(monkeypatch)
    os.environ["FLIGHTFINDER_AI_API_KEY"] = "test_key"
    code = main(BASE_ARGS)
    assert code == 0
    assert len(responses.calls) >= 2
    captured = capsys.readouterr()
    assert "PRICE" in captured.out


def test_key_from_arg_succeeds(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    responses = _patch_openai(monkeypatch)
    os.environ.pop("FLIGHTFINDER_AI_API_KEY", None)
    code = main(BASE_ARGS + ["--ai-api-key", "test_key"])
    assert code == 0
    assert len(responses.calls) >= 2
    captured = capsys.readouterr()
    assert "PRICE" in captured.out


def test_json_output_valid(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    _patch_openai(monkeypatch)
    os.environ["FLIGHTFINDER_AI_API_KEY"] = "test_key"
    code = main(BASE_ARGS + ["--json"])
    assert code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert "explanation" in data
    assert "offers" in data


def test_amadeus_missing_creds_exits_2():
    os.environ.pop("AMADEUS_CLIENT_ID", None)
    os.environ.pop("AMADEUS_CLIENT_SECRET", None)
    with pytest.raises(SystemExit) as exc:
        main(BASE_ARGS + ["--provider", "amadeus"])
    assert exc.value.code == 2
