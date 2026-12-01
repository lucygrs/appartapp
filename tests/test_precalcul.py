"""Teste le calcul des temps jusqu'à Châtelet sur un mini-GTFS fictif."""

from __future__ import annotations

import importlib.util
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("precalcul", RACINE / "scripts" / "precalcul_metro.py")
precalcul = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(precalcul)

FICHIERS = {
    "routes.txt": "route_id,route_short_name,route_type\nL1,1,1\nL7,7,1\nRER,A,2\n",
    "trips.txt": "route_id,trip_id\nL1,t1\nL7,t7\nRER,ta\n",
    "stops.txt": (
        "stop_id,stop_name,stop_lat,stop_lon,parent_station\n"
        "A,Bastille,48.853,2.369,\n"
        "B1,Châtelet,48.858,2.347,\n"
        "B7,Châtelet,48.8585,2.3475,\n"
        "C,Pont Neuf,48.858,2.342,\n"
        "D,Villejuif,48.79,2.36,\n"
        "R,Nation,48.848,2.396,\n"
    ),
    "stop_times.txt": (
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "t1,08:00:00,08:00:00,A,1\n"
        "t1,08:05:00,08:05:30,B1,2\n"
        "t7,08:00:00,08:00:00,D,1\n"
        "t7,08:20:00,08:20:30,C,2\n"
        "t7,08:22:00,08:22:30,B7,3\n"
        "ta,08:00:00,08:00:00,R,1\n"
        "ta,08:03:00,08:03:00,B1,2\n"
    ),
}


def test_calcul(tmp_path: Path):
    gtfs = tmp_path / "gtfs.zip"
    with zipfile.ZipFile(gtfs, "w") as zf:
        for nom, contenu in FICHIERS.items():
            zf.writestr(nom, contenu)
    stations = {s["nom"]: s for s in precalcul.calculer(gtfs, correspondance_min=4, max_min=None)}
    assert stations["Châtelet"]["temps_chatelet_min"] == 0
    assert stations["Châtelet"]["lignes"] == ["1", "7"]  # deux arrêts regroupés
    assert stations["Bastille"]["temps_chatelet_min"] == 6  # départ à départ, arrêt compris
    assert stations["Villejuif"]["temps_chatelet_min"] == 22
    assert "Nation" not in stations  # RER ignoré
