"""Une classe par site. Pour ajouter un site, copier une classe et l'enregistrer dans SOURCES."""

from __future__ import annotations

import re

from appartapp.sources.email_alerte import SourceEmail


class LeBonCoin(SourceEmail):
    nom = "leboncoin"
    libelle = "LeBonCoin"
    domaine_expediteur = "leboncoin.fr"
    motif_url = re.compile(r"(?:https?://)?(?:www\.)?leboncoin\.fr/(?:ad/)?locations/(\d{6,})")


class SeLoger(SourceEmail):
    nom = "seloger"
    libelle = "SeLoger"
    domaine_expediteur = "seloger.com"
    motif_url = re.compile(
        r"(?:https?://)?(?:www\.)?seloger\.com/(?:annonces/locations/[^\s\"'?#]*?(\d{6,})\.htm"
        r"|annonce/location/[^\s\"'?#]+/([A-Z0-9]{8,})(?=[?#\"'\s]|$))"
    )
    domaine_suivi = "click.by.seloger.com"


class LogicImmo(SourceEmail):
    nom = "logicimmo"
    libelle = "Logic-Immo"
    domaine_expediteur = "logic-immo.com"
    motif_url = re.compile(
        r"(?:https?://)?(?:www\.)?logic-immo\.com/(?:detail-location-|annonces/location/[^\s\"'?#]*?)([0-9a-fA-F-]{8,}|\d{6,})"
    )


class BienIci(SourceEmail):
    nom = "bienici"
    libelle = "Bien'ici"
    domaine_expediteur = "bienici.com"
    motif_url = re.compile(r"(?:https?://)?(?:www\.)?bienici\.com/annonce/location/[^\s\"'?#]+?/([\w.-]{6,})(?=[?#\"'\s]|$)")


class Pap(SourceEmail):
    nom = "pap"
    libelle = "PAP"
    domaine_expediteur = "pap.fr"
    motif_url = re.compile(r"(?:https?://)?(?:www\.)?pap\.fr/annonces/[\w-]*?-?r(\d{6,})")


class Jinka(SourceEmail):
    nom = "jinka"
    libelle = "Jinka"
    domaine_expediteur = "jinka.fr"
    motif_url = re.compile(r"(?:https?://)?(?:www\.)?jinka\.fr/[^\s\"']*?\bad=(\d{4,})")


SOURCES: dict[str, type[SourceEmail]] = {
    cls.nom: cls for cls in (LeBonCoin, SeLoger, LogicImmo, BienIci, Pap, Jinka)
}
