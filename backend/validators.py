"""Input validation and Decimal normalization helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Iterable, Optional

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
CENT = Decimal("0.01")


class ValidationError(ValueError):
    """Raised when request payload validation fails."""


def require_str(data: dict, field: str, label: Optional[str] = None, min_len: int = 1, max_len: int = 255) -> str:
    val = data.get(field)
    name = label or field.replace("_", " ").title()
    if val is None or not isinstance(val, str):
        raise ValidationError(f"{name} is required.")
    cleaned = val.strip()
    if len(cleaned) < min_len:
        raise ValidationError(f"{name} must be at least {min_len} character(s).")
    if len(cleaned) > max_len:
        raise ValidationError(f"{name} must be at most {max_len} characters.")
    return cleaned


def optional_str(data: dict, field: str, max_len: int = 500) -> Optional[str]:
    val = data.get(field)
    if val is None:
        return None
    if not isinstance(val, str):
        val = str(val)
    cleaned = val.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValidationError(f"{field} exceeds maximum length of {max_len}.")
    return cleaned


def require_email(data: dict, field: str = "email", required: bool = True) -> Optional[str]:
    val = data.get(field)
    if val is None or (isinstance(val, str) and not val.strip()):
        if required:
            raise ValidationError("Email address is required.")
        return None
    cleaned = str(val).strip().lower()
    if not EMAIL_RE.match(cleaned):
        raise ValidationError("Please enter a valid email address.")
    return cleaned


def require_phone(data: dict, field: str = "phone") -> str:
    cleaned = require_str(data, field, "Phone Number", min_len=7, max_len=20)
    if not PHONE_RE.match(cleaned):
        raise ValidationError("Please enter a valid phone number (7-20 digits).")
    return cleaned


def require_date(data: dict, field: str, label: Optional[str] = None) -> str:
    name = label or field.replace("_", " ").title()
    raw = require_str(data, field, name, min_len=8, max_len=20)
    try:
        parsed = datetime.strptime(raw[:10], "%Y-%m-%d").date()
        return parsed.isoformat()
    except ValueError as exc:
        raise ValidationError(f"{name} must be a valid YYYY-MM-DD date.") from exc


def require_enum(data: dict, field: str, allowed: Iterable[str], label: Optional[str] = None) -> str:
    name = label or field.replace("_", " ").title()
    val = require_str(data, field, name)
    allowed_list = list(allowed)
    if val not in allowed_list:
        raise ValidationError(f"{name} must be one of: {', '.join(allowed_list)}.")
    return val


def require_int(data: dict, field: str, label: Optional[str] = None, min_val: int = 1) -> int:
    name = label or field.replace("_", " ").title()
    raw = data.get(field)
    if raw is None or raw == "":
        raise ValidationError(f"{name} is required.")
    try:
        num = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{name} must be a valid integer.") from exc
    if num < min_val:
        raise ValidationError(f"{name} must be at least {min_val}.")
    return num


def to_decimal(value: Any, label: str = "Amount") -> Decimal:
    if value is None or value == "":
        raise ValidationError(f"{label} is required.")
    try:
        dec = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
        return dec
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(f"{label} must be a valid numeric amount.") from exc


def require_positive_decimal(data: dict, field: str = "amount", label: str = "Amount") -> Decimal:
    dec = to_decimal(data.get(field), label=label)
    if dec <= Decimal("0.00"):
        raise ValidationError(f"{label} must be greater than zero.")
    return dec


def today_iso() -> str:
    return date.today().isoformat()
