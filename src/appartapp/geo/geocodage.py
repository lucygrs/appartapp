"""Géocodage via le service public de la Géoplateforme (ex-API Adresse, gratuit, sans clé)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import requests

log = logging.getLogger(__name__)

URLS = [
    "https://data.geopf.fr/geocodage/search",
    "https://api-adresse.data.gouv.fr/search/",
]
USER_AGENT = "AppartAPP/0.1 (alerte personnelle de recherche de logement)"

# Centres approximatifs des arrondissements (hors bois), pour éviter un appel réseau.
CENTRES_PARIS: dict[int, tuple[float, float]] = {
    1: (48.8625, 2.3364), 2: (48.8683, 2.3428), 3: (48.8630, 2.3601), 4: (48.8543, 2.3576),
    5: (48.8445, 2.3497), 6: (48.8491, 2.3328), 7: (48.8562, 2.3122), 8: (48.8727, 2.3125),
    9: (48.8770, 2.3375), 10: (48.8761, 2.3607), 11: (48.8590, 2.3800), 12: (48.8400, 2.3880),
    13: (48.8283, 2.3623), 14: (48.8292, 2.3266), 15: (48.8401, 2.2932), 16: (48.8570, 2.2750),
    17: (48.8873, 2.3067), 18: (48.8925, 2.3484), 19: (48.8871, 2.3848), 20: (48.8634, 2.4012),
}


@dataclass(frozen=True)
class Point:
    lat: float
    lon: float
    precis: bool  # True = numéro de rue trouvé


class Geocodeur:
    def __init__(self, session: requests.Session | None = None, delai_s: float = 0.2) -> None:
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.delai_s = delai_s
        self._cache: dict[tuple[str, str | None, str | None], Point | None] = {}

    def _appel(self, params: dict[str, str]) -> dict | None:
        for url in URLS:
            try:
                time.sleep(self.delai_s)
                r = self.session.get(url, params=params, timeout=15)
                r.raise_for_status()
                return r.json()
            except (requests.RequestException, ValueError) as e:
                log.warning("Géocodage échoué sur %s : %s", url, e)
        return None

    def adresse(self, adresse: str, code_postal: str | None, ville: str | None) -> Point | None:
        cle = (adresse, code_postal, ville)
        if cle not in self._cache:
            q = " ".join(x for x in (adresse, code_postal, None if (ville or "").startswith("Paris") else ville) if x)
            params = {"q": q, "limit": "1"}
            if code_postal:
                params["postcode"] = code_postal
            rep = self._appel(params)
            point = None
            if rep and rep.get("features"):
                f = rep["features"][0]
                lon, lat = f["geometry"]["coordinates"]
                prop = f.get("properties", {})
                if prop.get("score", 0) >= 0.5:
                    point = Point(lat, lon, prop.get("type") == "housenumber")
            self._cache[cle] = point
        return self._cache[cle]

    def commune(self, code_postal: str | None, ville: str | None) -> Point | None:
        if code_postal and code_postal.startswith("75"):
            arr = int(code_postal[3:]) if code_postal[3:].isdigit() else 0
            if arr in CENTRES_PARIS:
                return Point(*CENTRES_PARIS[arr], precis=False)
        cle = ("", code_postal, ville)
        if cle not in self._cache:
            q = ville or code_postal
            point = None
            if q:
                params = {"q": q, "type": "municipality", "limit": "1"}
                if code_postal:
                    params["postcode"] = code_postal
                rep = self._appel(params)
                if rep and rep.get("features"):
                    lon, lat = rep["features"][0]["geometry"]["coordinates"]
                    point = Point(lat, lon, precis=False)
            self._cache[cle] = point
        return self._cache[cle]
