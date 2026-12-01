"""Détection des doublons entre sites (même logement publié plusieurs fois)."""

from __future__ import annotations

from dataclasses import dataclass

from appartapp.models import Annonce


@dataclass(frozen=True)
class Empreinte:
    loyer: float | None
    surface: float | None
    code_postal: str | None

    @classmethod
    def de(cls, annonce: Annonce) -> Empreinte:
        return cls(annonce.loyer_cc, annonce.surface, annonce.code_postal)


def similaires(a: Empreinte, b: Empreinte, tol_loyer_pct: float, tol_surface_m2: float) -> bool:
    """Même code postal, loyer et surface proches. Sans ces trois infos, on ne conclut pas."""
    if None in (a.loyer, b.loyer, a.surface, b.surface) or not a.code_postal or a.code_postal != b.code_postal:
        return False
    assert a.loyer is not None and b.loyer is not None and a.surface is not None and b.surface is not None
    ecart_loyer = abs(a.loyer - b.loyer) / max(a.loyer, b.loyer) * 100
    return ecart_loyer <= tol_loyer_pct and abs(a.surface - b.surface) <= tol_surface_m2
