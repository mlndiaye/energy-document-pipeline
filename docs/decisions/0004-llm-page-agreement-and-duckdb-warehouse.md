# 0004 — Accord unanime entre pages pour le LLM, et entrepôt DuckDB

## Contexte

L'ADR 0003 documentait un résultat honnête mais décevant : 0 champ sur 3 correctement
extrait par le LLM sur le document réel, à cause de la sortie anticipée dès le premier
`found=true` — qui verrouille sur la première réponse du modèle, même fausse, avant
d'atteindre la page 7 où vivent les vraies statistiques. L'ADR notait explicitement
« supprimer la sortie anticipée et parcourir toutes les pages » comme piste pour la
phase 4. Cette phase ajoute aussi l'entrepôt DuckDB prévu depuis le début de la mission,
pour accumuler l'historique des exécutions et calculer des métriques d'évaluation.

## Décision

- `extract_fields_from_pdf` ne s'arrête plus à la première réponse positive : il scanne
  **toutes** les pages du document et collecte, pour chaque champ, la liste des candidats
  numériques trouvés (page, valeur, extrait source). Une valeur n'est acceptée
  (`found=true`) que si **tous** les candidats collectés s'accordent sur la même valeur
  numérique. En cas de désaccord, le champ est marqué `ambiguous=true`, `found=false`, et
  la liste complète des candidats en désaccord est conservée pour la revue — aucune
  heuristique de sélection de page n'est utilisée (voir Alternatives).
- Deux heuristiques de sélection de page ont été testées empiriquement avant cette
  décision (ordre d'apparition, densité de motifs `nombre+unité` par page) et aucune ne
  discrimine la bonne page de façon fiable sur le document réel — d'où le choix de
  l'accord unanime plutôt qu'une heuristique de confiance.
- `ComparisonResult` accepte désormais l'absence de valeur résolue (`pdf_value` et
  `relative_diff_pct` nullable, nouveau statut `NON_RESOLU`, constructeur `unresolved()`).
  `cli.py::build_report` produit systématiquement une sortie par champ — résolue ou non —
  au lieu d'omettre silencieusement les champs non trouvés.
- Un entrepôt DuckDB (`data/warehouse.duckdb`, fichier non versionné) accumule
  l'historique de toutes les exécutions dans 5 tables : `documents` (PDF/CSV sources,
  dédupliqués par SHA-256), `runs` (une ligne par exécution), `mesures` (un résultat par
  champ et par run), `lignée` (chaque candidat regex/LLM, accepté ou non, avec son numéro
  de page — la traçabilité complète des désaccords), `revue` (items envoyés en revue).
  Les fichiers JSON/JSONL existants (`latest_report.json`, `review_queue.jsonl`) sont
  conservés en plus de l'entrepôt, pas remplacés.
- Un module `warehouse/evaluation.py` calcule 3 métriques par requête SQL sur l'historique
  cumulé : précision par champ (parmi les valeurs résolues), taux de non-résolution par
  champ, taux de revue global — exposées via une nouvelle commande `evaluate`.
- Le chemin défensif `llm_invalid_value` (phase 3) est supprimé : l'invariant posé par
  `_resolve_candidates` garantit que `found=true` implique un `raw_value` numériquement
  valide, rendant ce chemin mort.

## Résultat mesuré sur le document réel (honnête, pas celui espéré)

Toujours **0 champ sur 3 résolu**, mais le mécanisme et le diagnostic ont changé :

| Champ | Candidats collectés (pages) | Cause du désaccord |
|---|---|---|
| `production_totale_annuelle` | 13 valeurs différentes sur 13 pages (dont `539,0` pages 6 et 7, la bonne) | le résumé narratif (pages 4-5, 9, 12…) contient de nombreuses statistiques voisines (`449,2`, `101,3`, `89,3`…) que le modèle associe au même champ |
| `part_nucleaire_production` | 4 valeurs différentes (dont `67,1` page 7, la bonne) | confusion avec des taux de couverture et d'autres filières sur 3 autres pages |
| `part_eolien_production` | 7 valeurs différentes (dont `8,7` page 7, la bonne) | même phénomène, 6 autres pages proposent des pourcentages voisins |

La bonne valeur est systématiquement présente parmi les candidats (toujours page 7), mais
l'exigence d'accord unanime rejette tout champ dès qu'**une seule** autre page propose une
valeur différente — ce qui arrive sur les 3 champs. Le taux de revue sur ce run est donc
de **100 %**, et la métrique de précision par champ est indéfinie (`NaN`, division par
zéro sur 0 valeur résolue) puisqu'aucune valeur n'a encore été acceptée sur l'historique
accumulé (2 runs à ce stade).

Ce qui a fonctionné comme prévu : **zéro valeur fausse acceptée silencieusement**. Avant
(phase 3, sortie anticipée), certaines valeurs fausses pouvaient passer le garde-fou
anti-hallucination en étant `found=true` avec un `raw_value` numérique incorrect mais
bien cité dans son `source_excerpt` (hallucination cohérente, pas détectable par ce
garde-fou). Avec l'accord unanime, ce cas de figure est désormais systématiquement détecté
et routé en revue, au prix d'un taux de résolution de 0 % sur ce document réel. C'est un
compromis précision/rappel assumé : sur un document narratif aussi bruyant, la prudence
maximale (tout désaccord → revue) est préférable à une heuristique de confiance qui
aurait pu se tromper silencieusement.

## Alternatives considérées

- **Score de confiance par page (densité de motifs, position, longueur de section)** :
  testé empiriquement avant la conception de cette phase — la densité de motifs
  `nombre+unité` ne discrimine pas la page 7 des autres pages (plusieurs pages ont une
  densité égale ou supérieure). Écarté comme non généralisable.
- **Accord majoritaire plutôt qu'unanime** : écarté — sur ce document, la bonne valeur
  n'est jamais majoritaire parmi les candidats (elle n'apparaît que sur 1 ou 2 pages sur
  13), un seuil de majorité aurait quand même échoué ici tout en acceptant des majorités
  fausses sur d'autres documents moins extrêmes. L'accord unanime a l'avantage d'être une
  garantie simple à expliquer : zéro tolérance au désaccord.
- **Limiter le scan aux pages structurées (tableaux) détectées heuristiquement** : écarté
  — nécessiterait une détection de mise en page non triviale, hors périmètre de cette
  phase, et risquerait de généraliser mal à d'autres documents RTE.

## Conséquences

- Le CLI est plus lent (un appel LLM par page du document, ~26 pages, contre 1-2 avant la
  suppression de la sortie anticipée) — accepté, car la correction de la méthode prime sur
  la latence pour un usage batch annuel.
- `data/warehouse.duckdb` accumule l'historique ; avec seulement 2 runs à ce stade, les
  métriques d'évaluation sont peu informatives (0 % ou `NaN`) — leur intérêt croît avec le
  nombre de runs accumulés dans le temps, pas dès la première exécution.
- Le taux de résolution LLM à 0 % sur ce document réel, même après cette correction,
  montre que le vrai goulot n'est pas la stratégie de parcours mais la confusion
  sémantique du modèle sur un résumé narratif dense en chiffres voisins. Une amélioration
  possible (prompt few-shot, modèle plus grand, découpage par section) est notée comme
  piste pour une phase ultérieure, hors périmètre ici.
