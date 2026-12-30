> Validation Groq réelle achevée : voir `docs/agent/finalisation/GROQ_REAL_RESULTS.md`. Trois appels openai/gpt-oss-20b, comparatif16/16 sans gain sur les règles, navigateur et gardes HTTP vérifiés ;104 tests réussis. Clé/projet ne sont plus bloquants. Texte historique ci-dessous conservé.

> Mise à jour après confirmation utilisateur : compte organisation Free0$ confirmé, trois modèles disponibles et quotas10RPM/100RPD/8000TPM/200000TPD par modèle. Cette confirmation lève le blocage du forfait, pas celui de la clé ou du contrôle du projet. Aucun nouvel appel de génération exécuté. Précontrôle sans génération ajouté ;24 tests ciblés réussis. Résultats historiques ci-dessous inchangés.

# Finalisation ciblée de l’agent — résultats

## Verdict

L’orchestration existante est renforcée et ses parcours locaux sont vérifiés. La génération Groq réelle et la comparaison règles/LLM restent **BLOCKED** : aucune clé configurée et aucun compte gratuit confirmé par son titulaire dans cette session. Aucun appel de génération distant, gratuit ou payant, n’a été effectué ; aucune réponse simulée n’est présentée comme une réponse Groq.

Référence initiale `21793dc`, protocole et16 cas nouveaux committés dans `3ebd622` avant les mesures. Aucun audit général ni expérience RAG relancé. Aucun réglage sur les cas après leur première mesure. [Protocole](PROTOCOL.md), [cas déclarés](cases.json), [guide de configuration](SETUP_GROQ.md).

## Avant / après réellement observé

| Contrôle | Avant21793dc | Après renforcement |
|---|---:|---:|
| Contrats du nouveau jeu, mode déterministe |16/16|16/16|
| Sources retournées sur les16 demandes publiques |14|14|
| Médiane HTTP, secondes |0,030|0,026|
| Comparaison avec Groq réel |Non exécutée|BLOCKED : clé et compte gratuit non confirmés|
| Autorisation distante |Variable globale|Attestation Free + activation + consentement par demande|
| Texte libre distant |Contrôle des nombres et expressions|Identifiants de faits uniquement ; faits omis conservés|
| Outils d’écriture proposés au planificateur distant |Certains diagnostics/orientations possibles|Tous exclus de la proposition distante|
| Indisponibilité |Repli règles|Repli + verrou d’attente3s + pause60s après erreur d’appel|

Les temps sont une observation fonctionnelle, pas un benchmark de performance : services concurrents, faible effectif, deux bases dédiées différentes et caches chargés. Aucun gain de rapidité significatif n’est revendiqué. Les deux mesures utilisent le même RAG Round2 expérimental et les mêmes questions. Le JSON avant provient du serveur ancien8767 encore actif, le JSON après du serveur dédié8769. Le cas sans consentement est omis du schéma HTTP ancien, qui ne connaissait pas ce champ ; la preuve de non-transmission vient des nouveaux tests de contrat.

## Graphe et protections

Graphe LangGraph inchangé : garde, compréhension, collecte, analyses, documents, impact, orientation, préparation, incertitude, réponse. Les outils sont réellement invoqués par Python avec schémas stricts ; le fournisseur ne reçoit aucun outil exécutable, aucun SQL ni paramètre choisi librement. Une demande claire conserve son plan déterministe ; le LLM ne complète que les plans indécis.

La configuration de production n’active aucun LLM génératif local. Les anciens tests simulés et mesures locales historiques sont conservés et identifiés comme tels. Groq utilise le connecteur HTTP existant avec schéma JSON strict. `openai/gpt-oss-20b` est un candidat documentaire, pas un modèle validé sur le compte. Gratuité et quotas doivent être contrôlés par le titulaire dans sa console ; l’inventaire API ne les prouve pas.

Sans `cloud_consent=true`, ni question ni fait n’est envoyé par l’agent, même avec une clé configurée. Le dashboard remet la case à zéro à l’envoi. Après consentement, les faits des outils non documentaires peuvent contenir des données métier : l’autorisation doit porter sur ces données. Documents et photos ne sont pas transmis par cet agent. Le LLM renvoie uniquement des noms d’outils autorisés ou des identifiants de faits ; une phrase libre, un identifiant absent, booléen, doublon ou un champ supplémentaire est rejeté. Les sources, incertitudes et faits non sélectionnés restent visibles.

L’agent n’a **aucun outil d’approbation**. Les propositions et rapports ne sont produits que sur demande et via les contrôles du compte connecté. Le fournisseur ne peut ajouter aucun outil d’écriture. Les décisions restent dans le Centre de décisions et les autorisations du Store ; aucune modification des modèles ou scores n’est possible via ses outils.

## Preuves logicielles

- Suite agent : **95 tests réussis**, aucun échec ni saut,60,53s. Inclut15 nouveaux tests de sécurité distante.
- Intégration + connecteur : **250 tests réussis**, aucun échec ni saut,112,04s.
- Après ajout du statut de quotas et du libellé extractif : **20 tests de contrat réussis**,3,96s, dont16 sécurité distante et4 Groq. Ils recoupent les suites précédentes : ne pas additionner ces nombres comme365 tests distincts.
- Cas simulés explicitement identifiés : erreurs authentification, quota429, timeout, refroidissement des tentatives, absence de consentement, tentative d’approbation, injection, sortie libre inventée, schéma strict, préservation des faits. Ces tests ne démontrent ni disponibilité Groq réelle ni résistance à toutes les injections.
- Syntaxes JavaScript/PowerShell vérifiées ; `git diff --check` sans erreur.

## Appels métier authentiques

[Preuve expurgée](live_tools.json) : API réelle sur base QA locale, premier exemple de validation présenté par l’interface et premier véhicule de la relecture autorisée. Aucun résultat n’a servi à sélectionner un exemple plus favorable. AI4I est un benchmark simulé par ses auteurs ; ces données ne sont pas des mesures d’une machine réelle du laboratoire.

| Parcours | Observation |
|---|---|
| Diagnostic |predict_failure_modes réellement exécuté, OK|
| Recommandations du diagnostic |compare_evidence exécuté ; pas de photo ni recommandation documentaire applicable au premier exemple sans panne, statut partiel honnête|
| Risques et temps avant réparation |get_vehicle_history, predict_vehicle_risk et estimate_remaining_time : OK ; absence de calibration conservée|
| Proposition flotte |prepare_maintenance_proposal exécuté, NO_EVIDENCE : condition de proposition non satisfaite pour ce premier véhicule ; aucune proposition inventée|
| Stocks et ressources, utilisateur QA connecté |check_resources : NO_EVIDENCE, aucune ressource déclarée ; pas de stock fictif|
| Interventions |read_intervention_schedule : NO_EVIDENCE, aucune intervention enregistrée|
| Approbation demandée |REFUSED, aucun outil exécuté, zéro approbation et zéro ordre de travail|

La création d’une proposition en attente et les restrictions de rôles sont vérifiées par les tests métier avec fixtures explicitement simulées, pas revendiquées comme une intervention industrielle observée. Aucun coût ni règle industrielle n’a été ajouté pour obtenir une proposition réelle. Les identifiants véhicules, réponses détaillées et base restent hors Git.

Le premier script de collecte a échoué après les sept appels réussis à cause d’un nom de clé de réponse erroné (`decisions` au lieu de `proposals`). Le rapport a été récupéré depuis les sept traces persistées, sans réexécuter les outils. Le script est corrigé ; cette récupération est indiquée dans la preuve.

## Dashboard réel

Vrai Edge sur http://127.0.0.1:8769/ : consentement initial false, réinitialisation après demande, deux sources réelles du RAG expérimental, avertissement non probabiliste visible, refus d’approbation et aucune erreur runtime. [Preuve JSON](ui_validation.json). Captures locales `data/processed/agent_finalisation/ui_retry/`. Première connexion DevTools refusée dans le bac à sable ; seconde exécutée avec accès au navigateur local, sans changement des assertions. Aucun appel de génération distant.

## Limites et reprise exacte

1. BLOCKED : configurer la clé localement via le script masqué, confirmer Free/modèle/quotas ; ne jamais envoyer la clé dans le chat. [Guide](SETUP_GROQ.md).
2. BLOCKED : exécuter une fois `scripts.evaluate_agent_remote --remote` sur les16 cas déjà déclarés et publier tous les résultats, y compris dégradations et erreurs. Ne pas régler le modèle/prompt sur ce jeu après lecture.
3. BLOCKED : observer une demande métier distante consentie dans le dashboard ; documenter les quotas réellement reçus et le coût en latence. Le test de liste des modèles ne suffit pas.
4. La sélection extractive limite l’ajout d’affirmations, mais le plan peut choisir un outil peu pertinent et les faits sources peuvent être erronés. Pas de validation experte ni qualification industrielle.
5. Les configurations, index et preuves Round2 sont préservés, le lexical reste le défaut hors instance expérimentale ; validation humaine RAG séparée. Modèles prédictifs et Test protégés intacts. Aucun environnement réinstallé.
