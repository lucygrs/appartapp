"""Pré-calcule les stations de métro et leur temps de trajet jusqu'à Châtelet.

Données : GTFS d'Île-de-France Mobilités (open data, licence ODbL).
Le résultat est écrit dans data/stations_metro.json et committé dans le repo :
l'application quotidienne n'a donc pas à le recalculer.

Méthode :
  1. on garde les lignes de métro (route_type = 1) ;
  2. pour un échantillon de trajets de chaque ligne, on mesure le temps entre deux arrêts
     consécutifs (médiane) ;
  3. les arrêts de même nom à moins de 500 m sont regroupés en une « station » ;
  4. on calcule le plus court chemin jusqu'à Châtelet / Les Halles (Dijkstra) en ajoutant
     un temps fixe pour chaque correspondance.

Usage :
    python scripts/precalcul_metro.py                  # télécharge le GTFS IDFM
    python scripts/precalcul_metro.py --gtfs IDFM-gtfs.zip
"""

from __future__ import annotations

import argparse
import csv
import heapq
import io
import json
import re
import statistics
import sys
import tempfile
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from appartapp.geo.stations import distance_m  # noqa: E402
from appartapp.parsing import normaliser  # noqa: E402

URL_GTFS = "https://eu.ftp.opendatasoft.com/stif/GTFS/IDFM-gtfs.zip"
DESTINATIONS = {"chatelet", "les halles"}
LIGNE_METRO = re.compile(r"^\d{1,2}(?:bis|b)?$", re.IGNORECASE)
TRAJETS_PAR_LIGNE = 80
DISTANCE_REGROUPEMENT_M = 500


def _secondes(h: str) -> int:
    hh, mm, ss = (int(x) for x in h.split(":"))
    return hh * 3600 + mm * 60 + ss


def _lire(zf: zipfile.ZipFile, nom: str):
    with zf.open(nom) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))


def calculer(gtfs: Path, correspondance_min: float, max_min: float | None) -> list[dict]:
    zf = zipfile.ZipFile(gtfs)

    lignes: dict[str, str] = {}
    for r in _lire(zf, "routes.txt"):
        nom = r.get("route_short_name", "").strip()
        if r.get("route_type") == "1" and LIGNE_METRO.match(nom):
            lignes[r["route_id"]] = nom.upper().replace("BIS", "B")
    print(f"{len(lignes)} lignes de métro : {sorted(set(lignes.values()), key=lambda x: (len(x), x))}")

    trajets: dict[str, str] = {r["trip_id"]: r["route_id"] for r in _lire(zf, "trips.txt") if r["route_id"] in lignes}

    arrets: dict[str, dict] = {}
    for r in _lire(zf, "stops.txt"):
        arrets[r["stop_id"]] = r

    def station_de(stop_id: str) -> str:
        parent = arrets.get(stop_id, {}).get("parent_station") or ""
        return parent if parent in arrets else stop_id

    # Échantillon de trajets par ligne pour limiter la mémoire.
    choisis: dict[str, set[str]] = defaultdict(set)
    passages: dict[str, list[tuple[int, str, int, int]]] = defaultdict(list)
    for r in _lire(zf, "stop_times.txt"):
        trip = r["trip_id"]
        route = trajets.get(trip)
        if route is None:
            continue
        sel = choisis[route]
        if trip not in sel:
            if len(sel) >= TRAJETS_PAR_LIGNE:
                continue
            sel.add(trip)
        passages[trip].append(
            (int(r["stop_sequence"]), r["stop_id"], _secondes(r["arrival_time"]), _secondes(r["departure_time"]))
        )

    durees: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for trip, pts in passages.items():
        ligne = lignes[trajets[trip]]
        pts.sort()
        for (_, s1, _, dep), (_, s2, arr, _) in zip(pts, pts[1:]):
            a, b = station_de(s1), station_de(s2)
            if a != b and arr >= dep:
                durees[(a, b, ligne)].append((arr - dep) / 60)

    # Coordonnées : moyenne des arrêts physiques utilisés.
    utilises = {k for (a, b, _) in durees for k in (a, b)}
    enfants_de: dict[str, list[dict]] = defaultdict(list)
    for s in arrets.values():
        if s.get("parent_station") and s.get("stop_lat"):
            enfants_de[s["parent_station"]].append(s)
    coords: dict[str, tuple[str, float, float]] = {}
    for sid in utilises:
        st = arrets[sid]
        enfants = enfants_de.get(sid, [])
        pts = enfants or [st]
        lat = statistics.fmean(float(p["stop_lat"]) for p in pts)
        lon = statistics.fmean(float(p["stop_lon"]) for p in pts)
        coords[sid] = (st["stop_name"], lat, lon)

    # Regroupement en stations (même nom, proches).
    pole_de: dict[str, int] = {}
    poles: list[dict] = []
    for sid, (nom, lat, lon) in sorted(coords.items()):
        cle = normaliser(nom)
        trouve = next(
            (i for i, p in enumerate(poles) if p["cle"] == cle and distance_m(lat, lon, p["lat"], p["lon"]) < DISTANCE_REGROUPEMENT_M),
            None,
        )
        if trouve is None:
            poles.append({"cle": cle, "nom": nom, "lat": lat, "lon": lon, "membres": [sid], "lignes": set()})
            trouve = len(poles) - 1
        else:
            poles[trouve]["membres"].append(sid)
        pole_de[sid] = trouve

    # Graphe inversé : on part de Châtelet et on remonte.
    inverse: dict[tuple[int, str], list[tuple[tuple[int, str], float]]] = defaultdict(list)
    for (a, b, ligne), ds in durees.items():
        pa, pb = pole_de[a], pole_de[b]
        poles[pa]["lignes"].add(ligne)
        poles[pb]["lignes"].add(ligne)
        if pa != pb:
            inverse[(pb, ligne)].append(((pa, ligne), statistics.median(ds)))
    for i, p in enumerate(poles):
        for l1 in p["lignes"]:
            for l2 in p["lignes"]:
                if l1 != l2:
                    inverse[(i, l2)].append(((i, l1), correspondance_min))

    dist: dict[tuple[int, str], float] = {}
    file: list[tuple[float, tuple[int, str]]] = []
    for i, p in enumerate(poles):
        if p["cle"] in DESTINATIONS:
            for ligne in p["lignes"]:
                file.append((0.0, (i, ligne)))
    if not file:
        raise SystemExit("Station Châtelet introuvable dans le GTFS.")
    heapq.heapify(file)
    while file:
        d, noeud = heapq.heappop(file)
        if noeud in dist:
            continue
        dist[noeud] = d
        for voisin, cout in inverse.get(noeud, []):
            if voisin not in dist:
                heapq.heappush(file, (d + cout, voisin))

    resultat = []
    for i, p in enumerate(poles):
        temps = [dist[(i, l)] for l in p["lignes"] if (i, l) in dist]
        if not temps:
            continue
        t = round(min(temps))
        if max_min is not None and t > max_min:
            continue
        resultat.append(
            {
                "nom": p["nom"],
                "lat": round(p["lat"], 6),
                "lon": round(p["lon"], 6),
                "lignes": sorted(p["lignes"], key=lambda x: (len(x), x)),
                "temps_chatelet_min": t,
            }
        )
    resultat.sort(key=lambda s: (s["temps_chatelet_min"], s["nom"]))
    return resultat


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gtfs", type=Path, help="fichier GTFS déjà téléchargé (sinon téléchargement IDFM)")
    parser.add_argument("--url", default=URL_GTFS)
    parser.add_argument("--correspondance", type=float, default=4.0, help="minutes ajoutées par correspondance")
    parser.add_argument("--max", type=float, default=None, help="ne garder que les stations à ≤ N min (défaut : toutes)")
    parser.add_argument("--sortie", type=Path, default=RACINE / "data" / "stations_metro.json")
    args = parser.parse_args()

    gtfs = args.gtfs
    if gtfs is None:
        import requests

        gtfs = Path(tempfile.gettempdir()) / "IDFM-gtfs.zip"
        print(f"Téléchargement de {args.url}…")
        with requests.get(args.url, stream=True, timeout=300, headers={"User-Agent": "AppartAPP/0.1"}) as r:
            r.raise_for_status()
            with open(gtfs, "wb") as f:
                for bloc in r.iter_content(1 << 20):
                    f.write(bloc)

    stations = calculer(gtfs, args.correspondance, args.max)
    sortie = {
        "genere_le": date.today().isoformat(),
        "source": "GTFS Île-de-France Mobilités (ODbL)",
        "temps_correspondance_min": args.correspondance,
        "stations": stations,
    }
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(json.dumps(sortie, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    proches = sum(s["temps_chatelet_min"] <= 30 for s in stations)
    print(f"{len(stations)} stations écrites dans {args.sortie} ({proches} à ≤ 30 min de Châtelet).")


if __name__ == "__main__":
    main()
