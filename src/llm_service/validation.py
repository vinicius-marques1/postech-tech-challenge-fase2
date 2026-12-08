"""Quality checks on LLM answers: cited IDs and numbers must exist in the data."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .metrics import is_finite_number

_DECIMAL = re.compile(r"(?<![\w.,])(\d{1,7}(?:[.,]\d{1,3}))(?![\w]|[.,]\d)")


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
    return sorted(cited), sorted(unknown)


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
