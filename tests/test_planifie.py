"""Lancements automatiques fréquents : rien n'est posté s'il n'y a rien de nouveau."""

from __future__ import annotations

from pathlib import Path

import pytest

from appartapp import main as appli


class FauxDiscord:
    messages: list[str] = []

    def __init__(self, *a, **k):
        pass

    def recap(self, total, par_recherche, a_verifier):
        FauxDiscord.messages.append(f"recap {total}")

    def annonce(self, res, couleur):
        FauxDiscord.messages.append("annonce")

    def erreurs(self, erreurs):
        if erreurs:
            FauxDiscord.messages.append("erreurs " + "|".join(erreurs))


@pytest.fixture
def lancer(monkeypatch, tmp_path: Path):
    FauxDiscord.messages = []
    monkeypatch.setattr(appli, "Discord", FauxDiscord)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://exemple.invalid/webhook")
    monkeypatch.delenv("GMAIL_ADRESSE", raising=False)
    monkeypatch.setattr(appli, "collecter", lambda *a, **k: ([], ["SeLoger : panne"]))

    def _lancer(*args: str, heure: int = 10) -> list[str]:
        monkeypatch.setattr(appli, "maintenant", lambda: __import__("datetime").datetime(2026, 12, 4, heure, 0))
        FauxDiscord.messages = []
        appli.main([*args, "--historique", str(tmp_path / "h.json")])
        return FauxDiscord.messages

    return _lancer


def test_automatique_silencieux_sans_nouveaute(lancer):
    assert lancer("--planifie") == ["erreurs SeLoger : panne"]
    assert lancer("--planifie") == []  # même erreur : pas répétée
    assert lancer("--planifie", heure=20) == ["recap 0"]  # bilan du soir, une fois
    assert lancer("--planifie", heure=21) == []


def test_lancement_manuel_toujours_un_message(lancer):
    assert lancer() == ["recap 0", "erreurs SeLoger : panne"]
