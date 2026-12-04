"""Base commune des sources alimentées par les e-mails d'alerte des sites.

Principe : dans chaque e-mail, on repère les liens vers des annonces grâce à une
expression régulière propre au site, puis on remonte dans le HTML jusqu'au « bloc »
qui ne contient que cette annonce. Le texte de ce bloc est analysé par
`appartapp.parsing` (prix, surface, pièces…).
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup, Tag

from appartapp import parsing
from appartapp.models import Annonce
from appartapp.sources.base import Source
from appartapp.sources.gmail import ClientGmail, Email

log = logging.getLogger(__name__)

TEXTE_BLOC_MAX = 700
# Textes de boutons (« Voir l'annonce », « Contacter »…) qui ne font pas un bon titre.
RE_NAVIGATION = re.compile(r"d[ée]sabonn|alerte|g[ée]rer|estimez|d[ée]m[ée]nag|un mail|pause|politique|conditions|confidentialit|cliquez|t[ée]l[ée]charg", re.IGNORECASE)
RE_LOYER = re.compile(r"€\s*(?:/|par)\s*mois|€.{0,15}charges", re.IGNORECASE)
RE_PRIX = re.compile(r"\d\s*(?:€|euros?\b)", re.IGNORECASE)
RE_BOUTON = re.compile(r"\b(voir|contacter|d[ée]couvrir|consulter|en savoir plus|cliquez)\b", re.IGNORECASE)
MOTS_IMAGES_IGNOREES = ("logo", "pixel", "icon", "spacer", "tracking", "open.", "facebook", "twitter", "instagram", "appstore", "googleplay")


class SourceEmail(Source):
    """Source qui lit les alertes e-mail d'un site dans la boîte Gmail dédiée."""

    #: morceau de l'adresse de l'expéditeur (ex. « leboncoin.fr »)
    domaine_expediteur: str = ""
    #: regex sur l'URL (décodée) d'une annonce ; le groupe 1 est l'identifiant
    motif_url: re.Pattern[str] = re.compile(r"$^")
    #: domaine des liens de suivi opaques (ex. « click.by.seloger.com ») ; active le mode « cartes »
    domaine_suivi: str | None = None

    def __init__(self, client: ClientGmail | None, jours: int = 3, dossier_debug: Path | None = None) -> None:
        self.client = client
        self.jours = jours
        self.dossier_debug = dossier_debug

    def recuperer(self) -> list[Annonce]:
        if self.client is None:
            raise RuntimeError("Gmail n'est pas configuré (secrets GMAIL_ADRESSE / GMAIL_MOT_DE_PASSE_APP).")
        emails = self.client.chercher(self.domaine_expediteur, self.jours)
        annonces: dict[str, Annonce] = {}
        for i, mail in enumerate(emails):
            if self.dossier_debug is not None:
                self.dossier_debug.mkdir(parents=True, exist_ok=True)
                (self.dossier_debug / f"{self.nom}_{i:02d}.html").write_text(mail.html or mail.texte, encoding="utf-8")
                self._journal_debug(mail)
            trouvees = self.analyser_email(mail)
            if not trouvees and ("€" in mail.html or "€" in mail.texte):
                log.warning("%s : aucun lien d'annonce reconnu dans « %s »", self.nom, mail.sujet)
            for a in trouvees:
                annonces.setdefault(a.uid, a)
        log.info("%s : %d e-mail(s), %d annonce(s)", self.nom, len(emails), len(annonces))
        if emails and not annonces and any("€" in (m.html or m.texte) for m in emails):
            raise RuntimeError(
                f"{len(emails)} e-mail(s) lus mais aucune annonce reconnue : le format des e-mails a peut-être changé."
            )
        return list(annonces.values())

    def _journal_debug(self, mail: Email) -> None:
        """Affiche dans le log le sujet et les liens de l'e-mail (pour ajuster les motifs d'URL)."""
        log.info("DEBUG %s | de : %s | sujet : %s | html : %d car. | texte : %d car.",
                 self.nom, mail.expediteur, mail.sujet, len(mail.html), len(mail.texte))
        soupe = BeautifulSoup(mail.html, "html.parser") if mail.html else None
        liens = [unquote(str(a["href"]))[:180] for a in soupe.find_all("a", href=True)] if soupe else []
        for lien in list(dict.fromkeys(liens))[:25]:
            log.info("DEBUG   lien : %s", lien)
        if soupe:
            log.info("DEBUG   texte : %s", soupe.get_text(" ", strip=True)[:600])
            if not getattr(self, "_html_journalise", False):  # HTML complet du premier e-mail seulement
                self._html_journalise = True
                for balise in soupe(["style", "head"]):
                    balise.decompose()
                brut = re.sub(r"\s+", " ", str(soupe))
                for i in range(0, len(brut), 3000):
                    log.info("DEBUG   html[%d] : %s", i // 3000, brut[i : i + 3000])

    # --- analyse -----------------------------------------------------------

    def identifier(self, href: str) -> tuple[str, str] | None:
        """Retourne (identifiant, url propre) si le lien pointe vers une annonce."""
        candidat = href
        for _ in range(3):  # liens de suivi : l'URL réelle est souvent encodée dans l'URL
            m = self.motif_url.search(candidat)
            if m:
                return m.group(1), self.url_propre(m)
            decode = unquote(candidat)
            if decode == candidat:
                break
            candidat = decode
        return None

    def url_propre(self, m: re.Match[str]) -> str:
        url = m.group(0)
        return url if url.startswith("http") else "https://" + url.lstrip("/")

    def analyser_email(self, mail: Email) -> list[Annonce]:
        if not mail.html:
            return []
        soupe = BeautifulSoup(mail.html, "html.parser")
        liens: dict[str, tuple[str, list[Tag]]] = {}
        for a in soupe.find_all("a", href=True):
            res = self.identifier(str(a["href"]))
            if res:
                ident, url = res
                liens.setdefault(ident, (url, []))[1].append(a)

        annonces = []
        for ident, (url, ancres) in liens.items():
            bloc = self._bloc(ancres[0], ident)
            texte = bloc.get_text(" ", strip=True)
            textes_liens = [t for a in ancres if (t := a.get_text(" ", strip=True)) and not RE_BOUTON.search(t)]
            titre = max(textes_liens, key=len, default="")
            annonces.append(self.construire(ident, url, titre, texte, self._photo(bloc)))
        if not annonces and self.domaine_suivi:
            annonces = self._analyser_cartes(soupe)
        return annonces

    # --- liens de suivi opaques (SeLoger…) -------------------------------------

    def _ancres_prix(self, noeud: Tag) -> list[Tag]:
        return [
            a for a in noeud.find_all("a", href=True)
            if self.domaine_suivi in str(a["href"]) and RE_LOYER.search(a.get_text(" ", strip=True))
        ]

    def _analyser_cartes(self, soupe: BeautifulSoup) -> list[Annonce]:
        """Les liens ne contiennent pas l'identifiant : on repère chaque « carte » d'annonce par son prix."""
        annonces = []
        for prix in self._ancres_prix(soupe):
            carte: Tag = prix
            while isinstance(carte.parent, Tag) and carte.parent.name not in ("body", "html", "[document]"):
                parent = carte.parent
                if len(self._ancres_prix(parent)) > 1 or len(parent.get_text(" ", strip=True)) > TEXTE_BLOC_MAX:
                    break
                carte = parent
            ancres = [a for a in carte.find_all("a", href=True) if self.domaine_suivi in str(a["href"])]
            bouton = next((a for a in ancres if RE_BOUTON.search(a.get_text(" ", strip=True))), prix)
            lien = str(bouton["href"])
            texte = carte.get_text(" ", strip=True)
            textes = [
                t for a in ancres
                if (t := a.get_text(" ", strip=True)) and not RE_BOUTON.search(t) and not RE_PRIX.search(t)
                and not RE_NAVIGATION.search(t) and not re.search(r"\(\d{5}\)|\bm²|pi[eè]ces?\b", t)
            ]
            titre = max(textes, key=len, default="")
            res = self._suivre(lien)
            if not res and not getattr(self, "_redirection_journalisee", False):
                self._redirection_journalisee = True
                self._journal_redirections(lien)
            annonce = self.construire(res[0] if res else "", res[1] if res else lien, titre, texte, self._photo(carte))
            if not res:  # identifiant stable d'un e-mail à l'autre, tiré des caractéristiques
                a = annonce
                annonce.id_source = "h" + identifiant_texte(f"{a.loyer}|{a.surface}|{a.pieces}|{a.code_postal}|{parsing.normaliser(titre)}")
            annonces.append(annonce)
        return annonces

    def _journal_redirections(self, lien: str) -> None:
        url = lien
        try:
            for _ in range(4):
                r = requests.head(url, allow_redirects=False, timeout=10,
                                  headers={"User-Agent": "AppartAPP/0.1 (alerte personnelle)"})
                cible = r.headers.get("Location", "")
                log.info("%s : HEAD %s -> HTTP %s, Location : %s", self.nom, url[:60], r.status_code, cible[:200])
                if not cible:
                    return
                url = requests.compat.urljoin(url, cible)
        except requests.RequestException as e:
            log.info("%s : erreur %s", self.nom, e)

    def _suivre(self, lien: str) -> tuple[str, str] | None:
        """Suit les redirections du lien de suivi (sans ouvrir la page de l'annonce) pour retrouver son URL."""
        url = lien
        try:
            for _ in range(4):
                r = requests.head(url, allow_redirects=False, timeout=10,
                                  headers={"User-Agent": "AppartAPP/0.1 (alerte personnelle)"})
                cible = r.headers.get("Location")
                if not cible:
                    log.info("%s : redirection non résolue (HTTP %s sur %s)", self.nom, r.status_code, url[:80])
                    return None
                log.debug("%s : redirection vers %s", self.nom, cible[:150])
                res = self.identifier(cible)
                if res:
                    return res
                url = requests.compat.urljoin(url, cible)
        except requests.RequestException as e:
            log.info("%s : redirection non suivie (%s)", self.nom, e)
        return None

    def _ids_dans(self, noeud: Tag) -> set[str]:
        ids = set()
        for a in noeud.find_all("a", href=True):
            res = self.identifier(str(a["href"]))
            if res:
                ids.add(res[0])
        return ids

    def _bloc(self, ancre: Tag, ident: str) -> Tag:
        """Remonte depuis le lien jusqu'au plus grand bloc ne contenant que cette annonce."""
        bloc: Tag = ancre
        while isinstance(bloc.parent, Tag) and bloc.parent.name not in ("body", "html", "[document]"):
            parent = bloc.parent
            if self._ids_dans(parent) - {ident}:
                break
            texte_bloc = bloc.get_text(" ", strip=True)
            if "€" in texte_bloc and len(parent.get_text(" ", strip=True)) > TEXTE_BLOC_MAX:
                break
            bloc = parent
        return bloc

    @staticmethod
    def _photo(bloc: Tag) -> str | None:
        for img in bloc.find_all("img", src=True):
            src = str(img["src"])
            alt = str(img.get("alt", "")).lower()
            if not src.startswith("http") or any(m in src.lower() or m in alt for m in MOTS_IMAGES_IGNOREES):
                continue
            largeur = str(img.get("width", "")).rstrip("px")
            if largeur.isdigit() and int(largeur) < 60:
                continue
            return src
        return None

    def construire(self, ident: str, url: str, titre: str, texte: str, photo: str | None) -> Annonce:
        complet = f"{titre} {texte}"
        loyer, charges, cc = parsing.extraire_prix(complet)
        cp, ville = parsing.extraire_localisation(complet)
        pieces = parsing.extraire_pieces(complet)
        surface = parsing.extraire_surface(complet)
        if not titre.strip():
            morceaux = [f"{pieces} pièce{'s' if pieces > 1 else ''}" if pieces else "Appartement",
                        f"{surface:g} m²" if surface else "", ville or ""]
            titre = " · ".join(m for m in morceaux if m)
        return Annonce(
            source=self.libelle,
            id_source=ident,
            url=url,
            titre=titre.strip()[:200] or "Annonce",
            texte=texte,
            loyer=loyer,
            charges=charges,
            charges_comprises=cc,
            surface=surface,
            pieces=pieces,
            chambres=parsing.extraire_chambres(complet),
            meuble=parsing.extraire_meuble(complet),
            code_postal=cp,
            ville=ville,
            adresse=parsing.extraire_adresse(texte),
            station_mentionnee=parsing.extraire_station(complet),
            photo=photo,
        )


def identifiant_texte(texte: str) -> str:
    return hashlib.sha1(texte.encode()).hexdigest()[:12]
