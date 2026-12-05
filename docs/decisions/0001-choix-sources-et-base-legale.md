# 0001 — Choix des sources phase 1 et base légale

## Contexte

La phase 1 a besoin d'un couple PDF + CSV portant sur les mêmes grandeurs physiques,
pour valider la chaîne d'extraction/standardisation/contrôle de bout en bout avant de
l'étendre. Trois familles de sources étaient envisageables : RTE (bilans électriques,
éCO2mix), ODRÉ (portail de republication des données RTE), ENTSO-E (données
européennes).

## Décision

- PDF : `BE2024 - Principaux Résultats.pdf` (RTE, bilan électrique annuel 2024).
- CSV : jeu éCO2mix national consolidé et définitif, filtré sur 2024, via l'API ODRÉ.
- Champs retenus : production totale annuelle (TWh) et part du nucléaire dans la
  production (%) — tous deux calculables uniquement à partir d'éCO2mix. Exécution réelle
  de la chaîne complète : production totale 537,67 TWh recalculée contre 539,0 TWh dans
  le PDF (écart -0,25 %), part du nucléaire 67,27 % recalculée contre 67,1 % dans le PDF
  (écart 0,26 %) — les deux dans la tolérance ±1 % retenue.
- Champ explicitement écarté : la consommation totale. Le chiffre du PDF (449,2 TWh)
  est corrigé des aléas météorologiques et des effets calendaires, donc structurellement
  incomparable à une somme brute recalculée depuis éCO2mix (écart mesuré ~2 %, de nature
  méthodologique, pas une erreur de données).

## Alternatives considérées

- **ODRÉ seul** (sans PDF RTE) : écarté, ne permet pas de tester le recoupement
  PDF ↔ jeu de données qui est le cœur du projet.
- **ENTSO-E** : écarté pour la phase 1 — périmètre européen, granularité et noms de
  champs différents, aurait ajouté de la complexité sans valeur pour la chaîne minimale.
- **Consommation totale comme champ cible** : écarté après vérification empirique (voir
  Décision) — aurait fait échouer la comparaison pour une raison méthodologique, pas une
  vraie anomalie de données.

## Base légale

RTE autorise explicitement, sur sa page de téléchargement éCO2mix, le téléchargement,
l'impression et l'usage à titre d'information des indicateurs, à condition de citer la
source — mais interdit la redistribution de copies. Aucune mention de licence explicite
n'a été trouvée sur le PDF "Bilan électrique" lui-même. Le champ "Licence" exact du jeu
de données ODRÉ reste à confirmer directement sur sa page ; dans l'attente, le projet
applique la règle la plus stricte trouvée (citer la source, ne jamais redistribuer de
copie) — cohérent avec la règle du projet de ne jamais committer les fichiers bruts.

## Conséquences

- Les fichiers bruts (`data/raw/`) ne sont jamais committés ; chaque téléchargement
  conserve l'URL, la date de collecte, le hash SHA-256 et une note de licence dans
  `data/raw/manifest.json`.
- Le README du projet cite explicitement RTE et ODRÉ comme sources.
