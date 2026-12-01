"""Interface commune à toutes les sources d'annonces."""

from __future__ import annotations

from abc import ABC, abstractmethod

from appartapp.models import Annonce


class Source(ABC):
    """Une source d'annonces. Chaque site est une sous-classe indépendante."""

    #: identifiant court, utilisé dans criteres.yaml (section « sources »)
    nom: str = ""
    #: nom affiché dans Discord
    libelle: str = ""

    @abstractmethod
    def recuperer(self) -> list[Annonce]:
        """Retourne les annonces récentes. Lève une exception en cas d'échec."""
