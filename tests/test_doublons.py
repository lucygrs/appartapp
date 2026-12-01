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
