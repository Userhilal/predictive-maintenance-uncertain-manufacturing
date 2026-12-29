# Kit d’annotation externe aveugle — Hind et Asmaa

Objectif : constituer une évaluation humaine indépendante de la mise au point du moteur. Le final interne reste fermé et ne doit jamais être remis aux annotatrices. Ce kit ne fournit aucune question ancienne ou interne.

## Constitution avant toute exécution

1. Un responsable remet uniquement les quatre PDF approuvés du manifeste `configs/manufacturing_rag_sources.json`, avec leurs empreintes, à Hind et Asmaa. Ne remettre ni anciennes questions, ni configurations candidates, ni réponses, ni scores, ni final interne. Consigner toute exposition antérieure et tout conflit de rôle; si une annotatrice a réglé le moteur ou vu les jeux, ne pas déclarer son travail indépendant sans cette réserve.
2. Déclarer avant rédaction les tailles, les langues FR/EN, la diversité souhaitée, les critères d’inclusion, le partage développement/final, les métriques et les critères d’acceptation. Choisir les thèmes depuis les seuls documents et réserver le final avant expérimentation. Les traductions appariées ne sont pas des observations indépendantes.
3. Hind rédige des questions naturelles, sans copier les phrases justificatives, couvrant cas simples, besoins de plusieurs passages et demandes absentes. Pour chaque question, enregistrer identifiant, langue, répondabilité et réponse de référence courte; pour chaque page pertinente, nom exact du PDF, page physique (première page du PDF = 1), extrait exact et raison de pertinence. Examiner les autres pages susceptibles de compléter la réponse. Déclarer explicitement les limites d’exhaustivité.
4. Asmaa juge séparément les mêmes questions depuis les PDF, sans voir les pages ni décisions de Hind et sans moteur. Annoter les passages : 0 = sans lien, 1 = contexte utile, 2 = preuve partielle, 3 = preuve suffisante pour un élément de réponse. Enregistrer aussi les éléments requis et les passages complémentaires; un passage fidèle peut être non pertinent.
5. Comparer seulement après gel des deux lectures. Conserver les annotations initiales, désaccords et décisions motivées. Ne pas effacer les désaccords; une question ambiguë peut être exclue avec motif avant exécution. Un responsable arbitre ou conserve plusieurs jugements si aucun accord n’est possible. Pour les demandes absentes, expliquer ce qui manque et pourquoi une mention voisine ne suffit pas.

## Gel et mesure

Conserver le JSON final hors Git, avec `sets`, puis `use`, `answerable` et `unsupported`; une question répondable contient `id`, `question`, `pages` (PDF vers liste de pages physiques), ainsi que les jugements de passages et extraits. Enregistrer les empreintes SHA-256 du jeu, des PDF, du manifeste, des passages, du protocole et de la version de code. Publier un sceau sans questions, pages ou thèmes et le committer avant toute ouverture au développeur. Verrouiller la référence, les candidats et leurs paramètres avant mesure; aucune adaptation après lecture du final.

Le responsable évalue les mêmes jugements pour chaque candidat. Présenter Hit@K, MRR, Recall@5 avec toutes les pages jugées pertinentes au dénominateur, nDCG, refus corrects et faux refus. Rapporter effectifs, dépendance des paires et désaccords; ne pas présenter ces petits échantillons comme une qualification industrielle.

## Annotation des résultats en aveugle

Après gel, un responsable anonymise et mélange les résultats des systèmes. Hind et Asmaa jugent séparément chaque passage retourné avec la même échelle 0–3, puis l’exactitude, la couverture et l’utilité de la réponse. Pour chaque citation, vérifier identifiant connu, titre, page physique, extrait non vide présent exactement sur cette page, et soutien réel de l’affirmation associée. Séparer fidélité textuelle et pertinence sémantique. Noter les affirmations non étayées et les refus injustifiés. Conserver les deux lectures puis l’arbitrage, avant de révéler les noms des systèmes.

Le rapport nomme les annotatrices, leurs rôles et expositions, les dates, les accords/désaccords et les limites. Le jeu interne ne constitue jamais une annotation externe; une indépendance humaine ne se revendique qu’à partir de ce travail réellement effectué et tracé.
