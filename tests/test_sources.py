from __future__ import annotations

from appartapp.sources.gmail import Email
from appartapp.sources.sites import SOURCES, LeBonCoin, SeLoger

HTML_LBC = """
<html><body>
<table>
 <tr><td>
   <a href="https://www.leboncoin.fr/ad/locations/2876543210?utm_source=alerte"><img src="https://img.leboncoin.fr/photo1.jpg" width="300"></a>
   <a href="https://www.leboncoin.fr/ad/locations/2876543210?utm_source=alerte">Appartement 3 pièces 62 m²</a>
   <p>1 690 € charges comprises</p><p>Paris 11e (75011)</p>
 </td></tr>
 <tr><td>
   <a href="https://click.leboncoin.fr/track?u=https%3A%2F%2Fwww.leboncoin.fr%2Fad%2Flocations%2F2876500000">Studio meublé 18 m²</a>
   <p>790 €</p><p>Montreuil 93100</p>
 </td></tr>
</table>
<img src="https://www.leboncoin.fr/logo.png">
<a href="https://www.leboncoin.fr/mes-alertes">Gérer mes alertes</a>
</body></html>
"""


def test_analyse_email_leboncoin():
    src = LeBonCoin(client=None)
    annonces = {a.id_source: a for a in src.analyser_email(Email("x@leboncoin.fr", "Alerte", HTML_LBC, "", "1"))}
    assert set(annonces) == {"2876543210", "2876500000"}

    t3 = annonces["2876543210"]
    assert t3.loyer == 1690 and t3.charges_comprises is True
    assert t3.surface == 62 and t3.pieces == 3
    assert t3.code_postal == "75011"
    assert t3.photo == "https://img.leboncoin.fr/photo1.jpg"
    assert t3.url.startswith("https://www.leboncoin.fr/ad/locations/2876543210")

    studio = annonces["2876500000"]  # lien de suivi encodé
    assert studio.loyer == 790 and studio.surface == 18 and studio.meuble is True
    assert studio.code_postal == "93100" and studio.ville == "Montreuil"
    assert studio.charges_inconnues


def test_motifs_url():
    assert SeLoger(None).identifier("https://www.seloger.com/annonces/locations/appartement/paris-11eme-75/roquette/212345678.htm?x=1")[0] == "212345678"
    cas = {
        "pap": "https://www.pap.fr/annonces/appartement-paris-11e-r412345678",
        "bienici": "https://www.bienici.com/annonce/location/paris-11e/appartement/3pieces/ag123-abc456?q=1",
        "jinka": "https://www.jinka.fr/alert_result?token=abc&ad=987654",
        "logicimmo": "https://www.logic-immo.com/detail-location-1a2b3c4d-5e6f.htm",
    }
    for nom, url in cas.items():
        assert SOURCES[nom](None).identifier(url) is not None, nom
    assert LeBonCoin(None).identifier("https://www.leboncoin.fr/mes-alertes") is None
