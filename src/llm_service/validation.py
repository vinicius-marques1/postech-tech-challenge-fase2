"""Quality checks on LLM answers: cited IDs and numbers must exist in the data."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .metrics import is_finite_number

_DECIMAL = re.compile(r"(?<![\w.,])([-\u2212]?\d{1,7}(?:[.,]\d{1,3}))(?![\w]|[.,]\d)")

# Structured references: an ID written right after "entrega", "veículo",
# "parada" or "depósito" (optionally a list: "veículos A, B e C"). Only
# tokens without lowercase letters that contain a digit or have up to two
# characters count as IDs, so "parada 3" or "entrega URGENTE" are ignored.
_UPPER = "A-Z\u00c0-\u00dd"
_REF_TOKEN = rf"[`\"'(\[]?([{_UPPER}0-9][{_UPPER}0-9_-]*)(?!\w)[`\"')\]]?"
_REFERENCE = re.compile(
    rf"(?i:\b(?:entregas?|ve[ií]culos?|paradas?|dep[óo]sitos?))\s+"
    rf"({_REF_TOKEN}(?:\s*(?:,|/|\be\b)\s*{_REF_TOKEN})*)"
)
_TOKEN = re.compile(_REF_TOKEN)
# Labels the model writes between the entity word and the ID ("entrega ID: X").
_NOT_IDS = {"ID", "IDS", "N", "NO", "NR", "KG", "KM", "OK"}


@dataclass
class ValidationReport:
    ids_citados: list[str] = field(default_factory=list)
    ids_desconhecidos: list[str] = field(default_factory=list)
    numeros_sem_correspondencia: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.ids_desconhecidos


def id_patterns(ids: Iterable[str]) -> list[re.Pattern[str]]:
    """Patterns that match IDs *shaped like* the known ones.

    ``VEIC-01`` yields ``VEIC-\\d+``, so an invented ``VEIC-07`` is caught.
    IDs without a numeric suffix (e.g. ``A``) are matched only literally,
    which means invented IDs of that shape cannot be detected.
    """
    prefixes: set[str] = set()
    for item in ids:
        match = re.fullmatch(r"(.*?[A-Za-z_-])(\d+)", item)
        if match:
            prefixes.add(match.group(1))
    return [
        re.compile(rf"(?<![\w-]){re.escape(prefix)}\d+(?![\w-])")
        for prefix in sorted(prefixes, key=len, reverse=True)
    ]


def check_ids(text: str, allowed: set[str]) -> tuple[list[str], list[str]]:
    """Return (cited known IDs, cited unknown IDs) found in ``text``."""
    cited: set[str] = set()
    for item in allowed:
        if re.search(rf"(?<![\w-]){re.escape(item)}(?![\w-])", text):
            cited.add(item)
    unknown: set[str] = set()
    for pattern in id_patterns(allowed):
        for found in pattern.findall(text):
            if found not in allowed:
                unknown.add(found)
    unknown.update(t for t in referenced_ids(text) if t not in allowed)
    return sorted(cited), sorted(unknown)


def referenced_ids(text: str) -> set[str]:
    """ID-like tokens cited right after entity words ("entrega C", "veículo X-9").

    Complements :func:`id_patterns`, which only knows the shapes of the
    allowed IDs, so arbitrary formats (e.g. ``A``/``B``) are also checked.
    """
    found: set[str] = set()
    for match in _REFERENCE.finditer(text):
        for token in _TOKEN.findall(match.group(1)):
            token = token.rstrip("-_")
            if token and token not in _NOT_IDS and (any(c.isdigit() for c in token) or len(token) <= 2):
                if any(c.isalpha() for c in token):
                    found.add(token)
    return found


def _numbers_in(data: Any, out: set[float]) -> None:
    if isinstance(data, Mapping):
        for value in data.values():
            _numbers_in(value, out)
    elif isinstance(data, (list, tuple)):
        for value in data:
            _numbers_in(value, out)
    elif is_finite_number(data):
        for digits in (0, 1, 2):
            out.add(round(float(data), digits))


def check_numbers(text: str, context: Any) -> list[str]:
    """Decimal numbers in ``text`` that do not match any number in the context.

    Only numbers with a decimal part are checked (``12,5`` or ``12.5``); counts
    and ordinals are ignored. This is a warning signal, not a hard failure.
    """
    known: set[float] = set()
    _numbers_in(context, known)
    unmatched: list[str] = []
    for raw in _DECIMAL.findall(text):
        raw = raw.replace("\u2212", "-")
        value = float(raw.replace(",", "."))
        decimals = len(re.split(r"[.,]", raw)[1])
        if round(value, min(decimals, 2)) not in known and value not in known:
            unmatched.append(raw)
    return sorted(set(unmatched))


def validate_answer(text: str, *, allowed_ids: set[str], context: Any) -> ValidationReport:
    cited, unknown = check_ids(text, allowed_ids)
    return ValidationReport(
        ids_citados=cited,
        ids_desconhecidos=unknown,
        numeros_sem_correspondencia=check_numbers(text, context),
    )
