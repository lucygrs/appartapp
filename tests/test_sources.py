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


HTML_PAP = """
<html><body>
<p>Votre recherche sur pap&zwnj;.fr</p>
<h1>Un 3 pièces de 60 m² se libère à Paris 18e</h1>
<p>Votre alerte : Location · appartement · Paris 18e · 3 pièces · budget 1.900 €</p>
<table><tr><td>
  <a href="https://www.pap.fr/annonces/-r439200325?a=63791219&utm_source=alerte_location"><img src="https://cdn.pap.fr/photos/pap/abc.jpg" width="560"></a>
  <p>Location appartement · Paris 18e</p><p>1.800 € / mois</p><p>3 pièces · 60 m²</p>
  <a href="https://www.pap.fr/annonces/-r439200325?a=63791219&utm_source=alerte_location">Voir l'annonce et contacter le propriétaire</a>
</td></tr></table>
<p>Accès Prioritaire</p><a href="https://www.pap.fr/pass-prioritaire">Je prends mon Pass Prioritaire</a><p>39 € pour un mois</p>
<a href="https://www.pap.fr/utilisateur/alertes">Gérer mes alertes</a>
</body></html>
"""


def test_analyse_email_pap():
    src = SOURCES["pap"](None)
    annonces = src.analyser_email(Email("users-alertes@pap.fr", "Alerte email : Appartement 3 pièces Paris 18e", HTML_PAP, "", "1"))
    assert len(annonces) == 1
    a = annonces[0]
    assert a.id_source == "439200325"
    assert a.loyer == 1800  # et pas le budget de l'alerte
    assert a.surface == 60 and a.pieces == 3
    assert a.code_postal == "75018"
    assert a.photo == "https://cdn.pap.fr/photos/pap/abc.jpg"


def test_budget_ignore_texte_complet():
    from appartapp import parsing

    texte = ("Votre alerte : Location · appartement · Paris 19e · 1 pièces · budget 761 € "
             "Location appartement · Paris 19e 761 € / mois 1 pièces · 18 m²")
    assert parsing.extraire_prix(texte)[0] == 761


def test_titre_pap_sans_bouton():
    a = SOURCES["pap"](None).analyser_email(Email("users-alertes@pap.fr", "Alerte", HTML_PAP, "", "1"))[0]
    assert a.titre == "3 pièces · 60 m² · Paris 18e"


def _carte_seloger(n: int, prix: str, titre: str, details: str, lieu: str) -> str:
    lien = f"https://click.by.seloger.com/?qs=TOKEN{n}"
    return f"""
<table><tr><td>
  <a href="{lien}a"><img src="https://image.by.seloger.com/lib/photo{n}.jpg" alt="IMG-{n}.jpg"></a>
  <a href="{lien}b">{prix}</a><br><a href="{lien}c">{titre}</a><br>
  <a href="{lien}d">{details}</a><br><a href="{lien}e">{lieu}</a><br>
  <a href="{lien}f">Voir l'annonce</a>
</td></tr></table>"""


HTML_SELOGER = f"""
<html><body>
<a href="https://click.by.seloger.com/?qs=LOGO"><img src="https://image.by.seloger.com/lib/logo.png" alt="seloger_logo"></a>
<p>2 nouvelles annonces pourraient vous intéresser</p>
{_carte_seloger(1, "1 650 €/mois charges comprises", "Appartement T3 Montreuil", "3 pièces · 60 m²", "Croix de Chavaux, Montreuil (93100)")}
{_carte_seloger(2, "820 €/mois charges comprises", "Studio meublé Paris 11", "1 pièce · 18 m²", "Roquette, Paris 11ème (75011)")}
<a href="https://click.by.seloger.com/?qs=DESABO">Se désabonner des offres alternatives →</a>
<a href="https://click.by.seloger.com/?qs=GERER">Gérer mes alertes et abonnements</a>
</body></html>
"""


def test_analyse_email_seloger_liens_opaques(monkeypatch):
    src = SeLoger(None)
    monkeypatch.setattr(src, "_suivre", lambda lien: None)  # pas de réseau dans les tests
    annonces = src.analyser_email(Email("annonces@alertes.seloger.com", "2 nouvelles annonces", HTML_SELOGER, "", "1"))
    assert len(annonces) == 2
    t3, studio = annonces
    assert t3.titre == "Appartement T3 Montreuil"
    assert (t3.loyer, t3.charges_comprises, t3.surface, t3.pieces) == (1650, True, 60, 3)
    assert t3.code_postal == "93100" and t3.ville == "Montreuil"
    assert t3.url == "https://click.by.seloger.com/?qs=TOKEN1f"
    assert t3.photo == "https://image.by.seloger.com/lib/photo1.jpg"
    assert studio.code_postal == "75011" and studio.surface == 18 and studio.meuble is True
    # identifiant stable : le même logement dans un autre e-mail donne le même id
    encore = src.analyser_email(Email("x", "y", HTML_SELOGER.replace("TOKEN", "AUTRE"), "", "2"))
    assert [a.id_source for a in encore] == [t3.id_source, studio.id_source]


def test_seloger_redirection_resolue(monkeypatch):
    src = SeLoger(None)
    monkeypatch.setattr(
        src, "_suivre",
        lambda lien: ("212345678", "https://www.seloger.com/annonces/locations/appartement/montreuil-93/212345678.htm"),
    )
    a = src.analyser_email(Email("x", "y", HTML_SELOGER, "", "1"))[0]
    assert a.id_source == "212345678" and a.url.endswith("212345678.htm")


def test_seloger_nouveau_format_url():
    url = "https://www.seloger.com/annonce/location/ile-de-france/hauts-de-seine-92/la-garenne-colombes-92250/26WYQ5WW93IZ?utm_source=x"
    assert SeLoger(None).identifier(url) == (
        "26WYQ5WW93IZ",
        "https://www.seloger.com/annonce/location/ile-de-france/hauts-de-seine-92/la-garenne-colombes-92250/26WYQ5WW93IZ",
    )


def test_seloger_cartes_connues_sans_redirection(monkeypatch):
    src = SeLoger(None)
    monkeypatch.setattr(src, "_suivre", lambda lien: None)
    premiere = src.analyser_email(Email("x", "y", HTML_SELOGER, "", "1"))
    src.connus = {premiere[0].uid}

    def interdit(lien):
        raise AssertionError("ne doit pas suivre le lien d'une annonce déjà connue")

    monkeypatch.setattr(src, "_suivre", lambda lien: interdit(lien) if "TOKEN1" in lien else None)
    restantes = src.analyser_email(Email("x", "y", HTML_SELOGER, "", "2"))
    assert [a.uid for a in restantes] == [premiere[1].uid]
