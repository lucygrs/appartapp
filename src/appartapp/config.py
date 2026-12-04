"""Chargement de la configuration YAML et des secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

RACINE = Path(__file__).resolve().parents[2]
CONFIG_DEFAUT = RACINE / "config" / "criteres.yaml"
STATIONS_DEFAUT = RACINE / "data" / "stations_metro.json"
HISTORIQUE_DEFAUT = RACINE / "data" / "historique.json"


@dataclass(frozen=True)
class Recherche:
    nom: str
    couleur: int
    loyer_max_cc: float
    surface_min: float | None = None
    chambres_min: int | None = None
    pieces_min_si_chambres_inconnues: int | None = None
    pieces_max: int | None = None


@dataclass(frozen=True)
class Localisation:
    marche_max_m: float = 400
    facteur_detour: float = 1.3
    temps_max_chatelet_min: float = 30
    rayon_commune_km: float = 2.5


@dataclass(frozen=True)
class Config:
    recherches: list[Recherche]
    localisation: Localisation
    exclusions: list[str]
    tolerance_loyer_pct: float
    tolerance_surface_m2: float
    conservation_jours: int
    gmail_serveur: str
    gmail_dossier: str
    gmail_jours: int
    sources: dict[str, bool] = field(default_factory=dict)
    salon_annonces_id: str = ""
    salon_favoris_id: str = ""
    suppression_annonce_h: float = 48
    suppression_systeme_h: float = 24


def _couleur(valeur: str | int) -> int:
    if isinstance(valeur, int):
        return valeur
    return int(valeur.lstrip("#"), 16)


def charger_config(chemin: Path = CONFIG_DEFAUT) -> Config:
    with open(chemin, encoding="utf-8") as f:
        brut: dict[str, Any] = yaml.safe_load(f)

    recherches = [
        Recherche(
            nom=r["nom"],
            couleur=_couleur(r.get("couleur", "#95A5A6")),
            loyer_max_cc=float(r["loyer_max_cc"]),
            surface_min=r.get("surface_min"),
            chambres_min=r.get("chambres_min"),
            pieces_min_si_chambres_inconnues=r.get("pieces_min_si_chambres_inconnues"),
            pieces_max=r.get("pieces_max"),
        )
        for r in brut["recherches"]
    ]
    loc = brut.get("localisation", {})
    doublons = brut.get("doublons", {})
    gmail = brut.get("gmail", {})
    discord = brut.get("discord") or {}
    return Config(
        recherches=recherches,
        localisation=Localisation(**loc),
        exclusions=list(brut.get("exclusions", [])),
        tolerance_loyer_pct=float(doublons.get("tolerance_loyer_pct", 3)),
        tolerance_surface_m2=float(doublons.get("tolerance_surface_m2", 2)),
        conservation_jours=int(brut.get("historique", {}).get("conservation_jours", 120)),
        gmail_serveur=gmail.get("serveur", "imap.gmail.com"),
        gmail_dossier=gmail.get("dossier", "INBOX"),
        gmail_jours=int(gmail.get("jours_recherche", 3)),
        sources={k: bool(v) for k, v in brut.get("sources", {}).items()},
        salon_annonces_id=str(discord.get("salon_annonces_id") or ""),
        salon_favoris_id=str(discord.get("salon_favoris_id") or ""),
        suppression_annonce_h=float(discord.get("suppression_annonce_h", 48)),
        suppression_systeme_h=float(discord.get("suppression_systeme_h", 24)),
    )


def secret(nom: str, obligatoire: bool = True) -> str | None:
    """Lit un secret depuis les variables d'environnement (GitHub Secrets)."""
    valeur = os.environ.get(nom, "").strip()
    if not valeur and obligatoire:
        raise RuntimeError(f"Le secret {nom} n'est pas défini.")
    return valeur or None
