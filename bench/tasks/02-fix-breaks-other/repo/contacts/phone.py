import re


def normalize_phone(raw):
    """Return the phone number in canonical form.

    US numbers become 10 digits ("5550142233"); a leading +1 or 1 is dropped.
    Other countries keep a "+" and their digits ("+442079460958").
    """
    raw = raw.strip()
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+") and not raw.startswith("+1"):
        return "+" + digits
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        raise ValueError(f"not a phone number: {raw!r}")
    return digits
