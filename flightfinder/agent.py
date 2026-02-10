from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional

try:
    from openai import OpenAI
except Exception:  # pragma: no cover - optional for offline tests
    OpenAI = None  # type: ignore[assignment]

from .models import AgentResult, FlightOffer, RuntimeConfig, SearchParams
from .tools import SEARCH_FLIGHTS_TOOL_SCHEMA, dispatch_tool

RESULT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "explanation": {"type": "string"},
        "offers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "total_price": {"type": "number"},
                    "currency": {"type": "string"},
                    "airline": {"type": "string"},
                    "depart_time": {"type": "string"},
                    "arrive_time": {"type": "string"},
                    "duration_minutes": {"type": "integer"},
                    "stops": {"type": "integer"},
                    "booking_url": {"type": ["string", "null"]},
                },
                "required": [
                    "total_price",
                    "currency",
                    "airline",
                    "depart_time",
                    "arrive_time",
                    "duration_minutes",
                    "stops",
                    "booking_url",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["explanation", "offers"],
    "additionalProperties": False,
}


def _message(role: str, text: str) -> Dict[str, Any]:
    return {
        "role": role,
        "content": [{"type": "input_text", "text": text}],
    }


def _debug_log(enabled: bool, label: str, payload: Any) -> None:
    if not enabled:
        return
    try:
        if hasattr(payload, "model_dump"):
            payload = payload.model_dump()
        text = json.dumps(payload, indent=2, default=str)
    except Exception:
        text = str(payload)
    print(f"[debug] {label}:\n{text}", file=sys.stderr)


def _get_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _iter_output_items(response: Any) -> List[Any]:
    output = _get_attr(response, "output", [])
    if output is None:
        return []
    return list(output)

def _to_input_item(item: Any) -> Dict[str, Any]:
    if hasattr(item, "model_dump"):
        return item.model_dump()
    if isinstance(item, dict):
        return item
    data: Dict[str, Any] = {}
    for key in ("type", "name", "call_id", "id", "arguments"):
        value = getattr(item, key, None)
        if value is not None:
            data[key] = value
    return data


def _extract_tool_calls(response: Any) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    for item in _iter_output_items(response):
        item_type = _get_attr(item, "type")
        if item_type not in {"function_call", "tool_call"}:
            continue
        name = _get_attr(item, "name")
        call_id = _get_attr(item, "call_id") or _get_attr(item, "id")
        raw_args = _get_attr(item, "arguments", "{}")
        if isinstance(raw_args, str):
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError:
                args = {}
        else:
            args = raw_args or {}
        calls.append({"name": name, "call_id": call_id, "arguments": args})
    return calls


def _extract_output_payload(response: Any) -> Optional[str]:
    if hasattr(response, "output_text"):
        text = response.output_text
        if text:
            return text
    for item in _iter_output_items(response):
        if _get_attr(item, "type") == "message":
            content = _get_attr(item, "content", [])
            for part in content:
                part_type = _get_attr(part, "type")
                if part_type in {"output_text", "text"}:
                    return _get_attr(part, "text")
                if part_type in {"output_json"}:
                    payload = _get_attr(part, "json")
                    if payload is not None:
                        return json.dumps(payload)
    return None


def _parse_result(payload: str) -> AgentResult:
    data = json.loads(payload)
    offers: List[FlightOffer] = []
    for offer in data.get("offers", []):
        offers.append(
            FlightOffer(
                total_price=float(offer["total_price"]),
                currency=str(offer["currency"]),
                airline=str(offer["airline"]),
                depart_time=str(offer["depart_time"]),
                arrive_time=str(offer["arrive_time"]),
                duration_minutes=int(offer["duration_minutes"]),
                stops=int(offer["stops"]),
                booking_url=offer.get("booking_url"),
            )
        )
    return AgentResult(explanation=str(data.get("explanation", "")), offers=offers)


def _format_user_message(params: SearchParams) -> str:
    return (
        "Search params:\n"
        f"origin: {params.origin}\n"
        f"destination: {params.destination}\n"
        f"start_date: {params.start_date.isoformat()}\n"
        f"end_date: {params.end_date.isoformat()}\n"
        f"trip: {params.constraints.trip}\n"
        f"cabin: {params.constraints.cabin}\n"
        f"max_stops: {params.constraints.max_stops}\n"
        f"currency: {params.constraints.currency}\n"
        f"dates_sample: {params.dates_sample}\n"
        f"max_results: {params.max_results}\n"
        f"adults: {params.adults}\n"
        "Return the final answer as JSON only."
    )


def _system_prompt() -> str:
    return (
        "You are an autonomous flight-search agent. "
        "You MUST use the search_flights tool to get offers. "
        "Search a small set of sample dates inside the window (use dates_sample as guidance). "
        "Return the top N cheapest offers (use max_results). "
        "Do not invent offers; only use tool outputs. "
        "If no flights are returned, broaden sampling within the window and explain. "
        "Respond ONLY with valid JSON matching the required schema."
    )


def run_agent(
    params: SearchParams, runtime: RuntimeConfig, ai_api_key: str, debug: bool = False
) -> AgentResult:
    if OpenAI is None:  # pragma: no cover - runtime guard
        raise RuntimeError("OpenAI SDK is not installed. Install 'openai' to run the agent.")
    client = OpenAI(api_key=ai_api_key)
    input_items: List[Dict[str, Any]] = [
        _message("system", _system_prompt()),
        _message("user", _format_user_message(params)),
    ]

    repair_used = False
    tool_rounds = 0
    force_final = False
    for _round in range(runtime.max_tool_rounds):
        _debug_log(debug, "request.input_items", input_items)
        response = client.responses.create(
            model=runtime.model,
            input=input_items,
            tools=[SEARCH_FLIGHTS_TOOL_SCHEMA],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "agent_result",
                    "schema": RESULT_SCHEMA,
                    "strict": True,
                }
            },
            temperature=0,
        )
        _debug_log(debug, "response.raw", response)
        tool_calls = _extract_tool_calls(response)
        if tool_calls:
            tool_rounds += 1
            _debug_log(debug, "response.tool_calls", tool_calls)
            for item in _iter_output_items(response):
                item_type = _get_attr(item, "type")
                if item_type in {"function_call", "tool_call"}:
                    input_items.append(_to_input_item(item))
            for call in tool_calls:
                try:
                    output = dispatch_tool(
                        call["name"],
                        call["arguments"],
                        runtime=runtime,
                        debug=debug,
                    )
                    output_json = json.dumps(output)
                    _debug_log(
                        debug,
                        f"tool.{call['name']}.output",
                        json.loads(output_json),
                    )
                except Exception as exc:  # pragma: no cover - defensive
                    output_json = json.dumps({"error": str(exc)})
                    _debug_log(
                        debug,
                        f"tool.{call['name']}.error",
                        {"error": str(exc)},
                    )
                input_items.append(
                    {
                        "type": "function_call_output",
                        "call_id": call["call_id"],
                        "output": output_json,
                    }
                )
            if tool_rounds >= runtime.max_tool_rounds:
                force_final = True
                break
            continue

        text = _extract_output_payload(response)
        _debug_log(debug, "response.output_payload", text)
        if text is None:
            if not repair_used:
                input_items.append(
                    _message(
                        "user",
                        "The previous response had no text. Return ONLY valid JSON matching the schema.",
                    )
                )
                repair_used = True
                continue
            break

        try:
            return _parse_result(text)
        except json.JSONDecodeError as exc:
            if not repair_used:
                input_items.append(
                    _message(
                        "user",
                        f"The previous response was not valid JSON: {exc}. Return ONLY valid JSON.",
                    )
                )
                repair_used = True
                continue
            break

    if force_final:
        input_items.append(
            _message(
                "user",
                "You have enough tool results. Return ONLY valid JSON matching the schema.",
            )
        )
        response = client.responses.create(
            model=runtime.model,
            input=input_items,
            tools=[SEARCH_FLIGHTS_TOOL_SCHEMA],
            tool_choice="none",
            text={
                "format": {
                    "type": "json_schema",
                    "name": "agent_result",
                    "schema": RESULT_SCHEMA,
                    "strict": True,
                }
            },
            temperature=0,
        )
        _debug_log(debug, "response.raw", response)
        text = _extract_output_payload(response)
        _debug_log(debug, "response.output_payload", text)
        if text:
            try:
                return _parse_result(text)
            except json.JSONDecodeError:
                pass

    return AgentResult(
        explanation="No valid response produced within the tool-call limit.",
        offers=[],
    )
