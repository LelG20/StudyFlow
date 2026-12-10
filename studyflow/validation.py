"""Checks shared by the model classes, so each rule is written once.

Every function takes raw input (often a string from a web form) and either
returns a clean value or raises ValidationError with a message for the user.
"""

from datetime import date, time

from .errors import ValidationError


def require_text(value, field):
    text = str(value).strip()
    if not text:
        raise ValidationError(f"{field} cannot be empty.")
    return text


def require_number(value, field, minimum=None, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number.") from None
    if minimum is not None and number < minimum:
        raise ValidationError(f"{field} cannot be less than {minimum:g}.")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{field} cannot be more than {maximum:g}.")
    return number


def require_date(value, field):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValidationError(f"{field} must be a date like 2026-12-31.") from None


def require_time(value, field):
    if isinstance(value, time):
        return value
    try:
        return time.fromisoformat(str(value))
    except ValueError:
        raise ValidationError(f"{field} must be a time like 14:30.") from None
