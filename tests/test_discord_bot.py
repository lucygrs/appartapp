"""Tri des annonces par réaction, avec une fausse API Discord."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from appartapp.notifications.discord_bot import API, DiscordBot

MAINTENANT = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def _msg(id_: str, heures: float, embed: bool = True, reactions=None, auteur: str = "bot", webhook: bool = False):
    m = {
        "id": id_,
        "timestamp": (MAINTENANT - timedelta(hours=heures)).isoformat(),
        "author": {"id": "42" if auteur == "bot" else "7"},
        "embeds": [{"title": f"Annonce {id_}", "url": f"https://ex.fr/{id_}", "type": "rich", "footer": {"text": "Source : PAP"}}] if embed else [],
        "reactions": reactions or [],
    }
    if webhook:
        m["webhook_id"] = "99"
    return m


class FausseReponse:
    def __init__(self, donnees, status=200):
        self._donnees, self.status_code = donnees, status

    def json(self):
        return self._donnees

    def raise_for_status(self):
        pass


class FausseSession:
    def __init__(self, messages):
        self.headers: dict[str, str] = {}
        self.messages = messages
        self.appels: list[tuple[str, str, dict | None]] = []

    def request(self, methode, url, timeout=None, **kw):
        self.appels.append((methode, url.replace(API, ""), kw.get("json")))
        if url.endswith("/users/@me"):
            return FausseReponse({"id": "42"})
        if methode == "GET":
            return FausseReponse(self.messages)
        if methode == "POST":
            return FausseReponse({"id": "nouveau"})
        return FausseReponse({}, 204)


def _bot(messages):
    session = FausseSession(messages)
    return DiscordBot("t", "A", "F", 48, 24, session=session, pause_s=0), session


def test_menage():
    messages = [
        _msg("1", 2, reactions=[{"count": 2, "me": True, "emoji": {"name": "❤️"}}]),  # Lucy a réagi → favoris
        _msg("2", 2, reactions=[{"count": 1, "me": True, "emoji": {"name": "❤️"}}]),  # seulement le bot → reste
        _msg("3", 50, reactions=[{"count": 1, "me": True}]),  # > 48 h sans réaction → supprimée
        _msg("4", 30, embed=False),  # récap > 24 h → supprimé
        _msg("5", 10, embed=False),  # récap récent → reste
        _msg("6", 100, auteur="lucy"),  # message de Lucy → jamais touché
        _msg("7", 3, webhook=True, reactions=[{"count": 1, "me": False, "emoji": {"name": "🔥"}}]),  # ancien webhook
    ]
    bot, session = _bot(messages)
    compte = bot.menage(MAINTENANT)
    assert compte == {"favoris": 2, "supprimees": 1, "systeme": 1}
    supprimes = sorted(u.rsplit("/", 1)[1] for m, u, _ in session.appels if m == "DELETE")
    assert supprimes == ["1", "3", "4", "7"]
    favoris = [j for m, u, j in session.appels if m == "POST" and u == "/channels/F/messages"]
    assert [f["embeds"][0]["url"] for f in favoris] == ["https://ex.fr/1", "https://ex.fr/7"]
    assert "type" not in favoris[0]["embeds"][0]
    assert favoris[0]["embeds"][0]["footer"]["text"].endswith("❤️ favori")


def test_annonce_postee_avec_coeur():
    bot, session = _bot([])
    bot._poster({"embeds": [{"title": "x", "url": "https://ex.fr/1"}]})
    bot._poster({"content": "récap"})
    methodes = [(m, u) for m, u, _ in session.appels]
    assert methodes[0] == ("POST", "/channels/A/messages")
    assert methodes[1][0] == "PUT" and methodes[1][1].endswith("/@me")
    assert methodes[2] == ("POST", "/channels/A/messages") and len(methodes) == 3
