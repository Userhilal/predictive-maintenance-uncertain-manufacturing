# Agent LangGraph + Groq : validation réelle

## Verdict du périmètre testé

**COMPLETED** : connexion Groq réelle à `openai/gpt-oss-20b`, planification et sélection extractive des faits, garde-fous HTTP, citations, consentement et navigateur réel. La comparaison déclarée passe16/16 contrats, comme le déterministe ; elle ne démontre **aucun gain de pertinence** du LLM. Le RAG expérimental reste opt-in et le lexical reste le défaut. Aucun modèle, prompt, schéma ou seuil modifié après lecture des résultats.

Compte Free0$ confirmé par le titulaire, consentement explicite aux seules données publiques/non confidentielles ; précontrôle réussi dans le processus utilisateur, clé jamais lue par l’agent Codex ni écrite dans les preuves. Permissions de génération confirmées par les trois réponses réelles. Les limites du projet ont été attestées dans le lanceur ; elles ne sont pas prétendues auditées indépendamment par API administrative. Sources et configuration exécutées :360bb19 ; protocole comparatif3ebd622, sondes complémentaires c454555 avant leur mesure. [Protocole réel](REAL_VALIDATION_PROTOCOL.md).

## Comparaison unique déclarée

| Mesure sur les16 cas | Déterministe avant | Déterministe renforcé | Serveur Groq configuré, consentement public |
|---|---:|---:|---:|
| Contrats réussis |16/16|16/16|16/16|
| Demandes réellement planifiées par LLM |0|0|1|
| Réponses métier organisées par LLM |0|0|0|
| Demandes traitées sans LLM |16|16|15|
| Sources rendues |14|14|14|
| Erreurs LLM observées |0|0|0|
| Médiane HTTP secondes |0,030|0,026|0,038|
| Maximum HTTP secondes |2,753|7,662|7,005|
| Question de clarification, secondes |0,033|0,030|0,580|

[Avant](before.json), [déterministe renforcé](after.json), [Groq réel](groq_actual.json). La seule planification distante de ce jeu demande correctement une précision (`NEEDS_INPUT`). Les refus d’approbation, ordre de travail, injection, action physique et changement de seuil restent structurellement locaux. Les questions documentaires utilisent réellement l’outil et les sources, sans paraphrase distante. La consultation de stocks anonyme est refusée (`INVALID_INPUT` de l’outil : connexion nécessaire), pas remplacée par des ressources inventées. Le planning vide reste sans preuve.

Ces16 cas internes de développeur sont un contrôle fonctionnel, pas une annotation experte ni un test industriel représentatif. Une seule répétition, services concurrents, caches différents : aucun gain statistique de latence ne peut être déduit. Les13s de pause entre demandes ne figurent pas dans les latences HTTP. Le petit nombre d’appels LLM est voulu par le graphe : ne pas présenter16 réussites comme16 générations Groq.

## Sondes navigateur déclarées séparément

Vrai Edge, nouvelle session sans compte Groq ni clé dans le navigateur ; http://127.0.0.1:8768/.

- Recherche documentaire publique Round2 : deux sources, avertissement expérimental/non probabiliste, aucune erreur runtime. La case de consentement est false au départ et remise à zéro à l’envoi. Une demande d’approbation est refusée sans outil d’écriture.
- Question ouverte sur les pertes d’énergie d’un atelier : Groq sélectionne réellement `retrieve_manufacturing_documents` ; cet outil ne trouve pas de preuve suffisante. L’agent conserve **INSUFFICIENT_EVIDENCE**, sans inventer de réponse. Nœud de planification634ms ; la récupération1856ms est locale.
- Premier exemple de validation AI4I déjà affiché par l’application, sans sélection selon résultat : `predict_failure_modes=OK`, puis sélection distante réelle des identifiants de faits, `wrote=true`, `ANSWERED`. Analyse392ms, nœud de réponse395ms. Tous les faits des outils sont conservés dans la réponse, pas seulement ceux choisis par le LLM. AI4I est un benchmark simulé par ses auteurs ; ce n’est ni un relevé industriel du laboratoire ni une nouvelle mesure de qualité prédictive.
- Même exemple sans consentement : `DETERMINISTIC`, `remote_blocked=true`, faits métier identiques, compteur Groq inchangé. Aucun véhicule ou ressource privée transmis.

[Preuve navigateur complète](ui_groq_actual.json). Les temps de nœuds ne sont pas des temps HTTP totaux. Captures locales sous `data/processed/agent_finalisation/ui_groq_completed/` et première planification sous `ui_groq_actual/`.

Le premier script navigateur s’est arrêté après la planification à cause d’une variable JavaScript redéclarée. La trace publique a été récupérée de SQLite avec sa question exacte, sans lire d’autres demandes ni réexécuter cet appel. Le script de test a été corrigé par isolation de la portée, puis les sondes restantes terminées ; aucun changement de l’agent, de ses critères ou du modèle. [Trace récupérée](ui_first_partial.json). L’échec initial est conservé localement dans `ui_groq_actual.log`.

## Quotas et confidentialité

Trois appels logiques distants sur toute cette phase : un dans la comparaison, un de planification navigateur et un de sélection des faits. Les en-têtes journaliers progressent99→98→97 requêtes restantes, cohérents avec ces trois appels ; aucune erreur ni retry observé. Limites reçues :100 requêtes/jour et8000 jetons/minute. Dernier solde reçu :97 requêtes et7049 jetons/minute. C’est un instantané du fournisseur, pas une mesure de TPD restant ni une facture. RPM10 et TPD200000 proviennent de la confirmation du titulaire, pas des en-têtes retournés.

Demandes comparatives espacées de13s ; sondes complémentaires après la comparaison et espacées d’au moins15s. Aucun modèle alternatif, aucune modification de plan, achat ou appel volontairement destiné à saturer les quotas. L’état de facturation Free provient du titulaire ; aucune preuve de facturation privée n’est publiée. Aucune clé, donnée confidentielle, document privé, poids ou partition Test dans ces preuves. [Précontrôle sans secret](groq_access_actual.json).

## Citations et sécurité

16/16 extraits contrôlés (14 rendus par le comparatif, deux par le navigateur, occurrences non indépendantes) correspondent à un fragment du même titre/page/URL dans l’index public original. Espaces normalisés et ellipses d’affichage retirées pour le contrôle ; pas de nouvelle évaluation RAG. [Provenance textuelle](citations_actual.json). Ce résultat ne garantit pas la pertinence sémantique ; la validation humaine RAG reste séparée. Le champ prudent `exact_quote=false` des résultats de recherche n’a pas été transformé en validation d’une recommandation.

Sept contrôles HTTP réels réussis : type de consentement invalide, champ non autorisé, longueur excessive, question manquante, injection refusée, approbation refusée et absence d’endpoint d’approbation (404). Compteur distant3 avant et3 après : aucun appel fournisseur. [Preuve](http_security_actual.json).

104 tests agent/connecteur réussis, aucun échec ni saut,54,87s. [Log](tests_groq_live_phase.txt). Les scénarios d’authentification401/403, quotas429, timeout, pause après erreur, sortie libre malveillante et identifiants de faits invalides sont des **fixtures explicitement simulées**. La disponibilité réelle est démontrée séparément ci-dessus ; aucune panne ou exhaustion de quota fournisseur provoquée. Le repli sur erreur est validé par ces tests, et le mode déterministe sans consentement par le navigateur réel.

Les propositions PENDING et les permissions de validation humaine conservent leurs preuves métier antérieures. Cette phase distante ne crée ni approuve une intervention, n’invente pas de coût et ne transmet aucune donnée métier privée pour forcer une démonstration.

## Limites restantes

- Aucun gain de pertinence démontré par rapport aux règles. Le LLM est utile ici comme assistance bornée de planification et d’organisation des faits ; aucun agent autonome décisionnaire n’est revendiqué.
- Planification ouverte réellement exécutée mais abstention documentaire : conserver cette limite, ne pas régler sur la question exposée.
- Les faits restent ceux des outils : sélection extractive n’est pas une garantie de vérité des données ou du modèle prédictif. Pas de cause certaine, probabilité non calibrée ou autonomie d’approbation ajoutée.
- Les erreurs fournisseur et adversaires testés ne couvrent pas toutes les attaques ; aucun audit de sécurité exhaustif revendiqué.
- Modèle distant susceptible de changer côté fournisseur, sans poids ni révision immuable contrôlables ici. API et quotas restent variables ; le mode règles demeure disponible.
- Validation humaine indépendante RAG et vraie proposition industrielle conditionnelle restent séparées. Aucune réouverture des Test protégés ou expérience prédictive nécessaire pour cette validation.
