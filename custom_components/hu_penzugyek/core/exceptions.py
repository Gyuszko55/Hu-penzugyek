"""A pénzügyi motor hibái."""

from __future__ import annotations


class ValidationError(ValueError):
    """Érvénytelen bemenet vagy művelet – az üzenete a felhasználónak szól."""
