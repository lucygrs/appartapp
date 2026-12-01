"""Historique des annonces déjà envoyées (fichier JSON committé par l'Action)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from appartapp.filtres.doublons import Empreinte, similaires
from appartapp.models import Annonce

PARIS = ZoneInfo("Europe/Paris")


def maintenant() -> datetime:
    return datetime.now(PARIS)


class Historique:
    def __init__(self, chemin: Path) -> None:
        self.chemin = chemin
        self.derniere_execution: str | None = None
        self.annonces: dict[str, dict] = {}
        if chemin.exists():
            brut = json.loads(chemin.read_text(encoding="utf-8") or "{}")
            self.derniere_execution = brut.get("derniere_execution")
            self.annonces = brut.get("annonces", {})

    def deja_envoyee(self, annonce: Annonce) -> bool:
        return annonce.uid in self.annonces

    def doublon_de(self, annonce: Annonce, tol_loyer_pct: float, tol_surface_m2: float) -> str | None:
        """uid d'une annonce déjà envoyée (autre site) qui semble être le même logement."""
        emp = Empreinte.de(annonce)
        for uid, info in self.annonces.items():
            if info.get("source") == annonce.source:
                continue
            autre = Empreinte(info.get("loyer"), info.get("surface"), info.get("code_postal"))
            if similaires(emp, autre, tol_loyer_pct, tol_surface_m2):
                return uid
        return None

    def ajouter(self, annonce: Annonce) -> None:
        self.annonces[annonce.uid] = {
            "source": annonce.source,
            "url": annonce.url,
            "loyer": annonce.loyer_cc,
            "surface": annonce.surface,
            "code_postal": annonce.code_postal,
            "date": maintenant().date().isoformat(),
        }

    def deja_execute_aujourdhui(self) -> bool:
        return self.derniere_execution == maintenant().date().isoformat()

    def purger(self, jours: int) -> None:
        limite = (maintenant() - timedelta(days=jours)).date().isoformat()
        self.annonces = {k: v for k, v in self.annonces.items() if v.get("date", limite) >= limite}

    def sauvegarder(self) -> None:
        self.derniere_execution = maintenant().date().isoformat()
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        contenu = {"derniere_execution": self.derniere_execution, "annonces": self.annonces}
        self.chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
