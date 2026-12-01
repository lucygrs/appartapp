"""Règle métro : station à ≤ 5 min à pied, et pour la banlieue ≤ 30 min de Châtelet en métro."""

from __future__ import annotations

from dataclasses import dataclass, field

from appartapp.config import Localisation
from appartapp.geo.geocodage import Point
from appartapp.geo.stations import Station, Stations
from appartapp.models import Annonce, InfoMetro, Statut


@dataclass
class Verdict:
    statut: Statut
    metro: InfoMetro
    remarques: list[str] = field(default_factory=list)


def _info(station: Station, distance_marche: float | None, precis: bool) -> InfoMetro:
    return InfoMetro(
        station=station.nom,
        lignes=list(station.lignes),
        distance_marche_m=None if distance_marche is None else round(distance_marche),
        temps_chatelet_min=station.temps_chatelet_min,
        precis=precis,
    )


def _eligible(station: Station, paris: bool, loc: Localisation) -> bool:
    return paris or station.temps_chatelet_min <= loc.temps_max_chatelet_min


def evaluer(annonce: Annonce, point: Point | None, stations: Stations, loc: Localisation) -> Verdict:
    paris = annonce.est_paris

    # 1. Adresse précise : on applique la règle strictement.
    if point is not None and point.precis:
        for station, d in stations.proches(point.lat, point.lon):
            marche = d * loc.facteur_detour
            if marche > loc.marche_max_m:
                break
            if _eligible(station, paris, loc):
                return Verdict(Statut.OK, _info(station, marche, True))
        plus_proche, d = stations.proches(point.lat, point.lon)[0]
        return Verdict(
            Statut.REJETE,
            _info(plus_proche, d * loc.facteur_detour, True),
            [f"aucune station éligible à ≤ {loc.marche_max_m:.0f} m"],
        )

    # 2. Station citée dans l'annonce (« métro Bastille »).
    if annonce.station_mentionnee:
        station = stations.par_nom(annonce.station_mentionnee)
        if station is not None:
            if not _eligible(station, paris, loc):
                return Verdict(Statut.REJETE, _info(station, None, False), ["station trop loin de Châtelet"])
            return Verdict(
                Statut.A_VERIFIER,
                _info(station, None, False),
                ["station citée dans l'annonce, distance à pied à vérifier"],
            )

    # 3. Seulement une rue, un quartier ou une ville : station probable.
    if point is not None:
        for station, d in stations.proches(point.lat, point.lon):
            if d > loc.rayon_commune_km * 1000:
                break
            if _eligible(station, paris, loc):
                return Verdict(
                    Statut.A_VERIFIER,
                    _info(station, None, False),
                    ["adresse imprécise, station probable"],
                )
        return Verdict(Statut.REJETE, InfoMetro(), ["aucune station de métro éligible dans le secteur"])

    # 4. Aucune localisation exploitable.
    return Verdict(Statut.A_VERIFIER, InfoMetro(), ["localisation non trouvée dans l'annonce"])
