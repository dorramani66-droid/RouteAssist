# Commandes de suite, évaluation du 22/12/2026 20:18

Jeu de test : 24 commandes de `phrases_suites.json`, non utilisées pour régler la consigne.
Une commande est correcte si le trajet obtenu (départ, destination, préférence) est entièrement juste. Hors sujet : le trajet doit rester inchangé.

- Whisper : `small` ; Ollama : `qwen3:1.7b`
- systeme : Windows-11-10.0.26300-SP0
- python : 3.13.2
- processeur : Intel(R) Core(TM) i5-10500H CPU @ 2.50GHz
- ram_go : 16
- gpu : Intel(R) UHD Graphics, NVIDIA GeForce GTX 1650
- WER, voix de synthèse : 9.3 %
- Voix réelles : non mesurées

## Texte exact

| Mesure | Résultat |
|---|---|
| commandes correctes | 17/24 (70.8 %) |
| catégorie preference | 3/5 (60.0 %) |
| catégorie destination | 3/5 (60.0 %) |
| catégorie depart | 3/5 (60.0 %) |
| catégorie remplacement | 3/3 (100.0 %) |
| catégorie deux_changements | 2/2 (100.0 %) |
| catégorie nouvelle_demande | 1/2 (50.0 %) |
| catégorie hors_sujet | 2/2 (100.0 %) |
| temps médian de compréhension | 0.52 s |

Échecs :

- st03 « Donne-moi le trajet avec la distance minimale. » (en cours ['Jendouba', 'Béja', 'rapide']) : attendu ['Jendouba', 'Béja', 'court'], obtenu ['Jendouba', 'Béja', 'rapide']
- st04 « Je suis en retard, change d'itinéraire. » (en cours ['Sousse', 'Sfax', 'court']) : attendu ['Sousse', 'Sfax', 'rapide'], obtenu None
- st06 « Finalement je vais à El Jem. » (en cours ['Sousse', 'Kairouan', 'court']) : attendu ['Sousse', 'El Jem', 'court'], obtenu ['El Jem', 'Kairouan', 'court']
- st08 « Et pour l'aéroport de Monastir ? » (en cours ['Msaken', 'Sousse', 'rapide']) : attendu ['Msaken', 'aéroport de Monastir', 'rapide'], obtenu ['Msaken', 'Monastir', 'rapide']
- st13 « Non, je suis à Sbeïtla. » (en cours ['Kasserine', 'Gafsa', 'rapide']) : attendu ['Sbeïtla', 'Gafsa', 'rapide'], obtenu ['Kasserine', 'Sbeïtla', 'rapide']
- st15 « Calcule depuis la gare de Sousse. » (en cours ['Sahloul', 'Monastir', 'rapide']) : attendu ['gare de Sousse', 'Monastir', 'rapide'], obtenu ['Sousse', 'Monastir', 'rapide']
- st22 « Comment aller de l'Ariana à La Goulette ? » (en cours ['Gabès', 'Sfax', 'court']) : attendu ["l'Ariana", 'La Goulette', 'rapide'], obtenu ['Gabès', 'La Goulette', 'court']

## Voix de synthèse, après Whisper et lexique

| Mesure | Résultat |
|---|---|
| commandes correctes | 16/24 (66.7 %) |
| catégorie preference | 3/5 (60.0 %) |
| catégorie destination | 4/5 (80.0 %) |
| catégorie depart | 3/5 (60.0 %) |
| catégorie remplacement | 2/3 (66.7 %) |
| catégorie deux_changements | 2/2 (100.0 %) |
| catégorie nouvelle_demande | 0/2 (0.0 %) |
| catégorie hors_sujet | 2/2 (100.0 %) |
| temps médian de compréhension | 0.52 s |

Échecs :

- st03 « Donne-moi le trajet avec la distance minimale. » (en cours ['Jendouba', 'Béja', 'rapide']) : attendu ['Jendouba', 'Béja', 'court'], obtenu ['Jendouba', 'Béja', 'rapide']
- st04 « Je suis en retard, change d'itinéraire. » (en cours ['Sousse', 'Sfax', 'court']) : attendu ['Sousse', 'Sfax', 'rapide'], obtenu None
- st08 « Et pour l'aéroport de Monastir. » (en cours ['Msaken', 'Sousse', 'rapide']) : attendu ['Msaken', 'aéroport de Monastir', 'rapide'], obtenu ['Msaken', 'Monastir', 'rapide']
- st13 « Non, je suis Asbaïtla. » (en cours ['Kasserine', 'Gafsa', 'rapide']) : attendu ['Sbeïtla', 'Gafsa', 'rapide'], obtenu ['Kasserine', 'Sbeïtla', 'rapide']
- st15 « Calcule depuis la gare de Sousse. » (en cours ['Sahloul', 'Monastir', 'rapide']) : attendu ['gare de Sousse', 'Monastir', 'rapide'], obtenu ['Sousse', 'Monastir', 'rapide']
- st18 « Patunis, Nabeul. » (en cours ['Zaghouan', 'Tunis', 'rapide']) : attendu ['Zaghouan', 'Nabeul', 'rapide'], obtenu ['Tunis', 'Nabeul', 'rapide']
- st21 « Maintenant, trajet de 12 à Kabili par le plus court. » (en cours ['Sousse', 'Tunis', 'rapide']) : attendu ['Douz', 'Kébili', 'court'], obtenu ['Kebili', 'Tunis', 'court']
- st22 « Comment aller de l'Ariana à la goulette ? » (en cours ['Gabès', 'Sfax', 'court']) : attendu ["l'Ariana", 'La Goulette', 'rapide'], obtenu ['Gabès', 'Goulette', 'court']
