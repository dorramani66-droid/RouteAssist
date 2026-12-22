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

Ouvrir Ollama et Docker Desktop, puis double-cliquer sur `lancer.bat`. Il vérifie que les deux répondent et que le modèle est installé, démarre les serveurs OSRM s'ils sont arrêtés, puis ouvre l'application. En cas de problème, il affiche la cause et la solution.

Sans ce fichier, si OSRM tourne déjà :

```powershell
.venv\Scripts\python -m streamlit run app.py
```

La page s'ouvre sur http://localhost:8501. Le premier chargement d'Ollama peut dépasser deux minutes ; il commence dès l'ouverture de la page.

Arrêter ou redémarrer OSRM : `docker compose -f osrm\docker-compose.yml stop` (ou `start`).

## Modifier le trajet et comparer

Quand un trajet est complet, une nouvelle phrase, dite ou écrite, peut n'en changer qu'une partie. Le reste est conservé, y compris le choix fait entre homonymes, et l'application affiche ce qui a changé.

| Phrase | Effet |
|---|---|
| « Par le plus court. » | change la préférence |
| « Plutôt à Monastir. » | change la destination |
| « Je pars de Msaken. » | change le départ |
| « Remplace Sousse par Mahdia. » | change celui des deux lieux qui est Sousse |
| « De Gafsa à Tozeur. » | nouvelle demande, « plus rapide » par défaut |

La carte montre toujours le trajet le plus rapide (bleu) et le plus court (pointillé orange), avec leur écart : « Le plus court fait 10,4 km de moins, mais prend 81 minutes de plus. » (Sousse → Tunis). S'ils suivent la même route, l'application le dit ; en dessous de 100 mètres et d'une minute d'écart, elle les annonce « presque identiques ». Les autres itinéraires sont en gris. Distance, durée et instructions suivent le trajet sélectionné.

## Modules

| Fichier | Rôle |
|---|---|
| `app.py` | Interface Streamlit : micro ou texte, formulaire modifiable, choix entre homonymes et entre itinéraires, carte, lecture vocale. |
| `routeassist/config.py` | Réglages, modifiables dans `.env`. |
| `routeassist/erreurs.py` | Une classe par panne prévue, avec le message affiché. |
| `routeassist/transcription.py` | Parole vers texte avec faster-whisper, sur processeur. Refuse un son vide, trop court ou muet. |
| `routeassist/comprehension.py` | Envoie la phrase à Ollama, qui répond selon un schéma JSON. Un lieu absent de la phrase est rejeté ; un champ non exprimé reste vide. Les commandes de suite ont leur propre consigne, qui reçoit le trajet affiché ; « plus court » et « plus rapide », dits mot pour mot, l'emportent sur le modèle. |
| `routeassist/lexique.py` et `lexique.json` | 2 791 noms de lieux tirés d'OpenStreetMap. Les 40 premiers guident Whisper ; tous servent à corriger un nom qui se prononce presque pareil (« Gerba » devient « Djerba »). |
| `routeassist/geocodage.py` | Nom vers coordonnées avec Nominatim : une requête par seconde au maximum, cache sur disque, gare ferroviaire distinguée de la gare routière, ville préférée au gouvernorat. |
| `routeassist/itineraire.py` | Trajets OSRM, triés par durée ou par distance. Compare le plus rapide et le plus court. Utilise le serveur public si le serveur local est arrêté, et le signale. |
| `routeassist/instructions.py` | Manœuvres OSRM et écart entre les deux trajets, en phrases françaises. Les noms de rues en arabe sont omis, car la voix française ne sait pas les lire. |
| `routeassist/synthese.py` | Voix françaises de Windows (SAPI), hors ligne. |
| `routeassist/carte.py` | Carte Leaflet avec Folium : plus rapide, plus court et variantes. |
| `routeassist/pipeline.py` | Préchargement des modèles, fusion d'une demande partielle avec le trajet en cours, chaîne complète. |
| `lancer.bat` et `lancer.ps1` | Lancement en un double-clic. Les vérifications sont dans `lancer.ps1`. |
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
| OSRM local arrêté | Serveur public, avec un avertissement : « plus court » n'est alors pas garanti, et l'application n'affirme pas que les deux trajets sont identiques. |
| Un seul des deux trajets calculé | Il s'affiche, avec un message : la comparaison est indisponible. |
| Suite non comprise | Message ; le trajet affiché ne change pas. |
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
.venv\Scripts\python -m evaluation.evaluer              # rapport dans evaluation\resultats
```

**La transcription a été évaluée sur des voix de synthèse uniquement** (Hortense, Julie et Paul, les voix françaises de Windows). Aucune voix humaine n'a été enregistrée pour l'évaluation : le comportement sur de vraies voix n'est donc pas connu. Le script `evaluation.enregistrer` permettrait de le faire plus tard.

### Résultats sur les 36 phrases de test

Source : [rapport du 22/12/2026 à 20:40](evaluation/resultats/rapport_2026-12-22_2040.md).

| Mesure | Résultat |
|---|---|
| Transcription, voix de synthèse uniquement | WER 5,9 %, lieux corrects 46/57 |
| Extraction du départ | 34/36 |
| Extraction de la destination | 36/36 |
| Extraction de la préférence | 35/36 |
| Demande entièrement correcte, texte exact | 33/36 (91,7 %) |
| Demande entièrement correcte, voix de synthèse après Whisper | 29/36 (80,6 %) ; 23/36 sans la correction du lexique |
| Trajets calculés | 25/25 |
| Trajets conformes à la préférence | 25/25 ; « court » et « rapide » diffèrent de plus de 100 m sur 19 |
| Temps de réponse total | médiane 8,1 s, maximum 16,62 s |

À savoir pour interpréter ces chiffres :

- Les voix de synthèse n'ont ni accent, ni bruit, ni hésitation naturelle. Le score sur de vraies voix sera probablement moins bon.
- Avec 36 phrases, une seule erreur déplace le score de presque 3 points.
- Les phrases et leurs annotations ont été rédigées par l'assistant de développement et doivent être relues.
- Une première évaluation (rapport de 15:45) a révélé que « Tataouine » menait au centre du gouvernorat, en plein désert. Le géocodage a été corrigé, puis les trajets remesurés : ils ne sont donc plus totalement indépendants du jeu de test. La transcription et la compréhension n'ont pas été modifiées entre les rapports de 15:45 et de 15:51, ni pour les demandes de base depuis : celui de 20:40 donne les mêmes scores.
- « Trajet calculé » ne prouve pas que le bon homonyme a été choisi. L'évaluation prend le premier ; l'application, elle, laisse choisir.

### Résultats sur les commandes de suite

`evaluation/phrases_suites.json` contient 40 autres phrases, séparées des 60 premières : 16 de développement et 24 de test. Chacune est donnée avec un trajet en cours ; elle est correcte si le départ, la destination et la préférence obtenus sont tous justes.

```powershell
.venv\Scripts\python -m evaluation.evaluer_suites              # jeu de test, écrit un rapport
.venv\Scripts\python -m evaluation.evaluer_suites --jeu dev    # pour régler la consigne
```

Source : [rapport du 22/12/2026 à 20:18](evaluation/resultats/rapport_suites_2026-12-22_2018.md).

| Mesure | Résultat |
|---|---|
| Développement, texte exact | 16/16 |
| **Test, texte exact** | **17/24 (70,8 %)** |
| Test, voix de synthèse après Whisper | 16/24 (66,7 %), WER 9,3 % |
| Temps médian de compréhension | 0,52 s |

L'écart entre développement et test montre que la consigne généralise mal aux tournures nouvelles. Elle n'a pas été retouchée après cette mesure. Ces phrases ont aussi été rédigées par l'assistant de développement et doivent être relues.

La compréhension des demandes de base, remesurée après ces ajouts, donne exactement les mêmes réponses que le rapport de 15:51 (33/36).

## Limites

- Les durées ne tiennent pas compte du trafic.
- L'application lit toutes les instructions à la suite ; ce n'est pas un guidage GPS en mouvement.
- Erreurs de compréhension connues : un aéroport qui porte un nom de ville (« l'aéroport d'Enfidha »), une phrase sans demande explicite (« Je suis actuellement à Hammam-Lif ») et un changement de préférence en cours de phrase.
- Commandes de suite mal comprises lors du test : préférence sous-entendue (« je suis en retard »), « distance minimale », « Non, je suis à Sbeïtla » pris pour une destination, type de lieu perdu (« gare de Sousse » devient « Sousse »). Les formes courtes du tableau ci-dessus sont les plus sûres.
- Une suite ne sait ni inverser le trajet, ni ajouter une étape, ni choisir « ma position » comme départ : utiliser le formulaire ou l'icône de position.
- Le modèle vocal peut confondre un lieu peu connu avec un mot courant : vérifier le formulaire.

Données cartographiques © contributeurs OpenStreetMap, licence ODbL.
