"""Stations de métro pré-calculées (voir scripts/precalcul_metro.py)."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from appartapp.parsing import normaliser


@dataclass(frozen=True)
class Station:
    nom: str
    lat: float
    lon: float
    lignes: tuple[str, ...]
    temps_chatelet_min: int


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance à vol d'oiseau (haversine), en mètres."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class Stations:
    def __init__(self, stations: list[Station]) -> None:
        self.stations = stations
        self._par_nom = {normaliser(s.nom): s for s in stations}

    @classmethod
    def charger(cls, chemin: Path) -> Stations:
        with open(chemin, encoding="utf-8") as f:
            brut = json.load(f)
        return cls(
            [
                Station(s["nom"], s["lat"], s["lon"], tuple(s["lignes"]), int(s["temps_chatelet_min"]))
                for s in brut["stations"]
            ]
        )

    def proches(self, lat: float, lon: float) -> list[tuple[Station, float]]:
        """Stations triées par distance à vol d'oiseau."""
        return sorted(((s, distance_m(lat, lon, s.lat, s.lon)) for s in self.stations), key=lambda x: x[1])

    def par_nom(self, nom: str) -> Station | None:
        cle = normaliser(nom)
        if cle in self._par_nom:
            return self._par_nom[cle]
        # « métro Bastille proche commerces » : on cherche le nom de station le plus long contenu au début
        candidats = [s for n, s in self._par_nom.items() if cle.startswith(n) and len(n) >= 4]
        return max(candidats, key=lambda s: len(s.nom), default=None)
