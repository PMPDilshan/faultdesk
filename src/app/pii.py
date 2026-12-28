"""First masking layer. Runs inside our Lambda before any other service sees the text.

Regexes handle structured identifiers. Names and street addresses need language
understanding, so the Bedrock guardrail masks those in a second layer (see handover.py).
"""

import re


def _luhn(digits):
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def _card(match):
    digits = re.sub(r"\D", "", match.group())
    return "[CARD]" if 13 <= len(digits) <= 19 and _luhn(digits) else match.group()


RULES = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    ("CARD", re.compile(r"\b\d(?:[ -]?\d){12,18}\b"), _card),
    # Sri Lankan NIC: old format 9 digits + V/X, new format 12 digits.
    ("NIC", re.compile(r"\b(?:\d{9}[VvXx]|(?:19|20)\d{10})\b"), "[NIC]"),
    ("PHONE", re.compile(r"(?<![\w.])(?:\+94|0094|0)[ -]?\d{2}[ -]?\d{3}[ -]?\d{4}\b"), "[PHONE]"),
    ("IP", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
    # Anything else that is long and numeric is treated as an account reference.
    ("NUMBER", re.compile(r"\b\d{7,}\b"), "[NUMBER]"),
]


def mask(text):
    """Return (masked_text, sorted list of entity types that were masked)."""
    found = set()
    for name, pattern, replacement in RULES:
        masked = pattern.sub(replacement, text)
        if masked != text:
            found.add(name)
        text = masked
    return text, sorted(found)
