"""Shared plumbing for the tool Lambdas: input checks, rounding, and the Lambda boundary.

Tool functions stay pure and raise ToolInputError; only the boundary turns that into
the {"error": ...} answer the agent reads, so a bad call never surfaces a stack trace.
"""
import json
import logging
import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Callable


class ToolInputError(ValueError):
    """The caller sent input the tool cannot work with; the message tells it how to fix the call."""


def round_half_up(value: float, digits: int) -> float:
    """Round like the sheet's ROI calculator does (2.25 -> 2.3), not Python's banker's rounding."""
    quantum = Decimal(1).scaleb(-digits)
    try:
        return float(Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP))
    except InvalidOperation as error:  # result has more digits than Decimal's precision
        raise ToolInputError(f"Wert zu gross zum Runden: {value}") from error


def require_number(name: str, value: Any, minimum: float, maximum: float | None = None) -> float:
    is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not is_number:
        raise ToolInputError(f"{name} muss eine Zahl sein, erhalten: {value!r}")
    if not _is_finite(value):
        raise ToolInputError(f"{name} muss eine endliche Zahl sein, erhalten: {value!r}")
    if value < minimum or (maximum is not None and value > maximum):
        allowed = f"{minimum} bis {maximum}" if maximum is not None else f"mindestens {minimum}"
        raise ToolInputError(f"{name} muss {allowed} sein, erhalten: {value}")
    return value  # as given: an int stays an int in the tool's answer


def _is_finite(value: int | float) -> bool:
    try:
        return math.isfinite(value)
    except OverflowError:  # an int too large for a float
        return False


def lambda_handler_for(compute: Callable[[dict], dict]) -> Callable[[Any, Any], dict]:
    """Wrap a tool so it accepts the payload directly (Gateway) or as a JSON "body" (console tests)."""

    def handler(event: Any, context: Any) -> dict:
        try:
            return compute(_payload_of(event))
        except ToolInputError as error:
            return {"error": str(error)}
        except Exception as error:
            logging.exception("Tool fehlgeschlagen")
            return {"error": f"interner Fehler: {type(error).__name__}"}

    return handler


def _payload_of(event: Any) -> dict:
    if isinstance(event, dict) and "body" in event:
        event = event["body"]
    if isinstance(event, str):
        try:
            event = json.loads(event)
        except json.JSONDecodeError as error:
            raise ToolInputError(f"Eingabe ist kein gültiges JSON: {error}") from error
    if not isinstance(event, dict):
        raise ToolInputError("Eingabe muss ein JSON-Objekt sein")
    return event
