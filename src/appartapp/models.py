"""Modèles de données partagés par toutes les sources."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Statut(StrEnum):
    OK = "ok"
    A_VERIFIER = "a_verifier"
    REJETE = "rejete"


@dataclass
class Annonce:
    """Une annonce telle qu'extraite d'une source, avant filtrage."""

    source: str
    id_source: str
    url: str
    titre: str
    texte: str = ""
    loyer: float | None = None
    charges: float | None = None
    charges_comprises: bool | None = None  # True si le loyer affiché est CC
    surface: float | None = None
    pieces: int | None = None
    chambres: int | None = None
    meuble: bool | None = None
    code_postal: str | None = None
    ville: str | None = None
    adresse: str | None = None
    station_mentionnee: str | None = None
    photo: str | None = None
    lat: float | None = None
    lon: float | None = None
    #: second identifiant (empreinte) quand l'identifiant du site vient d'une redirection
    alias: str | None = None

    @property
    def uid(self) -> str:
        return f"{self.source}:{self.id_source}"

    @property
    def loyer_cc(self) -> float | None:
        """Loyer charges comprises (loyer + charges si elles sont séparées)."""
        if self.loyer is None:
            return None
        if self.charges_comprises:
            return self.loyer
        if self.charges is not None:
            return self.loyer + self.charges
        return self.loyer

    @property
    def charges_inconnues(self) -> bool:
        return not self.charges_comprises and self.charges is None

    @property
    def est_paris(self) -> bool:
        return bool(self.code_postal and self.code_postal.startswith("75"))


@dataclass
class InfoMetro:
    station: str | None = None
    lignes: list[str] = field(default_factory=list)
    distance_marche_m: int | None = None
    temps_chatelet_min: int | None = None
    precis: bool = False


@dataclass
class Resultat:
    """Annonce retenue après filtrage, prête à être envoyée."""

    annonce: Annonce
    recherche: str
    statut: Statut
    metro: InfoMetro
    remarques: list[str] = field(default_factory=list)
    doublons: list[str] = field(default_factory=list)  # sources où elle apparaît aussi
