"""Filtres sur le loyer charges comprises, la surface et le nombre de pièces/chambres."""

from __future__ import annotations

from dataclasses import dataclass, field

from appartapp.config import Recherche
from appartapp.models import Annonce


@dataclass
class Correspondance:
    recherche: Recherche
    inconnues: list[str] = field(default_factory=list)  # critères impossibles à vérifier

    @property
    def certaine(self) -> bool:
        return not self.inconnues


def verifier(annonce: Annonce, recherche: Recherche) -> Correspondance | None:
    """Retourne une Correspondance si l'annonce n'est pas exclue par la recherche, sinon None."""
    inconnues: list[str] = []

    loyer = annonce.loyer_cc
    if loyer is None:
        return None  # sans loyer, l'annonce n'est pas exploitable
    if loyer > recherche.loyer_max_cc:
        return None

    if recherche.surface_min is not None:
        if annonce.surface is None:
            inconnues.append("surface non indiquée")
        elif annonce.surface < recherche.surface_min:
            return None

    if recherche.pieces_max is not None and annonce.pieces is not None and annonce.pieces > recherche.pieces_max:
        return None

    if recherche.chambres_min is not None:
        if annonce.chambres is not None:
            if annonce.chambres < recherche.chambres_min:
                return None
        elif annonce.pieces is not None and recherche.pieces_min_si_chambres_inconnues is not None:
            if annonce.pieces < recherche.pieces_min_si_chambres_inconnues:
                return None
        else:
            inconnues.append("nombre de pièces/chambres non indiqué")

    return Correspondance(recherche, inconnues)


def meilleure_recherche(annonce: Annonce, recherches: list[Recherche]) -> Correspondance | None:
    """Première recherche qui correspond avec certitude, sinon la première qui correspond avec des inconnues."""
    candidates = [c for r in recherches if (c := verifier(annonce, r)) is not None]
    certaines = [c for c in candidates if c.certaine]
    if certaines:
        return certaines[0]
    return candidates[0] if candidates else None
