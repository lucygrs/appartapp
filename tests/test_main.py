from __future__ import annotations

from appartapp.config import charger_config
from appartapp.geo.geocodage import Point
from appartapp.main import analyser, dedupliquer
from appartapp.models import InfoMetro, Resultat, Statut
from appartapp.notifications.discord import construire_embed
from conftest import annonce


class FauxGeocodeur:
    def adresse(self, adresse, cp, ville):
        return Point(48.8540, 2.3700, precis=True)

    def commune(self, cp, ville):
        return Point(48.8590, 2.3800, precis=False)


def test_analyser_complet(stations):
    config = charger_config()
    a = annonce(titre="T3 rue de la Roquette", texte="", loyer=1650, charges_comprises=True, pieces=3, chambres=2,
                code_postal="75011", adresse="12 rue de la Roquette")
    res = analyser(a, config, stations, FauxGeocodeur())
    assert res is not None and res.statut == Statut.OK and res.recherche == "T3"

    sans_adresse = annonce(loyer=800, surface=20, pieces=1, code_postal="75011")
    res = analyser(sans_adresse, config, stations, FauxGeocodeur())
    assert res is not None and res.statut == Statut.A_VERIFIER and res.recherche == "Studio"
    assert any("charges" in r for r in res.remarques)

    coloc = annonce(titre="Chambre en colocation", loyer=600, surface=20, pieces=1, code_postal="75011")
    assert analyser(coloc, config, stations, FauxGeocodeur()) is None


def test_dedupliquer():
    config = charger_config()
    r1 = Resultat(annonce(source="SeLoger", id_source="1", loyer=1500, charges_comprises=True, surface=60, code_postal="75011"),
                  "T3", Statut.OK, InfoMetro())
    r2 = Resultat(annonce(source="PAP", id_source="2", url="https://pap.fr/2", loyer=1520, charges_comprises=True, surface=60,
                          code_postal="75011"), "T3", Statut.A_VERIFIER, InfoMetro())
    gardes, doublons = dedupliquer([r2, r1], config)
    assert [g.annonce.source for g in gardes] == ["SeLoger"]
    assert doublons == [r2] and "PAP" in gardes[0].doublons[0]


def test_embed():
    res = Resultat(annonce(loyer=1500, charges=100, charges_comprises=False, surface=60, pieces=3, chambres=2,
                           ville="Paris 11e", photo="https://img/x.jpg"),
                   "T3", Statut.A_VERIFIER, InfoMetro("Bastille", ["1", "5"], None, 6), ["adresse imprécise"])
    e = construire_embed(res, 0x3498DB)
    assert e["title"].startswith("⚠️ À vérifier")
    assert e["image"]["url"] == "https://img/x.jpg"
    valeurs = {f["name"]: f["value"] for f in e["fields"]}
    assert valeurs["Loyer CC"].startswith("1 600 €")
    assert "Bastille" in valeurs["Métro le plus proche"]
