"""Extraction des caractéristiques d'une annonce à partir de son texte libre."""

from __future__ import annotations

import re
import unicodedata

ESPACES = "    "


def normaliser(texte: str) -> str:
    """Minuscules, sans accents, espaces simples."""
    sans_accents = unicodedata.normalize("NFKD", texte)
    sans_accents = "".join(c for c in sans_accents if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sans_accents.lower()).strip()


def _nombre(brut: str) -> float:
    propre = brut
    for e in ESPACES:
        propre = propre.replace(e, "")
    propre = propre.replace(".", "").replace(",", ".") if re.search(r"\d\.\d{3}", propre) else propre.replace(",", ".")
    return float(propre)


_MONTANT = r"(\d{1,3}(?:[    .]\d{3})+|\d+)(?:[.,]\d{1,2})?\s*(?:€|euros?\b)"
_RE_MONTANT = re.compile(_MONTANT, re.IGNORECASE)
_RE_CHARGES = [
    re.compile(r"charges?\s*(?:de|:|=)?\s*" + _MONTANT, re.IGNORECASE),
    re.compile(_MONTANT + r"\s*(?:de\s+)?(?:charges|provisions? sur charges)(?!\s*compris)", re.IGNORECASE),
]
_RE_CC = re.compile(r"\b(?:cc|c\.c\.?|charges comprises|ch\. comprises|ttc)\b", re.IGNORECASE)
_RE_HC = re.compile(r"\b(?:hc|h\.c\.?|hors charges?)\b", re.IGNORECASE)


def extraire_prix(texte: str) -> tuple[float | None, float | None, bool | None]:
    """Retourne (loyer, charges, charges_comprises).

    - charges_comprises=True si le texte indique « CC » / « charges comprises ».
    - charges vaut le montant des charges s'il est indiqué séparément.
    """
    charges: float | None = None
    positions_charges: list[tuple[int, int]] = []
    for motif in _RE_CHARGES:
        m = motif.search(texte)
        if m:
            charges = _nombre(m.group(1))
            positions_charges.append(m.span())
            break

    loyer: float | None = None
    for m in _RE_MONTANT.finditer(texte):
        debut, fin = m.span()
        if any(d <= debut < f for d, f in positions_charges):
            continue
        avant = normaliser(texte[max(0, debut - 12) : debut])
        if re.search(r"(budget|max(imum)?|jusqu'a|pass)\W*$", avant):  # critère de l'alerte, pas le loyer
            continue
        suite = texte[fin : fin + 6].lower()
        if re.match(r"/\s*m(?:²|2|\u00b2)", suite.replace(" ", "")):  # prix au m²
            continue
        valeur = _nombre(m.group(1))
        if 150 <= valeur <= 20000:
            loyer = valeur
            break

    if _RE_CC.search(texte):
        comprises: bool | None = True
    elif _RE_HC.search(texte):
        comprises = False
    else:
        comprises = None
    # Charges données séparément sans mention « CC » : on les additionnera.
    if comprises is None and charges is not None:
        comprises = False
    return loyer, charges, comprises


_RE_SURFACE = re.compile(r"(\d{1,4}(?:[.,]\d{1,2})?)\s*m(?:²|2|²|etres? carres?)(?!\s*/)", re.IGNORECASE)


def extraire_surface(texte: str) -> float | None:
    for m in _RE_SURFACE.finditer(texte):
        avant = texte[max(0, m.start() - 2) : m.start()]
        if "€/" in avant:
            continue
        valeur = float(m.group(1).replace(",", "."))
        if 8 <= valeur <= 500:
            return valeur
    return None


def extraire_pieces(texte: str) -> int | None:
    t = normaliser(texte)
    m = re.search(r"\b(\d{1,2})\s*(?:pieces?|p\.)(?=\W|$)", t)
    if m:
        return int(m.group(1))
    m = re.search(r"\b[tf]\s?(\d)\b", t)
    if m:
        return int(m.group(1))
    if re.search(r"\bstudios?\b|\bstudette\b", t):
        return 1
    return None


def extraire_chambres(texte: str) -> int | None:
    t = normaliser(texte)
    m = re.search(r"\b(\d{1,2})\s*(?:chambres?|ch\.)(?=\W|$)", t)
    if m:
        return int(m.group(1))
    if re.search(r"\b(?:une|1)\s+chambre\b", t):
        return 1
    return None


def extraire_meuble(texte: str) -> bool | None:
    t = normaliser(texte)
    if re.search(r"\bnon[- ]meublee?s?\b|\bvide\b", t):
        return False
    if re.search(r"\bmeublee?s?\b", t):
        return True
    return None


_RE_ARRONDISSEMENT = re.compile(r"paris\s*(\d{1,2})\s*(?:e|eme|er|ème|è)?\b", re.IGNORECASE)
_RE_CP = re.compile(r"\b(75\d{3}|9[1-5]\d{3}|77\d{3}|78\d{3})\b")


def extraire_localisation(texte: str) -> tuple[str | None, str | None]:
    """Retourne (code_postal, ville)."""
    m = _RE_CP.search(texte)
    if m:
        cp = m.group(1)
        # La ville est souvent juste avant ou après le code postal.
        apres = re.match(r"\s*\)?\s*([A-ZÀ-Ÿ][\w\-' ÀÂÉÈÊËÎÏÔÛÙÜÇàâéèêëîïôûùüç]{1,40})", texte[m.end() :])
        avant = re.search(r"([A-ZÀ-Ÿ][\w\-' ÀÂÉÈÊËÎÏÔÛÙÜÇàâéèêëîïôûùüç]{1,40}?)\s*\(?\s*$", texte[: m.start()])
        ville = None
        if avant:
            ville = avant.group(1).strip(" -(")
        elif apres:
            ville = apres.group(1).strip()
        if cp.startswith("75"):
            ville = f"Paris {int(cp[3:])}e"
        return cp, ville
    m = _RE_ARRONDISSEMENT.search(normaliser(texte))
    if m:
        arr = int(m.group(1))
        if 1 <= arr <= 20:
            return f"750{arr:02d}", f"Paris {arr}e"
    return None, None


_RE_ADRESSE = re.compile(
    r"\b(?:\d{1,4}\s*(?:bis|ter)?,?\s+)?(?:rue|avenue|av\.|boulevard|bd|place|quai|impasse|allee|allée|passage|cours|square|villa|cite|cité)\s+"
    r"[A-Za-zÀ-ÿ'’\- ]{2,50}",
    re.IGNORECASE,
)


def extraire_adresse(texte: str) -> str | None:
    m = _RE_ADRESSE.search(texte)
    if not m:
        return None
    return m.group(0).strip(" ,.-")


_RE_STATION = re.compile(
    r"(?:m[ée]tro|m°|station)\s*(?:ligne\s*\d+\s*)?:?\s*([A-ZÀ-Ÿ][\w\-'’ ÀÂÉÈÊËÎÏÔÛÙÜÇàâéèêëîïôûùüç]{2,40})",
)


def extraire_station(texte: str) -> str | None:
    """Nom de station cité dans l'annonce (« métro Bastille »), à confirmer avec la liste des stations."""
    m = _RE_STATION.search(texte)
    return m.group(1).strip() if m else None


def contient_exclusion(texte: str, exclusions: list[str]) -> str | None:
    t = normaliser(texte)
    for mot in exclusions:
        if re.search(r"\b" + re.escape(normaliser(mot)) + r"\b", t):
            return mot
    return None
