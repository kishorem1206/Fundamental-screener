"""Checks a tool call's arguments against the tool's own schema before anything runs (plan Phase 6).

Claude's strict tools already match the schema; Groq's do not have to, so the same check runs for both:
- only the tool's own arguments, every required one present;
- each value of its declared type (a number or true/false sent as text is accepted and converted), within its
  enum, and text no longer than its limit;
- integers within broad bounds (each tool still applies its own tighter limits);
- a null is treated as not given.
Returns (arguments, None) or (None, an error the model can read).
"""
from __future__ import annotations

TEXT_LIMIT = {"request": 500}   # every other text argument: DEFAULT_TEXT
DEFAULT_TEXT = 80
INT_BOUNDS = {"limit": (1, 50), "within_bars": (1, 100), "macd_within_bars": (1, 100)}


def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, str) and v.strip().lstrip("-").isdigit():
        return int(v.strip())
    return None


def _bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "false"):
        return v.strip().lower() == "true"
    return None


def check(name: str, parameters: dict, arguments) -> tuple[dict | None, str | None]:
    if not isinstance(arguments, dict):
        return None, f"Arguments for {name} must be an object"
    props, required = parameters.get("properties") or {}, set(parameters.get("required") or ())
    given = {k: v for k, v in arguments.items() if v is not None}
    unknown = sorted(set(given) - set(props))
    if unknown:
        return None, f"{name} has no argument {', '.join(unknown)}"
    missing = sorted(required - set(given))
    if missing:
        return None, f"{name} needs {', '.join(missing)}"
    out = {}
    for key, value in given.items():
        kind = props[key].get("type")
        if kind == "string":
            if not isinstance(value, str) or not value.strip():
                return None, f"{key} must be text"
            if len(value) > TEXT_LIMIT.get(key, DEFAULT_TEXT):
                return None, f"{key} is too long"
            value = value.strip()
        elif kind == "integer":
            value = _int(value)
            low, high = INT_BOUNDS.get(key, (0, 1000))
            if value is None or not low <= value <= high:
                return None, f"{key} must be a whole number from {low} to {high}"
        elif kind == "boolean":
            value = _bool(value)
            if value is None:
                return None, f"{key} must be true or false"
        if "enum" in props[key] and value not in props[key]["enum"]:
            return None, f"{key} must be one of {', '.join(map(str, props[key]['enum']))}"
        out[key] = value
    return out, None
