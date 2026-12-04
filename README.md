# AppartAPP

Toutes les 10 minutes, AppartAPP récupère les nouvelles annonces de location
qui correspondent à tes deux recherches, les filtre (loyer charges comprises, surface, pièces,
proximité du métro), retire les doublons et les envoie dans le salon Discord **#annonces**.
Tout tourne gratuitement sur GitHub Actions.

| Recherche | Critères |
|---|---|
| **T3** (bleu) | 2 chambres min. (ou 3 pièces si les chambres ne sont pas indiquées), ≤ 1 800 € CC |
| **Studio** (vert) | ≥ 16 m², ≤ 850 € CC, studio / T1 / T2 |
| **Les deux** | métro à ≤ 5 min à pied (≈ 400 m) ; en banlieue, cette station doit être à ≤ 30 min de Châtelet en métro |

---

## Comment ça marche

```
Sites d'annonces ──(alertes e-mail)──▶ Gmail dédiée ──(IMAP)──▶ AppartAPP ──(webhook)──▶ Discord #annonces
```

LeBonCoin, SeLoger, Logic-Immo, Bien'ici, PAP et Jinka n'ont **pas d'API publique** et
bloquent les robots (et les serveurs de GitHub). On ne contourne rien : tu crées des
**alertes e-mail** sur chaque site, envoyées vers une adresse Gmail réservée à ça, et
l'application lit ces e-mails une fois par jour.

Pour chaque annonce :

1. **Extraction** : loyer, charges, surface, pièces, chambres, meublé, ville, photo.
2. **Exclusions** : colocation, sous-location, courte durée… (liste modifiable).
3. **Critères** : loyer **charges comprises** (loyer + charges si elles sont séparées ;
   si les charges ne sont pas indiquées, l'annonce est gardée et signalée).
4. **Métro** : l'adresse est géolocalisée (service public de la Géoplateforme, gratuit),
   puis comparée aux stations pré-calculées dans `data/stations_metro.json`.
   - adresse précise → règle appliquée strictement ;
   - seulement un quartier ou une ville → **⚠️ à vérifier**, avec la station probable ;
   - ville de banlieue sans aucune station éligible → écartée.
5. **Doublons** : une annonce n'est envoyée qu'une fois (`data/historique.json`), et une même
   annonce publiée sur plusieurs sites (même code postal, loyer à ±3 %, surface à ±2 m²)
   n'est envoyée qu'une fois, avec un lien vers les autres sites.
6. **Discord** : un récap, puis un message par annonce. Si une source plante, les autres
   continuent et l'erreur apparaît dans Discord (une seule fois par jour pour une même source).
   S'il n'y a rien de nouveau, rien n'est posté ; un message « Aucune nouvelle annonce
   aujourd'hui » est envoyé au plus une fois, le soir, si la journée a été vide.

---

## Mise en place (une seule fois)

### 1. Créer le salon Discord et son webhook

1. Ouvre Discord et va sur **Serveur de Lucy**.
2. Clique sur le nom du serveur (en haut à gauche) ▸ **Créer une catégorie**.
   Nom : `Recherche appartement` ▸ **Créer une catégorie**.
3. Survole la catégorie et clique sur le **+** à côté de son nom ▸ type **Texte**,
   nom : `annonces` ▸ **Créer un salon**.
4. Survole le salon `#annonces` et clique sur la **roue dentée** (Modifier le salon).
5. Menu **Intégrations** ▸ **Webhooks** ▸ **Nouveau webhook**.
6. Clique sur le webhook créé : nomme-le `AppartAPP`, vérifie que le salon est bien `#annonces`.
7. Clique sur **Copier l'URL du webhook**, puis **Enregistrer les modifications**.
   Garde cette URL pour l'étape 3 : elle permet à n'importe qui de poster dans ton salon,
   ne la partage pas.

### 2. Créer la boîte Gmail dédiée

1. Crée un nouveau compte Gmail (ex. `lucy.appart.alertes@gmail.com`).
2. Active la **validation en deux étapes** : <https://myaccount.google.com/security>.
3. Crée un **mot de passe d'application** : <https://myaccount.google.com/apppasswords>,
   nom `AppartAPP`. Google affiche 16 lettres : copie-les (sans les espaces).
4. Si ta boîte affiche l'option, vérifie que **IMAP** est activé :
   Gmail ▸ ⚙️ ▸ Voir tous les paramètres ▸ Transfert et POP/IMAP.

### 3. Ajouter les secrets GitHub

Sur GitHub, dans le repo `appartapp` : **Settings** ▸ **Secrets and variables** ▸
**Actions** ▸ **New repository secret**. Crée ces trois secrets :

| Nom | Valeur |
|---|---|
| `DISCORD_WEBHOOK_URL` | l'URL copiée à l'étape 1 |
| `GMAIL_ADRESSE` | l'adresse Gmail dédiée |
| `GMAIL_MOT_DE_PASSE_APP` | le mot de passe d'application (16 lettres) |

Ces valeurs ne sont jamais écrites dans le code.

### 4. Calculer les stations de métro

Onglet **Actions** ▸ **Pré-calcul des stations de métro** ▸ **Run workflow**.
Le script télécharge les horaires officiels d'Île-de-France Mobilités (GTFS, open data),
calcule le temps de chaque station jusqu'à Châtelet / Les Halles (temps réels entre stations
+ 4 min par correspondance, sans le temps d'attente du premier métro) et commit
`data/stations_metro.json`. Il se relance tout seul le 1er de chaque mois.

### 5. Créer les alertes e-mail sur chaque site

Connecte-toi sur chaque site **avec l'adresse Gmail dédiée** et crée deux alertes
(T3 et Studio), avec une fréquence **quotidienne** ou **immédiate** :

| Site | Où |
|---|---|
| LeBonCoin | Recherche ▸ Locations ▸ filtres ▸ « Sauvegarder la recherche » ▸ activer les notifications e-mail |
| SeLoger | Recherche ▸ « Créer une alerte » |
| Logic-Immo | Recherche ▸ « Créer une alerte » |
| Bien'ici | Recherche ▸ « Créer une alerte » |
| PAP | Recherche ▸ « Recevoir les nouvelles annonces par e-mail » |
| Jinka | Créer une alerte (agrège beaucoup d'autres sites) |

Critères à saisir sur les sites (un peu plus larges que les filtres de l'application,
qui affinera) :

- **T3** : Location, appartement, **3 pièces et plus**, loyer max **1 800 €**.
- **Studio** : Location, appartement, **1 à 2 pièces**, surface min **16 m²**, loyer max **850 €**.
- **Lieu** : Paris + les communes limitrophes desservies par le métro, par exemple
  Boulogne-Billancourt, Issy-les-Moulineaux, Vanves, Malakoff, Montrouge, Gentilly,
  Le Kremlin-Bicêtre, Ivry-sur-Seine, Villejuif, Charenton-le-Pont, Saint-Mandé,
  Vincennes, Montreuil, Bagnolet, Les Lilas, Le Pré-Saint-Gervais, Pantin, Aubervilliers,
  Saint-Ouen, Clichy, Levallois-Perret, Neuilly-sur-Seine.
  Après l'étape 4, `data/stations_metro.json` liste les stations à ≤ 30 min de Châtelet :
  tu peux t'en servir pour ajouter ou retirer des communes.

> Le loyer max des sites est souvent « charges comprises ». Pour ne rien rater, tu peux
> mettre un peu plus haut (ex. 1 850 €) : l'application refait le calcul CC elle-même.

### 6. Tester

Onglet **Actions** ▸ **Annonces du jour** ▸ **Run workflow**. Un message doit arriver
dans `#annonces` (au minimum « Aucune nouvelle annonce aujourd'hui »).

---

## Trier les annonces par réaction (bot Discord, optionnel)

Avec un bot, chaque annonce arrive avec un ❤️ déjà proposé :

- **une réaction (n'importe laquelle)** sur une annonce de `#annonces` ▸ elle est déplacée dans `#favoris` ;
- **pas de réaction** ▸ l'annonce est supprimée au bout de **48 h** ;
- les récaps et messages d'erreur sont supprimés au bout de **24 h**.

Le tri se fait au lancement suivant (10 min au plus). Le bot ne touche jamais à tes propres
messages. Une annonce supprimée ne revient pas : elle reste dans l'historique.

Mise en place :

1. Dans Discord, crée le salon `favoris` dans la catégorie « Recherche appartement ».
2. Ouvre <https://discord.com/developers/applications> ▸ **New Application** ▸ nom `AppartAPP` ▸ **Create**.
3. Menu **Bot** :
   - **Reset Token** ▸ copie le jeton (il ne s'affiche qu'une fois) ;
   - active **Message Content Intent** puis **Save Changes**
     (nécessaire pour déplacer les annonces postées avant l'arrivée du bot).
4. Menu **OAuth2** ▸ **URL Generator** :
   - Scopes : coche **bot** ;
   - Bot Permissions : **View Channels**, **Send Messages**, **Embed Links**, **Read Message History**,
     **Add Reactions**, **Manage Messages** ;
   - copie l'URL générée en bas, ouvre-la, choisis **Serveur de Lucy** ▸ **Autoriser**.
5. Sur GitHub ▸ Settings ▸ Secrets and variables ▸ Actions : crée le secret `DISCORD_BOT_TOKEN`
   avec le jeton de l'étape 3.
6. Dans Discord : Paramètres utilisateur ▸ **Avancés** ▸ active **Mode développeur**. Puis clic droit
   sur `#annonces` ▸ **Copier l'identifiant du salon**, et pareil pour `#favoris`.
7. Colle ces deux identifiants dans [`config/criteres.yaml`](config/criteres.yaml), section `discord`
   (`salon_annonces_id` et `salon_favoris_id`, entre guillemets).

Tant que le jeton ou les identifiants manquent, l'app continue de poster avec le webhook.
Les délais (48 h / 24 h) se changent dans la même section `discord`.

## Utilisation au quotidien

- Le workflow tourne toutes les 10 minutes. GitHub peut retarder ou sauter des lancements
  aux heures chargées. Le repo est **public** pour que les minutes GitHub Actions soient
  illimitées : les secrets restent protégés, mais le code, l'historique des annonces et les
  logs des lancements sont visibles. Les logs n'affichent donc jamais le contenu des e-mails.
- **Lancement manuel** : Actions ▸ Annonces du jour ▸ Run workflow.
- **Mode test** : cocher « Mode test » au lancement manuel : rien n'est envoyé ni sauvegardé.
- **Mode debug** : cocher « Résumer les e-mails lus » : le log indique, pour chaque e-mail, le
  nombre de liens et d'annonces reconnues. Pour analyser le contenu d'un e-mail (site qui a changé
  de format), lance l'app en local avec `--debug-emails dossier/` : le HTML y est enregistré.
- Les annonces **⚠️ à vérifier** ont l'adresse imprécise ou une info manquante : la station
  indiquée est probable, pas certaine.

## Modifier les critères

Tout est dans [`config/criteres.yaml`](config/criteres.yaml) : loyers max, surface, chambres,
distance à pied, temps max jusqu'à Châtelet, mots exclus, sources actives. Modifie le fichier
directement sur GitHub (icône ✏️) et commit : la prochaine exécution en tiendra compte.

Pour désactiver une source : `sources: ▸ leboncoin: false`.

## Ajouter une nouvelle source

**Un site qui envoie des alertes e-mail** : ajoute une classe dans
[`src/appartapp/sources/sites.py`](src/appartapp/sources/sites.py) :

```python
class MonSite(SourceEmail):
    nom = "monsite"                       # clé dans criteres.yaml
    libelle = "Mon Site"                  # nom affiché dans Discord
    domaine_expediteur = "monsite.fr"     # expéditeur des e-mails d'alerte
    motif_url = re.compile(r"monsite\.fr/annonce/(\d+)")  # groupe 1 = identifiant
```

puis ajoute-la au dictionnaire `SOURCES` en bas du fichier et `monsite: true` dans
`criteres.yaml`.

**Un site avec une API ou un flux RSS** : crée une classe qui hérite de `Source`
(`src/appartapp/sources/base.py`) et implémente `recuperer()`, qui retourne une liste
d'`Annonce`. Respecte le site : délai entre requêtes, User-Agent honnête, pas de contournement
de CAPTCHA.

## Développement local

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (sous macOS/Linux : source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest                # tests
set PYTHONPATH=src              # Windows (export PYTHONPATH=src ailleurs)
python -m appartapp.main --test # n'envoie rien, affiche ce qui serait envoyé
```

Pour `--test`, définis `GMAIL_ADRESSE` et `GMAIL_MOT_DE_PASSE_APP` dans ton terminal.

## Organisation du code

```
config/criteres.yaml           critères modifiables
data/stations_metro.json       stations de métro + temps jusqu'à Châtelet (pré-calculé)
data/historique.json           annonces déjà envoyées (mis à jour par l'Action)
scripts/precalcul_metro.py     calcul des stations à partir du GTFS IDFM
src/appartapp/
  main.py                      orchestration
  config.py                    lecture du YAML et des secrets
  models.py                    Annonce, Resultat…
  parsing.py                   extraction prix / surface / pièces… depuis le texte
  sources/                     une classe par site + lecture Gmail
  filtres/                     critères, règle métro, doublons
  geo/                         géocodage et stations
  notifications/discord.py     messages Discord (webhook)
  notifications/discord_bot.py bot : envoi + tri par réaction
tests/                         tests unitaires (pytest)
```

## Limites connues

- L'application ne voit que ce que les sites mettent dans leurs e-mails d'alerte. Si un site
  change le format de ses e-mails, ses annonces peuvent ne plus être reconnues : une erreur
  ou un avertissement apparaît, et le mode debug aide à corriger.
- Beaucoup d'annonces ne donnent pas l'adresse exacte : elles arrivent en « à vérifier ».
- Le temps jusqu'à Châtelet est une estimation (horaires théoriques, 4 min par correspondance).
- GitHub désactive les workflows planifiés d'un repo sans activité pendant 60 jours ; les commits
  quotidiens de l'historique suffisent normalement à l'éviter.
