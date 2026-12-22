# RouteAssist

Assistant vocal de navigation routière en Tunisie. Projet de semestre NLP, Dorra Mani et Rania Dabbek.

On dit « Je veux aller de Sahloul à la gare de Sousse par le chemin le plus rapide ». L'application transcrit la phrase, en extrait le départ, la destination et la préférence, calcule l'itinéraire, l'affiche sur une carte et lit les instructions en français.

```
voix → Whisper → texte → Ollama → départ, destination, préférence
     → lexique (noms mal entendus) → Nominatim → coordonnées → OSRM → carte + voix
```

## Installation

Prérequis : Windows 10 ou 11, Python 3.13, [Ollama](https://ollama.com), Docker Desktop lancé, et une voix française installée dans Windows. Ces commandes s'exécutent dans PowerShell, depuis le dossier du projet.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
ollama pull qwen3:1.7b
powershell -ExecutionPolicy Bypass -File osrm\preparer.ps1
```

La dernière commande télécharge la carte de Tunisie (environ 85 Mo), construit les deux graphes et démarre les serveurs. Le modèle Whisper se télécharge à la première utilisation.

Pour changer un modèle ou une adresse, copier `.env.example` en `.env`.

## Lancement

Ollama et Docker Desktop doivent être ouverts. Les serveurs OSRM redémarrent avec Docker, sauf si on les a arrêtés.

```powershell
.venv\Scripts\python -m streamlit run app.py
```

La page s'ouvre sur http://localhost:8501. Le premier chargement d'Ollama peut dépasser deux minutes ; il commence dès l'ouverture de la page.

Arrêter ou redémarrer OSRM : `docker compose -f osrm\docker-compose.yml stop` (ou `start`).

## Modules

| Fichier | Rôle |
|---|---|
| `app.py` | Interface Streamlit : micro ou texte, formulaire modifiable, choix entre homonymes et entre itinéraires, carte, lecture vocale. |
| `routeassist/config.py` | Réglages, modifiables dans `.env`. |
| `routeassist/erreurs.py` | Une classe par panne prévue, avec le message affiché. |
| `routeassist/transcription.py` | Parole vers texte avec faster-whisper, sur processeur. Refuse un son vide, trop court ou muet. |
| `routeassist/comprehension.py` | Envoie la phrase à Ollama, qui répond selon un schéma JSON. Un lieu absent de la phrase est rejeté ; un champ non exprimé reste vide. |
| `routeassist/lexique.py` et `lexique.json` | 2 791 noms de lieux tirés d'OpenStreetMap. Les 40 premiers guident Whisper ; tous servent à corriger un nom qui se prononce presque pareil (« Gerba » devient « Djerba »). |
| `routeassist/geocodage.py` | Nom vers coordonnées avec Nominatim : une requête par seconde au maximum, cache sur disque, gare ferroviaire distinguée de la gare routière, ville préférée au gouvernorat. |
| `routeassist/itineraire.py` | Trajets OSRM, triés par durée ou par distance. Utilise le serveur public si le serveur local est arrêté, et le signale. |
| `routeassist/instructions.py` | Manœuvres OSRM vers phrases françaises. Les noms de rues en arabe sont omis, car la voix française ne sait pas les lire. |
| `routeassist/synthese.py` | Voix françaises de Windows (SAPI), hors ligne. |
| `routeassist/carte.py` | Carte Leaflet avec Folium. |
| `routeassist/pipeline.py` | Préchargement des modèles, demandes partielles (« finalement emmène-moi à Monastir » garde le départ), chaîne complète. |
| `osrm/` | Deux profils : `rapide.lua` minimise la durée, `court.lua` la distance. `preparer.ps1` construit tout, `extraire_lexique.py` recrée le lexique. |

### Choix des modèles

Mesures sur les 24 phrases de développement, sur un PC avec 16 Go de RAM et une GTX 1650 de 4 Go.

| Modèle | Qualité | Temps médian |
|---|---|---|
| **qwen3:1.7b** | 24/24 demandes correctes | 0,51 s |
| gemma3:4b | 24/24 demandes correctes | 5,69 s (ne tient pas entièrement sur le GPU) |
| **Whisper small** | WER 7,1 %, 29 lieux sur 37 | 3,2 s |
| Whisper base | WER 15,1 %, 23 lieux sur 37 | 1,09 s |

Sans les 40 noms de lieux donnés en indice, `small` ne trouvait que 12 lieux sur 37 (WER 16,7 %).

## Pannes prévues

| Situation | Comportement |
|---|---|
| Lieu introuvable | Le nom en cause est affiché, le formulaire reste modifiable. |
| Ollama éteint | Message, puis saisie manuelle dans le formulaire. |
| Pas d'internet | Message ; les lieux déjà recherchés restent utilisables grâce au cache. Le fond de carte ne s'affiche pas. |
| OSRM local arrêté | Serveur public, avec un avertissement : « plus court » n'est alors pas garanti. |
| Micro muet, demande hors sujet | Message demandant de recommencer. |

## Tests

```powershell
.venv\Scripts\python -m pytest                  # services simulés
.venv\Scripts\python -m pytest -m integration   # Whisper, Ollama, Nominatim, OSRM réels
```

## Évaluation

`evaluation/phrases.json` contient 60 phrases annotées : 24 de développement, pour les réglages, et 36 de test, pour la mesure.

```powershell
.venv\Scripts\python -m evaluation.generer_audio        # voix de synthèse
.venv\Scripts\python -m evaluation.enregistrer prenom   # votre voix, reste sur ce PC
.venv\Scripts\python -m evaluation.evaluer              # rapport dans evaluation\resultats
```

### Résultats sur les 36 phrases de test

Source : [rapport du 22/12/2026 à 15:51](evaluation/resultats/rapport_2026-12-22_1551.md).

| Mesure | Résultat |
|---|---|
| Transcription, voix de synthèse | WER 5,9 %, lieux corrects 46/57 |
| Transcription, **voix réelles** | **non mesurée** |
| Extraction du départ | 34/36 |
| Extraction de la destination | 36/36 |
| Extraction de la préférence | 35/36 |
| Demande entièrement correcte, texte exact | 33/36 (91,7 %) |
| Demande entièrement correcte, après Whisper | 29/36 (80,6 %) ; 23/36 sans la correction du lexique |
| Trajets calculés | 25/25 |
| Trajets conformes à la préférence | 25/25 ; « court » et « rapide » diffèrent de plus de 100 m sur 19 |
| Temps de réponse total | médiane 7,8 s, maximum 16,04 s |

À savoir pour interpréter ces chiffres :

- Les voix de synthèse n'ont ni accent, ni bruit, ni hésitation naturelle. Le score sur de vraies voix sera probablement moins bon.
- Avec 36 phrases, une seule erreur déplace le score de presque 3 points.
- Les phrases et leurs annotations ont été rédigées par l'assistant de développement et doivent être relues.
- Une première évaluation (rapport de 15:45) a révélé que « Tataouine » menait au centre du gouvernorat, en plein désert. Le géocodage a été corrigé, puis les trajets remesurés : ils ne sont donc plus totalement indépendants du jeu de test. La transcription et la compréhension n'ont pas été modifiées entre les deux rapports.
- « Trajet calculé » ne prouve pas que le bon homonyme a été choisi. L'évaluation prend le premier ; l'application, elle, laisse choisir.

## Limites

- Les durées ne tiennent pas compte du trafic.
- L'application lit toutes les instructions à la suite ; ce n'est pas un guidage GPS en mouvement.
- Erreurs de compréhension connues : un aéroport qui porte un nom de ville (« l'aéroport d'Enfidha »), une phrase sans demande explicite (« Je suis actuellement à Hammam-Lif ») et un changement de préférence en cours de phrase.
- Le modèle vocal peut confondre un lieu peu connu avec un mot courant : vérifier le formulaire.

Données cartographiques © contributeurs OpenStreetMap, licence ODbL.
