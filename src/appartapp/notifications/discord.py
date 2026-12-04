"""Envoi des annonces sur un salon Discord via webhook."""

from __future__ import annotations

import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Any

import requests

from appartapp.models import Resultat, Statut

log = logging.getLogger(__name__)

COULEUR_ERREUR = 0xE74C3C


def _euros(valeur: float | None) -> str:
    if valeur is None:
        return "?"
    return f"{valeur:,.0f} €".replace(",", " ")


def _oui_non(valeur: bool | None) -> str:
    return {True: "Meublé", False: "Non meublé", None: "Non précisé"}[valeur]


def construire_embed(res: Resultat, couleur: int) -> dict[str, Any]:
    a, m = res.annonce, res.metro
    a_verifier = res.statut == Statut.A_VERIFIER
    titre = ("⚠️ À vérifier · " if a_verifier else "") + f"[{res.recherche}] {a.titre}"

    loyer = _euros(a.loyer_cc)
    if a.charges_inconnues:
        loyer += " (charges non indiquées)"
    elif not a.charges_comprises and a.charges is not None:
        loyer += f" ({_euros(a.loyer)} + {_euros(a.charges)} de charges)"

    pieces = []
    if a.pieces is not None:
        pieces.append(f"{a.pieces} pièce{'s' if a.pieces > 1 else ''}")
    if a.chambres is not None:
        pieces.append(f"{a.chambres} chambre{'s' if a.chambres > 1 else ''}")

    if m.station:
        metro = f"{m.station}"
        if m.lignes:
            metro += f" (ligne{'s' if len(m.lignes) > 1 else ''} {', '.join(m.lignes)})"
        metro += f"\n🚶 {m.distance_marche_m} m à pied" if m.distance_marche_m is not None else "\n🚶 distance à vérifier"
        if m.temps_chatelet_min is not None:
            metro += f"\n🚇 ≈ {m.temps_chatelet_min} min jusqu'à Châtelet"
    else:
        metro = "Inconnue"

    champs = [
        {"name": "Recherche", "value": res.recherche, "inline": True},
        {"name": "Loyer CC", "value": loyer, "inline": True},
        {"name": "Surface", "value": f"{a.surface:g} m²" if a.surface else "?", "inline": True},
        {"name": "Pièces", "value": " · ".join(pieces) or "?", "inline": True},
        {"name": "Ameublement", "value": _oui_non(a.meuble), "inline": True},
        {"name": "Lieu", "value": a.ville or a.code_postal or "?", "inline": True},
        {"name": "Métro le plus proche", "value": metro, "inline": False},
    ]
    remarques = list(res.remarques)
    if res.doublons:
        remarques.append("aussi publiée sur : " + ", ".join(res.doublons))
    if remarques:
        champs.append({"name": "⚠️ À vérifier" if a_verifier else "Remarques", "value": "\n".join(f"• {r}" for r in remarques)[:1024], "inline": False})

    embed: dict[str, Any] = {
        "title": titre[:256],
        "url": a.url,
        "color": couleur,
        "fields": champs,
        "footer": {"text": f"Source : {a.source}" + (" · 🟠 à vérifier" if a_verifier else "")},
    }
    if a.photo:
        embed["image"] = {"url": a.photo}
    return embed


class Discord:
    def __init__(self, webhook: str, session: requests.Session | None = None, pause_s: float = 1.0) -> None:
        self.webhook = webhook
        self.session = session or requests.Session()
        self.pause_s = pause_s

    def _requete(self, methode: str, url: str, **kwargs: Any) -> requests.Response:
        for _ in range(5):
            r = self.session.request(methode, url, timeout=20, **kwargs)
            if r.status_code == 429:  # limite de débit : on attend ce que Discord demande
                attente = float(r.json().get("retry_after", 2))
                time.sleep(attente)
                continue
            r.raise_for_status()
            time.sleep(self.pause_s)
            return r
        raise RuntimeError("Discord refuse les messages (trop de requêtes).")

    def _poster(self, charge: dict[str, Any]) -> None:
        self._requete("POST", self.webhook, json=charge)

    def recap(self, total: int, par_recherche: dict[str, int], a_verifier: int) -> None:
        if total == 0:
            self._poster({"content": "🏠 Aucune nouvelle annonce aujourd'hui."})
            return
        detail = ", ".join(f"{nom} : {n}" for nom, n in par_recherche.items())
        heure = datetime.now(ZoneInfo("Europe/Paris")).strftime("%Hh%M")
        texte = f"🏠 **{total} nouvelle{'s' if total > 1 else ''} annonce{'s' if total > 1 else ''}** · {heure} ({detail})"
        if a_verifier:
            texte += f"\n⚠️ dont {a_verifier} à vérifier (adresse imprécise ou info manquante)"
        self._poster({"content": texte})

    def annonce(self, res: Resultat, couleur: int) -> None:
        self._poster({"embeds": [construire_embed(res, couleur)]})

    def erreurs(self, erreurs: list[str]) -> None:
        if not erreurs:
            return
        description = "\n".join(f"• {e}" for e in erreurs)[:4000]
        self._poster({"embeds": [{"title": "❌ Problèmes pendant la collecte", "description": description, "color": COULEUR_ERREUR}]})
