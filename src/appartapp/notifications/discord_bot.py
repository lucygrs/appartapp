"""Envoi et tri des annonces avec un bot Discord.

Le bot poste chaque annonce dans #annonces et y ajoute ❤️. À chaque lancement :
- une annonce qui a reçu une réaction (n'importe laquelle) est déplacée dans #favoris ;
- une annonce sans réaction est supprimée après `suppression_annonce_h` heures ;
- les messages de récap et d'erreur sont supprimés après `suppression_systeme_h` heures.
Seuls les messages du bot ou du webhook sont touchés, jamais les tiens.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import requests

from appartapp.notifications.discord import Discord

log = logging.getLogger(__name__)

API = "https://discord.com/api/v10"
COEUR = "❤️"
PAGES_MAX = 5  # 5 × 100 derniers messages


def _date(message: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(message["timestamp"])


def _a_une_reaction(message: dict[str, Any]) -> bool:
    """Vrai si quelqu'un d'autre que le bot a réagi."""
    return any(r.get("count", 0) - (1 if r.get("me") else 0) > 0 for r in message.get("reactions", []))


class DiscordBot(Discord):
    def __init__(
        self,
        token: str,
        salon_annonces: str,
        salon_favoris: str,
        suppression_annonce_h: float = 48,
        suppression_systeme_h: float = 24,
        session: requests.Session | None = None,
        pause_s: float = 0.6,
    ) -> None:
        super().__init__("", session=session, pause_s=pause_s)
        self.session.headers["Authorization"] = f"Bot {token}"
        self.session.headers["User-Agent"] = "DiscordBot (https://github.com/lucygrs/appartapp, 0.1)"
        self.salon_annonces = salon_annonces
        self.salon_favoris = salon_favoris
        self.suppression_annonce = timedelta(hours=suppression_annonce_h)
        self.suppression_systeme = timedelta(hours=suppression_systeme_h)
        self._moi: str | None = None

    # --- envoi -----------------------------------------------------------------

    def _poster(self, charge: dict[str, Any]) -> None:
        msg = self._requete("POST", f"{API}/channels/{self.salon_annonces}/messages", json=charge).json()
        if charge.get("embeds") and charge["embeds"][0].get("url"):  # une annonce : on propose le cœur
            self._requete("PUT", f"{API}/channels/{self.salon_annonces}/messages/{msg['id']}/reactions/{quote(COEUR)}/@me")

    # --- tri -------------------------------------------------------------------

    def _id_bot(self) -> str:
        if self._moi is None:
            self._moi = str(self._requete("GET", f"{API}/users/@me").json()["id"])
        return self._moi

    def _messages(self, salon: str) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        avant: str | None = None
        for _ in range(PAGES_MAX):
            params: dict[str, Any] = {"limit": 100}
            if avant:
                params["before"] = avant
            page = self._requete("GET", f"{API}/channels/{salon}/messages", params=params).json()
            messages += page
            if len(page) < 100:
                break
            avant = page[-1]["id"]
        return messages

    def _supprimer(self, salon: str, message_id: str) -> None:
        try:
            self._requete("DELETE", f"{API}/channels/{salon}/messages/{message_id}")
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code != 404:  # déjà supprimé : rien à faire
                raise

    def menage(self, maintenant: datetime | None = None) -> dict[str, int]:
        """Déplace les annonces avec réaction vers #favoris et supprime les anciennes. Retourne les compteurs."""
        maintenant = maintenant or datetime.now(timezone.utc)
        moi = self._id_bot()
        compte = {"favoris": 0, "supprimees": 0, "systeme": 0}
        for m in self._messages(self.salon_annonces):
            # On ne touche qu'aux messages de l'app : le bot lui-même ou le webhook d'avant.
            if not (m.get("webhook_id") or m.get("author", {}).get("id") == moi):
                continue
            embeds = [e for e in m.get("embeds", []) if e.get("url")]
            age = maintenant - _date(m)
            if embeds and _a_une_reaction(m):
                favori = dict(embeds[0])
                pied = favori.get("footer", {}).get("text", "")
                favori["footer"] = {"text": f"{pied} · ❤️ favori".strip(" ·")}
                favori.pop("type", None)
                self._requete("POST", f"{API}/channels/{self.salon_favoris}/messages", json={"embeds": [favori]})
                self._supprimer(self.salon_annonces, m["id"])
                compte["favoris"] += 1
            elif embeds and age > self.suppression_annonce:
                self._supprimer(self.salon_annonces, m["id"])
                compte["supprimees"] += 1
            elif not embeds and age > self.suppression_systeme:
                self._supprimer(self.salon_annonces, m["id"])
                compte["systeme"] += 1
        log.info("Ménage Discord : %s", compte)
        return compte
