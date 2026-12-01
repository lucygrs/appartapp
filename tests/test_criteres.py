from __future__ import annotations

from appartapp.filtres.criteres import meilleure_recherche, verifier
from conftest import annonce


def test_loyer_cc_additionne_les_charges(t3):
    a = annonce(loyer=1700, charges=150, charges_comprises=False, pieces=3, chambres=2)
    assert a.loyer_cc == 1850
    assert verifier(a, t3) is None


def test_loyer_cc_deja_compris(t3):
    a = annonce(loyer=1800, charges=150, charges_comprises=True, chambres=2)
    assert verifier(a, t3) is not None


def test_charges_inconnues_conservees(t3):
    a = annonce(loyer=1600, pieces=3, chambres=2)
    assert a.charges_inconnues
    corr = verifier(a, t3)
    assert corr is not None and corr.certaine


def test_t3_chambres(t3):
    assert verifier(annonce(loyer=1500, charges_comprises=True, pieces=3, chambres=1), t3) is None
    assert verifier(annonce(loyer=1500, charges_comprises=True, pieces=4, chambres=2), t3) is not None


def test_t3_pieces_si_chambres_inconnues(t3):
    assert verifier(annonce(loyer=1500, charges_comprises=True, pieces=3), t3) is not None
    assert verifier(annonce(loyer=1500, charges_comprises=True, pieces=2), t3) is None
    corr = verifier(annonce(loyer=1500, charges_comprises=True), t3)
    assert corr is not None and not corr.certaine


def test_studio_surface(studio):
    assert verifier(annonce(loyer=800, charges_comprises=True, surface=15, pieces=1), studio) is None
    assert verifier(annonce(loyer=800, charges_comprises=True, surface=16, pieces=1), studio) is not None
    assert verifier(annonce(loyer=900, charges_comprises=True, surface=20, pieces=1), studio) is None
    corr = verifier(annonce(loyer=800, charges_comprises=True, pieces=1), studio)
    assert corr is not None and "surface non indiquée" in corr.inconnues


def test_studio_accepte_t2_mais_pas_t3(studio):
    assert verifier(annonce(loyer=840, charges_comprises=True, surface=30, pieces=2), studio) is not None
    assert verifier(annonce(loyer=840, charges_comprises=True, surface=40, pieces=3), studio) is None


def test_loyer_inconnu_ecarte(t3, studio):
    assert meilleure_recherche(annonce(surface=20, pieces=1), [t3, studio]) is None


def test_meilleure_recherche(t3, studio):
    a = annonce(loyer=800, charges_comprises=True, surface=45, pieces=3, chambres=2)
    corr = meilleure_recherche(a, [t3, studio])
    assert corr is not None and corr.recherche.nom == "T3"
    b = annonce(loyer=700, charges_comprises=True, surface=20, pieces=1)
    corr = meilleure_recherche(b, [t3, studio])
    assert corr is not None and corr.recherche.nom == "Studio"
