"""Point d'entrée : collecte, filtre, déduplique et envoie les annonces sur Discord.

Usage :
    python -m appartapp.main              # exécution normale
    python -m appartapp.main --planifie   # depuis le cron : silencieux s'il n'y a rien de nouveau
    python -m appartapp.main --test       # affiche les résultats sans rien envoyer ni sauvegarder
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter
from pathlib import Path

from appartapp import parsing
from appartapp.config import CONFIG_DEFAUT, HISTORIQUE_DEFAUT, STATIONS_DEFAUT, Config, charger_config, secret
from appartapp.filtres import metro
from appartapp.filtres.criteres import meilleure_recherche
from appartapp.filtres.doublons import Empreinte, similaires
from appartapp.geo.geocodage import Geocodeur
from appartapp.geo.stations import Stations
from appartapp.historique import Historique, maintenant
from appartapp.models import Annonce, InfoMetro, Resultat, Statut
from appartapp.notifications.discord import Discord, construire_embed
from appartapp.notifications.discord_bot import DiscordBot
from appartapp.sources import SOURCES
from appartapp.sources.gmail import ClientGmail

log = logging.getLogger("appartapp")

#: en automatique, heure (Paris) à partir de laquelle on signale une journée sans annonce
HEURE_BILAN_VIDE = 20


def collecter(
    config: Config, client: ClientGmail | None, dossier_debug: Path | None, connus: set[str] | None = None
) -> tuple[list[Annonce], list[str]]:
    annonces: list[Annonce] = []
    erreurs: list[str] = []
    for nom, cls in SOURCES.items():
        if not config.sources.get(nom, False):
            continue
        source = cls(client, jours=config.gmail_jours, dossier_debug=dossier_debug)
        source.connus = connus or set()
        try:
            annonces.extend(source.recuperer())
        except Exception as e:  # une source en panne ne doit pas bloquer les autres
            log.exception("Source %s en échec", nom)
            erreurs.append(f"{source.libelle} : {type(e).__name__} : {e}")
    return annonces, erreurs


def analyser(
    annonce: Annonce, config: Config, stations: Stations | None, geocodeur: Geocodeur
) -> Resultat | None:
    """Applique tous les filtres. Retourne None si l'annonce est écartée."""
    if parsing.contient_exclusion(f"{annonce.titre} {annonce.texte}", config.exclusions):
        return None
    corr = meilleure_recherche(annonce, config.recherches)
    if corr is None:
        return None

    remarques = list(corr.inconnues)
    if annonce.charges_inconnues:
        remarques.append("charges non indiquées : loyer affiché peut-être hors charges")

    if stations is None:
        verdict = metro.Verdict(Statut.A_VERIFIER, InfoMetro(), ["liste des stations absente : règle métro non vérifiée"])
    else:
        point = None
        if annonce.adresse:
            point = geocodeur.adresse(annonce.adresse, annonce.code_postal, annonce.ville)
        if point is None and (annonce.code_postal or annonce.ville):
            point = geocodeur.commune(annonce.code_postal, annonce.ville)
        verdict = metro.evaluer(annonce, point, stations, config.localisation)
    if verdict.statut == Statut.REJETE:
        log.info("Écartée (%s) : %s", ", ".join(verdict.remarques), annonce.url)
        return None

    statut = Statut.A_VERIFIER if (verdict.statut == Statut.A_VERIFIER or corr.inconnues) else Statut.OK
    return Resultat(annonce, corr.recherche.nom, statut, verdict.metro, verdict.remarques + remarques)


def dedupliquer(resultats: list[Resultat], config: Config) -> tuple[list[Resultat], list[Resultat]]:
    """Fusionne les annonces du même logement vues sur plusieurs sites. Retourne (gardées, doublons)."""
    gardes: list[Resultat] = []
    doublons: list[Resultat] = []
    # Les annonces sûres d'abord : en cas de doublon, on garde la plus complète.
    for res in sorted(resultats, key=lambda r: r.statut != Statut.OK):
        emp = Empreinte.de(res.annonce)
        original = next(
            (
                g
                for g in gardes
                if g.annonce.source != res.annonce.source
                and similaires(emp, Empreinte.de(g.annonce), config.tolerance_loyer_pct, config.tolerance_surface_m2)
            ),
            None,
        )
        if original is None:
            gardes.append(res)
        else:
            original.doublons.append(f"[{res.annonce.source}]({res.annonce.url})")
            doublons.append(res)
    return gardes, doublons


def creer_discord(config: Config) -> Discord:
    """Bot si DISCORD_BOT_TOKEN et les salons sont configurés, sinon webhook."""
    token = secret("DISCORD_BOT_TOKEN", False)
    if token and config.salon_annonces_id and config.salon_favoris_id:
        log.info("Discord : envoi par le bot (tri par réaction actif)")
        return DiscordBot(token, config.salon_annonces_id, config.salon_favoris_id,
                          config.suppression_annonce_h, config.suppression_systeme_h)
    log.info("Discord : envoi par le webhook (bot non configuré : jeton %s)", "présent" if token else "absent")
    return Discord(secret("DISCORD_WEBHOOK_URL") or "")


def executer(args: argparse.Namespace) -> int:
    config = charger_config(args.config)
    historique = Historique(args.historique)

    erreurs: list[str] = []
    stations: Stations | None = None
    try:
        stations = Stations.charger(args.stations)
    except FileNotFoundError:
        erreurs.append("Fichier des stations absent : lance le workflow « Pré-calcul des stations de métro ».")

    adresse, mdp = secret("GMAIL_ADRESSE", False), secret("GMAIL_MOT_DE_PASSE_APP", False)
    client = ClientGmail(adresse, mdp, config.gmail_serveur, config.gmail_dossier) if adresse and mdp else None
    try:
        annonces, erreurs_sources = collecter(config, client, args.debug_emails, set(historique.annonces))
    finally:
        if client:
            client.fermer()
    erreurs += erreurs_sources

    geocodeur = Geocodeur()
    resultats: list[Resultat] = []
    vues: set[str] = set()
    for annonce in annonces:
        if annonce.uid in vues or historique.deja_envoyee(annonce):
            continue
        vues.add(annonce.uid)
        if historique.doublon_de(annonce, config.tolerance_loyer_pct, config.tolerance_surface_m2):
            historique.ajouter(annonce, "doublon")  # même logement déjà envoyé depuis un autre site
            continue
        try:
            res = analyser(annonce, config, stations, geocodeur)
        except Exception as e:
            log.exception("Analyse impossible : %s", annonce.url)
            erreurs.append(f"Analyse de {annonce.url} : {e}")
            continue
        if res:
            resultats.append(res)
        else:
            historique.ajouter(annonce, "ecartee")  # pas réanalysée aux prochains lancements

    a_envoyer, doublons = dedupliquer(resultats, config)
    ordre = {r.nom: i for i, r in enumerate(config.recherches)}
    a_envoyer.sort(key=lambda r: (ordre.get(r.recherche, 99), r.statut != Statut.OK, r.annonce.loyer_cc or 0))
    couleurs = {r.nom: r.couleur for r in config.recherches}
    compte = Counter(r.recherche for r in a_envoyer)
    par_recherche = {r.nom: compte.get(r.nom, 0) for r in config.recherches}
    nb_a_verifier = sum(r.statut == Statut.A_VERIFIER for r in a_envoyer)
    log.info("%d annonces collectées, %d nouvelles retenues, %d doublons", len(annonces), len(a_envoyer), len(doublons))

    if args.test:
        for res in a_envoyer:
            embed = construire_embed(res, couleurs.get(res.recherche, 0))
            print(f"- {embed['title']} | {embed['url']}")
            for champ in embed["fields"]:
                print(f"    {champ['name']} : {champ['value']}".replace("\n", " / "))
        print(f"Récap : {len(a_envoyer)} annonce(s) {par_recherche}, erreurs : {erreurs}")
        return 0

    discord = creer_discord(config)
    if isinstance(discord, DiscordBot):
        try:
            discord.menage()
        except Exception as e:
            log.exception("Ménage Discord échoué")
            erreurs.append(f"Bot Discord : {type(e).__name__} : {e}")
    aujourdhui = maintenant().date().isoformat()
    if a_envoyer or not args.planifie:
        discord.recap(len(a_envoyer), par_recherche, nb_a_verifier)
    elif (maintenant().hour >= HEURE_BILAN_VIDE and historique.dernier_envoi != aujourdhui
          and historique.message_vide != aujourdhui):
        discord.recap(0, par_recherche, 0)  # au plus une fois par jour, le soir
        historique.message_vide = aujourdhui
    for res in a_envoyer:
        try:
            discord.annonce(res, couleurs.get(res.recherche, 0))
        except Exception as e:
            log.exception("Envoi Discord échoué")
            erreurs.append(f"Envoi de {res.annonce.url} : {e}")
            continue  # pas ajoutée à l'historique : elle sera retentée au prochain lancement
        historique.ajouter(res.annonce)
    for res in doublons:
        historique.ajouter(res.annonce, "doublon")
    # En automatique, une même erreur n'est signalée qu'une fois par jour.
    discord.erreurs(historique.erreurs_nouvelles(erreurs) if args.planifie else erreurs)

    historique.purger(config.conservation_jours)
    historique.sauvegarder()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Alerte d'annonces de location vers Discord")
    parser.add_argument("--planifie", action="store_true", help="exécution par le cron : rien n'est posté s'il n'y a rien de nouveau")
    parser.add_argument("--test", action="store_true", help="n'envoie rien et ne sauvegarde pas l'historique")
    parser.add_argument("--debug-emails", type=Path, default=None, help="enregistre le HTML des e-mails lus dans ce dossier")
    parser.add_argument("--config", type=Path, default=CONFIG_DEFAUT)
    parser.add_argument("--stations", type=Path, default=STATIONS_DEFAUT)
    parser.add_argument("--historique", type=Path, default=HISTORIQUE_DEFAUT)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s : %(message)s")
    return executer(args)


if __name__ == "__main__":
    sys.exit(main())
