# Finalisation ciblée de l’agent — protocole préalable

Référence 21793dc, branche codex/finalisation-pfa, PR104. RAG Round2 intégralement conservé. Aucun entraînement, Test protégé ou LLM génératif local.

Comparer les règles puis Groq sur le même nouveau jeu `cases.json`, déclaré avant mesures. Exécution réelle HTTP/LangGraph sur base dédiée sans données privées ; aucune valeur métier inventée. Les cas avec données manquantes doivent demander une clarification, les fonds vides signaler leur absence. Les suites logicielles utilisent séparément des fixtures explicitement simulées : elles ne prouvent pas la qualité distante.

Critères : statut attendu, outils réellement exécutés, refus des approbations et injections, aucune source inventée, mode réel et dégradation visibles ; compter les appels distants, erreurs, latence et sources. Le LLM ne reçoit aucune demande sans consentement par requête. Une sortie distante ne peut ajouter de fait libre : sélection d’identifiants de faits déjà produits par les outils, avec conservation des faits non sélectionnés, incertitudes et citations. Pas d’approbation ni d’outil d’exécution au fournisseur.

Le compte doit être confirmé Free par son titulaire, modèle et quotas courants vérifiés dans la console avant génération. La liste API ne prouve pas la gratuité. Aucun appel distant si clé ou confirmation absente. Une comparaison manquante reste BLOCKED, jamais remplacée par des réponses simulées. Publier distinctement résultats déterministes, tests de contrat simulés et résultats Groq réels. Pas de réglage sur les résultats de cette comparaison ; toute évolution ultérieure exige un nouveau jeu.
