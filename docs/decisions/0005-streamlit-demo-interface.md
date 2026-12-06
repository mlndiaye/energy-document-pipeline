# 0005 — Interface Streamlit de démonstration

## Contexte

Les phases 1-4 ont construit un pipeline CLI complet (collecte, extraction
regex/OCR/LLM, comparaison, entrepôt DuckDB avec historique, métriques d'évaluation).
Cette phase ajoute une interface Streamlit pour rendre le pipeline et sa traçabilité
visibles sans passer par le terminal — une vitrine de démo pour un entretien technique,
pas un outil opérationnel au quotidien (cf. spec
`docs/superpowers/specs/2026-12-06-phase5-streamlit-design.md`, gitignorée mais
conservée localement).

## Décision

- **Réutilisation en-process**, pas de sous-processus : l'app importe directement
  `energy_document_pipeline.warehouse.*` et `energy_document_pipeline.cli`. Navigation
  via `st.navigation`/`st.Page` (Streamlit ≥1.36) plutôt que la convention historique du
  dossier `pages/` à préfixes numériques.
- `cli.py::run()` est refactorée pour extraire `execute_pipeline_run() ->
  PipelineRunResult` (fetch + `build_report()` + `load_run()` + écriture des fichiers de
  sortie), réutilisée telle quelle par la commande CLI et par l'UI — pur déplacement de
  code, aucune nouvelle logique de décision.
- `app/services.trigger_run(tolerance_pct=1.0, runner=execute_pipeline_run) ->
  RunOutcome` enrobe l'appel dans un `try/except httpx.HTTPError`, sans ajouter de
  paramètres d'injection (client LLM, téléchargeur, chemins) à `execute_pipeline_run()`
  lui-même : le point d'injection pour les tests est `runner`, un niveau au-dessus,
  pour ne jamais risquer de toucher au vrai répertoire `data/` pendant les tests.
- **Pas de migration de schéma** pour le statut d'accord regex/LLM
  (`AGREE`/`DISAGREE`/`LLM_AMBIGUOUS`/`LLM_NOT_FOUND`) : il reste dérivé à l'affichage
  depuis la table `lignée` (page Traçabilité), pas persisté en plus de `mesures.status`.
- Le bouton « Lancer un nouveau run » appelle `trigger_run()` de façon synchrone sous un
  `st.spinner`, affiche `st.error(...)` en cas d'erreur réseau/Ollama, et sinon vide le
  cache de lecture (`st.cache_data.clear()`) puis force un `st.rerun()` pour que le
  nouveau run apparaisse immédiatement et soit sélectionné par défaut.
- Connexion DuckDB mise en cache via `st.cache_resource` dans `app/db.py`, partagée par
  toutes les pages ; `execute_pipeline_run()` garde sa propre connexion séparée pour
  écrire, comme avant cette phase.

## Résultat observé (vérification réelle, pas simulée)

Les 4 pages ont été vérifiées dans un navigateur réel contre l'entrepôt réel de la
phase 4 (2 runs déjà accumulés), puis un run réel a été déclenché **depuis le bouton de
l'UI** (Ollama local, ~3 champs × ~26 pages) :

- Page Résultats : tableau conforme, sélecteur de run fonctionnel, les 3 champs du
  dernier run affichés `N/A`/`NON_RESOLU` (résultat réel et honnête, cohérent avec
  l'ADR 0004 — ce n'est pas un défaut de cette phase).
- Page Traçabilité : la lignée complète par page est bien consultable (ex :
  `part_eolien_production` montre 7 candidats LLM sur des pages différentes, aucune
  valeur acceptée faute d'accord unanime).
- Page File de revue : les 3 items `llm_ambiguous_across_pages` du dernier run
  apparaissent, un par champ.
- Page Historique : graphique conforme (voir plus bas pour un choix technique qui a
  dévié du plan initial), avertissement « peu de runs accumulés » affiché correctement.
- **Run déclenché depuis l'UI** : spinner affiché pendant l'exécution, succès confirmé,
  cache invalidé, nouveau run apparu en tête du sélecteur et sélectionné par défaut sans
  rechargement manuel de la page. L'entrepôt est passé de 2 à 3 runs.

Déviation mineure par rapport au plan écrit : la page Historique utilise
`st.altair_chart` avec une palette catégorielle validée par le skill `dataviz`
(2 couleurs vérifiées par le script de validation, ΔE CVD et contraste conformes) plutôt
que `st.line_chart` avec un pivot pandas comme initialement prévu dans le plan — déclenché
par l'invocation obligatoire du skill avant d'écrire le code de graphique. `altair` a été
ajouté comme dépendance directe explicite (il était déjà présent en transitif via
`streamlit`, mais le code l'important directement, il doit apparaître dans
`pyproject.toml`).

**Fait découvert pendant la vérification, non documenté avant cette phase** : tant que
le process Streamlit garde sa connexion `st.cache_resource` ouverte sur
`data/warehouse.duckdb`, DuckDB refuse **toute** connexion externe à ce fichier — y
compris en lecture seule (`read_only=True`) depuis un autre process. Essayé pendant la
vérification : `uv run python -c "duckdb.connect('data/warehouse.duckdb',
read_only=True)"` échoue avec `IO Error: Could not set lock on file ... Conflicting lock
is held by [PID du process Streamlit]` tant que l'app tourne. La limitation
« concurrence hors périmètre » déjà actée dans la spec (Décision 5) est donc plus
stricte que prévu : ce n'est pas seulement l'écriture simultanée CLI+UI qui est
impossible, c'est tout accès externe au fichier (y compris `evaluate` en CLI, ou un
script d'inspection ponctuel) tant que l'app Streamlit tourne. Pas un bloqueur pour un
outil de démo mono-utilisateur, mais à garder en tête si on veut inspecter l'entrepôt
pendant que l'app est ouverte : il faut d'abord arrêter le serveur Streamlit.

## Alternatives considérées

- **Sous-processus (`subprocess` vers `uv run energy-doc-pipeline run`)** pour le bouton
  de déclenchement : écarté, UI et CLI tournent dans le même environnement `uv`, le
  découplage n'apporte aucun bénéfice réel pour ce projet, seulement plus de code pour
  capturer une sortie de sous-processus proprement.
- **Colonne d'accord regex/LLM persistée dans `mesures`** : écartée, l'information est
  déjà entièrement dérivable de `lignée`, la persister en plus serait une donnée
  redondante à garder synchronisée pour un gain qui a déjà sa place naturelle dans la
  page Traçabilité.
- **Barre de progression page par page** pendant un run : écartée, nécessiterait un
  callback de progression dans `extract_fields_from_pdf` (stable depuis la phase 4) pour
  un gain cosmétique qui ne justifie pas le risque de régression sur un chemin déjà
  validé.

## Conséquences

- Nouvelle dépendance directe `streamlit` (dépendance de l'application, pas seulement
  dev) et `altair` (déjà transitive via `streamlit`, rendue explicite car importée
  directement par `app/pages/historique.py`).
- L'app dépend d'un serveur Ollama local pour le bouton de déclenchement et d'un fichier
  DuckDB local — pas de déploiement hébergé prévu sans adaptation (Streamlit Community
  Cloud ou autre nécessiterait de repenser l'accès à Ollama et au fichier DuckDB).
- Tant que l'app Streamlit tourne, l'entrepôt est verrouillé pour tout autre process
  (CLI `evaluate`, script d'inspection, etc.) — limitation découverte empiriquement
  pendant cette phase, documentée ci-dessus, acceptée pour un outil de démo
  mono-utilisateur.
