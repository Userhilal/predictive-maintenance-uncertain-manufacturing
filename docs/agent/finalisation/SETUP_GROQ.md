> Validation Groq réelle achevée : voir `docs/agent/finalisation/GROQ_REAL_RESULTS.md`. Trois appels openai/gpt-oss-20b, comparatif16/16 sans gain sur les règles, navigateur et gardes HTTP vérifiés ;104 tests réussis. Clé/projet ne sont plus bloquants. Texte historique ci-dessous conservé.

> Mise à jour : le titulaire confirme le plan Free0$ et les quotas organisation10RPM,100RPD,8000TPM,200000TPD pour les trois modèles cités. Démarrage exclusivement sur openai/gpt-oss-20b. Restent à vérifier : permissions/quotas propres au projet, clé locale et génération réelle. Le script demande désormais le contrôle du projet avant la clé, puis exécute seulement GET/models avant de démarrer le dashboard. Il distingue inventaire accessible et permission de génération non encore testée.

# Configuration distante sans exposer la clé

L’agent déterministe fonctionne sans compte. Le connecteur Groq est implémenté mais sa génération réelle n’a pas été validée sur ce poste faute de clé et d’attestation du compte gratuit. Ne jamais envoyer la clé dans le chat, Git, une capture ou une commande contenant sa valeur.

1. Dans [Groq Console](https://console.groq.com/), vérifier le plan **Free**, absence de facturation automatique, permissions du projet, modèle et quotas réellement affichés dans [Limits](https://console.groq.com/settings/limits). La documentation publique ne prouve pas les droits de votre compte. Contrôler également [Data Controls](https://console.groq.com/docs/your-data).
2. La documentation consultée le 30 décembre 2026 liste `openai/gpt-oss-20b` dans les limites Free (10 RPM,100 RPD,8000 TPM,200000 TPD) et parmi les modèles à schéma JSON strict. Ces valeurs sont indicatives, variables et ne sont pas une vérification du compte. Ne pas reprendre automatiquement d’anciens identifiants Llama. Sources : [modèles](https://console.groq.com/docs/models), [limites](https://console.groq.com/docs/rate-limits), [sorties structurées](https://console.groq.com/docs/structured-outputs).
3. Créer une clé restreinte au projet. Depuis le dépôt, dans PowerShell :

```powershell
.\scripts\start_groq_agent.ps1 -Model "openai/gpt-oss-20b" -VerifiedFree
```

Le commutateur est une attestation du titulaire, pas une détection automatique de facturation. Le script demande la clé masquée, la conserve uniquement dans l’environnement temporaire du processus et restaure les variables à l’arrêt. Aucun `.env` n’est créé. Un administrateur du poste peut accéder aux processus : utiliser un poste de confiance. Une clé exposée doit être révoquée dans la console.

L’instance dédiée est http://127.0.0.1:8768/. Si le port est occupé, utiliser `-Port 8770` ; aucun service existant n’est arrêté. La base QA reste locale, `data/processed/agent_finalisation/app.sqlite3`.

4. Vérifier `/api/agent/status` : modèle listé par le compte, mode configuré, politique `extractive_fact_selection`. L’inventaire n’est pas un test de génération. Laisser les cases décochées pour rester local. Pour une question **publique**, cocher l’autorisation d’envoi pour cette demande. Elle est remise à zéro à l’envoi. Le modèle reçoit la question et les seuls résultats des modèles de prédiction. Depuis la consolidation du 30 décembre 2026, les coûts, le stock, le planning, les noms, les photos et les passages de documents ne sont jamais envoyés. Un seul appel distant par demande. La question elle-même part telle quelle : n’y écrivez rien de privé.
5. Comparaison réelle, seulement après confirmation du modèle gratuit :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.evaluate_agent_remote --url http://127.0.0.1:8768 --remote --output data/processed/agent_finalisation/groq_actual.json
```

Ce jeu contient uniquement des questions publiques, sans identifiant métier privé. La commande autorise explicitement leur envoi ; le cas sans consentement reste local. Elle espace les demandes de13 secondes ; le compte peut imposer une limite plus stricte. Pas de charge destinée à épuiser le quota. Le statut réel de chaque réponse distingue LLM, règles et dégradation. Aucun ancien résultat n’est écrasé.

Le client utilise les appels HTTPS existants, limite le corps de réponse et les jetons, refuse les redirections et ne journalise pas les corps d’erreur. Les erreurs distantes font revenir aux règles ; une indisponibilité met les nouvelles tentatives en pause pendant60 secondes. Les en-têtes numériques de quota observés sont visibles au statut, sans révéler la clé. Les appels logiques comptés peuvent comporter les retries bornés du transport : ce n’est pas un compteur de facturation ou un quota restant garanti.

Sans clé ou compte vérifié : laisser la comparaison distante BLOCKED. Aucun remplacement par un LLM local ou des réponses préécrites.
