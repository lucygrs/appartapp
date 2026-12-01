from __future__ import annotations

import pytest

from appartapp import parsing


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("Appartement 3 pièces 1 650 € CC", (1650, None, True)),
        ("Loyer 1 500 € + 120 € de charges", (1500, 120, False)),
        ("1.450 € hors charges, charges : 90 €", (1450, 90, False)),
        ("Studio 780 €/mois charges comprises", (780, None, True)),
        ("Studio 780 € par mois", (780, None, None)),
        ("Prix 28 €/m² - loyer 900 € cc", (900, None, True)),
        ("Pas de prix ici", (None, None, None)),
    ],
)
def test_prix(texte, attendu):
    assert parsing.extraire_prix(texte) == attendu


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [("Studio 18 m²", 18), ("T3 de 62,5 m2", 62.5), ("25 €/m² et 40 m²", 40), ("rien", None), ("3 m²", None)],
)
def test_surface(texte, attendu):
    assert parsing.extraire_surface(texte) == attendu


@pytest.mark.parametrize(
    ("texte", "pieces", "chambres"),
    [
        ("Appartement 3 pièces, 2 chambres", 3, 2),
        ("T3 lumineux", 3, None),
        ("Studio meublé", 1, None),
        ("Appartement F2 une chambre", 2, 1),
        ("Bel appartement", None, None),
    ],
)
def test_pieces_chambres(texte, pieces, chambres):
    assert parsing.extraire_pieces(texte) == pieces
    assert parsing.extraire_chambres(texte) == chambres


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [("Studio meublé", True), ("T3 non meublé", False), ("Location vide", False), ("T3", None)],
)
def test_meuble(texte, attendu):
    assert parsing.extraire_meuble(texte) is attendu if attendu is not None else parsing.extraire_meuble(texte) is None


@pytest.mark.parametrize(
    ("texte", "cp", "ville"),
    [
        ("Paris 11e (75011)", "75011", "Paris 11e"),
        ("Appartement Paris 18ème", "75018", "Paris 18e"),
        ("Montreuil (93100)", "93100", "Montreuil"),
        ("Sans lieu", None, None),
    ],
)
def test_localisation(texte, cp, ville):
    assert parsing.extraire_localisation(texte) == (cp, ville)


def test_adresse_et_station():
    assert parsing.extraire_adresse("Situé 12 rue de la Roquette, proche métro Bastille") == "12 rue de la Roquette"
    assert parsing.extraire_station("proche métro Bastille") == "Bastille"


def test_exclusions():
    excl = ["colocation", "sous-location", "courte duree"]
    assert parsing.contient_exclusion("Chambre en COLOCATION", excl) == "colocation"
    assert parsing.contient_exclusion("Location courte durée possible", excl) == "courte duree"
    assert parsing.contient_exclusion("Beau T3 lumineux", excl) is None
