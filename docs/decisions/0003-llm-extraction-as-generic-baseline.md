# 0003 — L'extraction LLM comme méthode générique, mesurée contre le regex

## Contexte

Les phases 1-2 extraient 2 champs par regex écrits à la main. La mission prévoit, pour
la phase 3, une extraction LLM à schéma JSON imposé, avec standardisation étendue et
revue humaine.

## Décision

- Le LLM (Ollama, `llama3.1:8b` en local) devient la méthode **générique** d'extraction :
  il lit le texte de chaque page (numérique ou OCR) et extrait n'importe quel champ
  défini dans `fields.yaml`, à partir de son `field_id`, ses `aliases`, sa `description`
  optionnelle et son unité attendue — sans regex écrit à la main. Le regex des phases 1-2
  n'est pas retiré : il reste une baseline déterministe, utilisée pour un contrôle de
  cohérence (`checks/agreement.py`).
- Un 3e champ, `part_eolien_production` (part de l'éolien dans la production), a été
  ajouté — couvert UNIQUEMENT par le LLM, aucun regex n'a été écrit pour lui.
- Le prompt précise explicitement, pour chaque champ, son unité attendue et demande un
  `raw_value` strictement numérique. Une valeur trouvée (`found=true`) dont le `raw_value`
  n'apparaît pas tel quel dans le `source_excerpt` cité par le modèle est automatiquement
  requalifiée en `found=false` (garde-fou anti-hallucination, générique, appliqué à tout
  champ).
- Aucune valeur n'est jamais auto-corrigée : un désaccord regex/LLM, une absence côté
  LLM, une valeur non numérique malgré `found=true`, ou un écart PDF/CSV hors tolérance
  partent tous dans une file de revue (`data/review/review_queue.jsonl`, JSONL, ajout
  seulement) au lieu d'être silencieusement acceptés ou corrigés.
- Aucun test automatisé n'appelle un vrai serveur Ollama (non déterministe, lent,
  dépendant de l'environnement) — tous les tests injectent un client HTTP factice.

## Résultat mesuré sur le document réel (honnête, pas celui espéré)

La validation de conception (prompt testé directement sur le texte de la page 7, isolé)
avait donné de bons résultats sur les 3 champs. Mais l'exécution réelle de bout en bout —
où `extract_fields_from_pdf` parcourt les pages dans l'ordre à partir de la page 1, avec
sortie anticipée dès le premier `found=true` — donne un résultat très différent :

| Champ | Résultat LLM | Cause |
|---|---|---|
| `production_totale_annuelle` | `raw_value` non numérique (`"un niveau inédit"`) | le modèle a accroché une phrase narrative de la page 1 évoquant la production, sans chiffre associé |
| `part_nucleaire_production` | `0,0` au lieu de `67,1` (regex) | confusion avec « la production décarbonée… a suffi à couvrir la consommation à 99,5 % », une statistique différente sur la même page |
| `part_eolien_production` | `9,0` au lieu de `8,71` (CSV) | confusion avec « 9 % de la consommation » (couverture), pas la part de production demandée |

Résultat brut : **0 champ sur 3 correctement extrait au premier passage**, malgré un
prompt renforcé et une description de désambiguïsation ajoutée à chaque champ dans
`fields.yaml`. La cause de fond : les pages 1-6 du rapport sont un résumé narratif dense
en chiffres voisins mais différents (consommation, taux de couverture, autres filières),
et la sortie anticipée verrouille sur la première réponse `found=true` du modèle — même
fausse — avant d'atteindre la page 7, structurée, où vivent les vraies statistiques (et
où le regex, lui, trouve directement les bonnes valeurs car son motif est rigide).

Ce qui a néanmoins fonctionné comme prévu : **les 3 champs ont été envoyés en revue**,
aucune valeur fausse n'est passée silencieusement, et le pipeline ne plante pas (grâce au
traitement défensif d'un `raw_value` non numérique). C'est la démonstration, sur des
données réelles et non favorables, que le filet de sécurité (désaccord, tolérance,
garde-fou anti-hallucination) fonctionne même quand l'extraction brute échoue — ce qui est
précisément la raison d'être de cette phase.

## Alternatives considérées

- **Remplacer complètement le regex** : écarté — on perdrait la baseline déterministe,
  qui s'est révélée être la seule méthode fiable sur ce document réel.
- **LLM en secours uniquement si le regex échoue** : écarté — le regex trouve toujours
  ses 2 champs sur ce document, donc le LLM ne serait presque jamais appelé, ce qui ne
  démontrerait rien.
- **Supprimer la sortie anticipée et parcourir toutes les pages** : envisagé après avoir
  constaté l'échec ci-dessus, mais pas implémenté dans cette phase — nécessiterait une
  règle de sélection entre plusieurs candidats `found=true` sur des pages différentes
  (la dernière page ? la plus structurée ?), qui dépasse le périmètre de cette phase.
  Noté comme piste d'amélioration pour la phase 4.
- **Appeler le LLM une seule fois sur tout le document concaténé** : écarté — on perdrait
  le numéro de page par champ (traçabilité), utile pour la lignée de données prévue en
  phase 4.

## Conséquences

- `cli.py` orchestre désormais 3 chemins à chaque exécution : regex (baseline), LLM
  (source prévue du rapport), et leur comparaison. En pratique, sur le document réel du
  projet, c'est la file de revue qui porte la charge de qualité, pas l'extraction LLM
  elle-même — une limitation documentée, pas cachée.
- Nouvelle dépendance système de fait : un serveur Ollama accessible en local avec
  `llama3.1:8b` — sans lui, le CLI échoue à l'étape LLM (pas de mode dégradé silencieux).
- La généralisation à un nouveau champ sans code Python reste démontrée (le 3e champ n'a
  nécessité qu'une entrée YAML), mais sa fiabilité sur un document narratif réel, avec la
  stratégie de parcours actuelle (sortie anticipée), reste faible et nécessite la revue
  humaine en aval — ce n'est pas un défaut caché, c'est exactement ce que la file de
  revue est censée couvrir.
