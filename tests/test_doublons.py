from __future__ import annotations

from pathlib import Path

from appartapp.filtres.doublons import Empreinte, similaires
from appartapp.historique import Historique
from conftest import annonce


def test_similaires():
    a = Empreinte(1500, 60, "75011")
    assert similaires(a, Empreinte(1530, 61, "75011"), 3, 2)
    assert not similaires(a, Empreinte(1600, 60, "75011"), 3, 2)
    assert not similaires(a, Empreinte(1500, 60, "75012"), 3, 2)
    assert not similaires(a, Empreinte(1500, None, "75011"), 3, 2)


def test_historique(tmp_path: Path):
    chemin = tmp_path / "h.json"
    h = Historique(chemin)
    a = annonce(source="SeLoger", id_source="42", loyer=1500, charges_comprises=True, surface=60, code_postal="75011")
    assert not h.deja_envoyee(a)
    h.ajouter(a)
    h.sauvegarder()

    h2 = Historique(chemin)
    assert h2.deja_envoyee(a)
    assert h2.deja_execute_aujourdhui()
    meme_logement = annonce(source="PAP", id_source="7", loyer=1510, charges_comprises=True, surface=59, code_postal="75011")
    assert h2.doublon_de(meme_logement, 3, 2) == "SeLoger:42"


def test_erreurs_signalees_une_fois_par_jour(tmp_path: Path):
    h = Historique(tmp_path / "h.json")
    assert h.erreurs_nouvelles(["SeLoger : 28 e-mails lus"]) == ["SeLoger : 28 e-mails lus"]
    assert h.erreurs_nouvelles(["SeLoger : 30 e-mails lus", "PAP : panne"]) == ["PAP : panne"]


def test_annonce_ecartee_pas_un_doublon(tmp_path: Path):
    h = Historique(tmp_path / "h.json")
    ecartee = annonce(source="SeLoger", id_source="1", loyer=1500, charges_comprises=True, surface=60, code_postal="75011")
    h.ajouter(ecartee, "ecartee")
    assert h.deja_envoyee(ecartee)  # pas réanalysée
    autre = annonce(source="PAP", id_source="2", loyer=1500, charges_comprises=True, surface=60, code_postal="75011")
    assert h.doublon_de(autre, 3, 2) is None


def test_alias(tmp_path: Path):
    h = Historique(tmp_path / "h.json")
    a = annonce(source="SeLoger", id_source="26ABCDEFGH", alias="h123")
    h.ajouter(a)
    assert "SeLoger:h123" in h.annonces and h.dernier_envoi is not None
