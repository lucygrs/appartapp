"""Lecture des e-mails d'alerte dans une boîte Gmail dédiée (IMAP + mot de passe d'application)."""

from __future__ import annotations

import email
import imaplib
from dataclasses import dataclass
from datetime import date, timedelta
from email.header import decode_header, make_header
from email.message import Message

MOIS_IMAP = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass
class Email:
    expediteur: str
    sujet: str
    html: str
    texte: str
    message_id: str


def _decoder(valeur: str | None) -> str:
    if not valeur:
        return ""
    return str(make_header(decode_header(valeur)))


def _corps(msg: Message) -> tuple[str, str]:
    html, texte = "", ""
    for partie in msg.walk() if msg.is_multipart() else [msg]:
        if partie.get_content_maintype() == "multipart":
            continue
        if partie.get("Content-Disposition", "").startswith("attachment"):
            continue
        charge = partie.get_payload(decode=True)
        if not isinstance(charge, bytes):
            continue
        contenu = charge.decode(partie.get_content_charset() or "utf-8", errors="replace")
        if partie.get_content_type() == "text/html" and not html:
            html = contenu
        elif partie.get_content_type() == "text/plain" and not texte:
            texte = contenu
    return html, texte


class ClientGmail:
    """Client IMAP minimal, partagé par toutes les sources « e-mail »."""

    def __init__(self, adresse: str, mot_de_passe: str, serveur: str = "imap.gmail.com", dossier: str = "INBOX") -> None:
        self.adresse = adresse
        self.mot_de_passe = mot_de_passe
        self.serveur = serveur
        self.dossier = dossier
        self._imap: imaplib.IMAP4_SSL | None = None

    def _connexion(self) -> imaplib.IMAP4_SSL:
        if self._imap is None:
            imap = imaplib.IMAP4_SSL(self.serveur)
            imap.login(self.adresse, self.mot_de_passe)
            imap.select(f'"{self.dossier}"', readonly=True)
            self._imap = imap
        return self._imap

    def chercher(self, domaine_expediteur: str, jours: int) -> list[Email]:
        """E-mails reçus depuis `jours` jours dont l'expéditeur contient `domaine_expediteur`."""
        imap = self._connexion()
        depuis = date.today() - timedelta(days=jours)
        # FROM : alerte reçue directement ; TEXT : alerte transférée depuis une autre boîte.
        critere = (
            f'(SINCE "{depuis.day:02d}-{MOIS_IMAP[depuis.month - 1]}-{depuis.year}" '
            f'OR FROM "{domaine_expediteur}" TEXT "{domaine_expediteur}")'
        )
        statut, donnees = imap.search(None, critere)
        if statut != "OK":
            raise RuntimeError(f"Recherche IMAP échouée : {statut}")
        resultats: list[Email] = []
        for num in donnees[0].split():
            statut, contenu = imap.fetch(num, "(BODY.PEEK[])")
            if statut != "OK" or not contenu or not isinstance(contenu[0], tuple):
                continue
            msg = email.message_from_bytes(contenu[0][1])
            html, texte = _corps(msg)
            resultats.append(
                Email(
                    expediteur=_decoder(msg.get("From")),
                    sujet=_decoder(msg.get("Subject")),
                    html=html,
                    texte=texte,
                    message_id=msg.get("Message-ID", ""),
                )
            )
        return resultats

    def fermer(self) -> None:
        if self._imap is not None:
            try:
                self._imap.logout()
            finally:
                self._imap = None
