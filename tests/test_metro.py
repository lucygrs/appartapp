from __future__ import annotations

from appartapp.filtres.metro import evaluer
from appartapp.geo.geocodage import Point
from appartapp.models import Statut
from conftest import annonce


def test_paris_proche_station(stations, loc):
    a = annonce(code_postal="75011")
    v = evaluer(a, Point(48.8540, 2.3700, precis=True), stations, loc)  # ~120 m de Bastille
    assert v.statut == Statut.OK
    assert v.metro.station == "Bastille"
    assert v.metro.distance_marche_m is not None and v.metro.distance_marche_m <= 400


def test_paris_trop_loin(stations, loc):
    a = annonce(code_postal="75011")
    v = evaluer(a, Point(48.8580, 2.3800, precis=True), stations, loc)  # ~1 km
    assert v.statut == Statut.REJETE


def test_paris_station_lointaine_de_chatelet_acceptee(stations, loc):
    # Dans Paris, seule la règle des 5 min compte.
    a = annonce(code_postal="75016")
    v = evaluer(a, Point(48.8716, 2.2780, precis=True), stations, loc)
    assert v.statut == Statut.OK and v.metro.station == "Porte Dauphine"


def test_banlieue_station_eligible(stations, loc):
    a = annonce(code_postal="93100", ville="Montreuil")
    v = evaluer(a, Point(48.8630, 2.4420, precis=True), stations, loc)
    assert v.statut == Statut.OK and v.metro.temps_chatelet_min == 27


def test_banlieue_trop_loin_de_chatelet(stations, loc):
    a = annonce(code_postal="93200", ville="Saint-Denis")
    v = evaluer(a, Point(48.9462, 2.3650, precis=True), stations, loc)
    assert v.statut == Statut.REJETE


def test_ville_seule_a_verifier(stations, loc):
    a = annonce(code_postal="94200", ville="Ivry-sur-Seine")
    v = evaluer(a, Point(48.8130, 2.3870, precis=False), stations, loc)
    assert v.statut == Statut.A_VERIFIER and v.metro.station == "Mairie d'Ivry"


def test_ville_sans_metro_eligible(stations, loc):
    a = annonce(code_postal="93200", ville="Saint-Denis")
    v = evaluer(a, Point(48.9362, 2.3574, precis=False), stations, loc)
    assert v.statut == Statut.REJETE


def test_station_citee(stations, loc):
    a = annonce(code_postal="75011", station_mentionnee="Bastille")
    v = evaluer(a, None, stations, loc)
    assert v.statut == Statut.A_VERIFIER and v.metro.station == "Bastille"


def test_aucune_localisation(stations, loc):
    v = evaluer(annonce(), None, stations, loc)
    assert v.statut == Statut.A_VERIFIER and v.metro.station is None
