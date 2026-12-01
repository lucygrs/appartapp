from __future__ import annotations

import pytest

from appartapp.config import Localisation, Recherche
from appartapp.geo.stations import Station, Stations
from appartapp.models import Annonce


@pytest.fixture
def t3() -> Recherche:
    return Recherche("T3", 0x3498DB, 1800, chambres_min=2, pieces_min_si_chambres_inconnues=3)


@pytest.fixture
def studio() -> Recherche:
    return Recherche("Studio", 0x2ECC71, 850, surface_min=16, pieces_max=2)


@pytest.fixture
def loc() -> Localisation:
    return Localisation(marche_max_m=400, facteur_detour=1.3, temps_max_chatelet_min=30, rayon_commune_km=2.5)


@pytest.fixture
def stations() -> Stations:
    return Stations(
        [
            Station("Bastille", 48.8531, 2.3691, ("1", "5", "8"), 6),
            Station("Mairie de Montreuil", 48.8623, 2.4415, ("9",), 27),
            Station("Mairie d'Ivry", 48.8111, 2.3843, ("7",), 22),
            Station("Saint-Denis Université", 48.9459, 2.3646, ("13",), 33),
            Station("Porte Dauphine", 48.8714, 2.2771, ("2",), 35),
        ]
    )


def annonce(**kw) -> Annonce:
    base = dict(source="Test", id_source="1", url="https://exemple.fr/1", titre="Annonce")
    base.update(kw)
    return Annonce(**base)
