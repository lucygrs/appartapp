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
        self.dernier_envoi: str | None = None  # date du dernier envoi d'annonces
        self.message_vide: str | None = None  # date du dernier « aucune nouvelle annonce »
        self.erreurs_signalees: dict[str, list[str]] = {}  # date -> erreurs déjà postées ce jour-là
        if chemin.exists():
            brut = json.loads(chemin.read_text(encoding="utf-8") or "{}")
            self.derniere_execution = brut.get("derniere_execution")
            self.annonces = brut.get("annonces", {})
            self.dernier_envoi = brut.get("dernier_envoi")
            self.message_vide = brut.get("message_vide")
            self.erreurs_signalees = brut.get("erreurs_signalees", {})

    def deja_envoyee(self, annonce: Annonce) -> bool:
        return annonce.uid in self.annonces

    def doublon_de(self, annonce: Annonce, tol_loyer_pct: float, tol_surface_m2: float) -> str | None:
        """uid d'une annonce déjà envoyée (autre site) qui semble être le même logement."""
        emp = Empreinte.de(annonce)
        for uid, info in self.annonces.items():
            if info.get("source") == annonce.source or info.get("statut") == "ecartee":
                continue
            autre = Empreinte(info.get("loyer"), info.get("surface"), info.get("code_postal"))
            if similaires(emp, autre, tol_loyer_pct, tol_surface_m2):
                return uid
        return None

    def ajouter(self, annonce: Annonce, statut: str = "envoyee") -> None:
        """statut : « envoyee », « doublon » ou « ecartee » (écartée par les filtres : pas réanalysée)."""
        info = {
            "source": annonce.source,
            "url": annonce.url,
            "loyer": annonce.loyer_cc,
            "surface": annonce.surface,
            "code_postal": annonce.code_postal,
            "date": maintenant().date().isoformat(),
            "statut": statut,
        }
        self.annonces[annonce.uid] = info
        if annonce.alias:
            self.annonces[f"{annonce.source}:{annonce.alias}"] = {**info, "alias_de": annonce.uid}
        if statut == "envoyee":
            self.dernier_envoi = info["date"]

    def erreurs_nouvelles(self, erreurs: list[str]) -> list[str]:
        """Ne garde que les erreurs pas encore signalées aujourd'hui (même source = même erreur)."""
        jour = maintenant().date().isoformat()
        deja = set(self.erreurs_signalees.get(jour, []))
        nouvelles = [e for e in erreurs if e.split(" : ")[0] not in deja]
        self.erreurs_signalees = {jour: sorted(deja | {e.split(" : ")[0] for e in erreurs})}
        return nouvelles

    def deja_execute_aujourdhui(self) -> bool:
        return self.derniere_execution == maintenant().date().isoformat()

    def purger(self, jours: int) -> None:
        limite = (maintenant() - timedelta(days=jours)).date().isoformat()
        self.annonces = {k: v for k, v in self.annonces.items() if v.get("date", limite) >= limite}

    def sauvegarder(self) -> None:
        self.derniere_execution = maintenant().date().isoformat()
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        contenu = {
            "derniere_execution": self.derniere_execution,
            "dernier_envoi": self.dernier_envoi,
            "message_vide": self.message_vide,
            "erreurs_signalees": self.erreurs_signalees,
            "annonces": self.annonces,
        }
        self.chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
