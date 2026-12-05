# 0002 — OCR sur page dégradée et routage numérique/scanné

## Contexte

La phase 1 ne couvrait que l'extraction PDF numérique (`pdfplumber`). La mission prévoit
une deuxième voie (OCR Tesseract) pour les documents scannés, testée "sur une page
volontairement dégradée".

## Décision

- La page dégradée est **synthétique** (texte fabriqué, identique aux fixtures de test
  de la phase 1), pas une vraie page RTE rendue en image. La vraie page 7 du PDF BE2024
  contient un graphique en anneau avec le texte éclaté autour (valeurs placées
  séparément du mot "Nucléaire"), ce qui aurait rendu l'OCR imprévisible et le test non
  reproductible. Confirmé que `render_page_to_image` fonctionne aussi sur cette page
  réelle (24 pages, rendu de la page 7 isolée), mais la fixture de test reste
  volontairement simple.
- Dégradation retenue, mesurée empiriquement : niveaux de gris, rotation 2°, flou
  gaussien (rayon 1,0), bruit gaussien (écart-type 10, graine fixe 42). À ce niveau,
  Tesseract relit le texte exactement. Au-delà de flou 1,3/bruit 13, l'OCR ne retrouve
  plus rien d'exploitable — marge de sécurité mesurée, pas supposée.
- La dégradation d'image **n'existe que dans les tests** (`tests/test_pdf_ocr.py`,
  `tests/test_extract_router.py`) — aucune fonction de dégradation dans le code de
  production, qui n'en a aucun usage réel. `numpy` (nécessaire pour générer le bruit)
  est donc une dépendance de dev uniquement.
- Routage numérique/scanné : règle simple, par page — texte natif non vide (`pdfplumber`)
  → voie numérique ; texte vide → rendu de cette page en image + OCR. Pas de détection
  plus sophistiquée (ex. score de confiance, densité de caractères) : une seule vraie
  page scannée n'existe pas encore dans le périmètre du projet, donc un critère plus fin
  serait spéculatif.

## Alternatives considérées

- **Dégrader la vraie page RTE** : écarté (voir Décision) — risque de test non fiable.
- **Pas de routeur, OCR appelé explicitement seulement** : écarté sur demande explicite
  — le routeur prépare le terrain pour un futur document réellement scanné, pour un
  coût d'implémentation faible (une fonction de ~20 lignes).
- **Détection de page scannée par heuristique plus riche** (score de confiance OCR,
  densité de caractères) : écarté pour l'instant, YAGNI sans second document réel à
  router.

## Conséquences

- `cli.py` utilise désormais `extract_fields_auto` (le routeur) au lieu d'appeler
  directement l'extraction numérique — sans changement de comportement sur le seul
  document réel du projet (BE2024, entièrement numérique).
- Nouvelle dépendance système : `tesseract` + `tesseract-lang` (pack `fra`), à installer
  via Homebrew pour quiconque fait tourner ce projet en local — documenté dans le README.
