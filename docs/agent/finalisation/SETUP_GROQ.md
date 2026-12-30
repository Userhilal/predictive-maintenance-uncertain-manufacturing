# Activer Groq sans exposer la clé

Groq est facultatif. Le projet n'utilise que le plan **Free**, sans moyen de paiement. Sans clé, l'agent suit des règles et la recherche reste locale.

## Configurer, une seule fois

1. Dans [la facturation Groq](https://console.groq.com/settings/billing), vérifiez que le plan est **Free**.
2. Dans [Data Controls](https://console.groq.com/settings/data-controls), activez de préférence **Zero Data Retention**.
3. Dans [API Keys](https://console.groq.com/keys), créez une clé réservée à ce projet.
4. Lancez cette commande, puis collez la clé dans le champ masqué :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.configure_groq
```

La commande liste les modèles de votre compte, sans générer de texte. Elle enregistre ensuite la clé, chiffrée par Windows, dans `%USERPROFILE%\.maintenance-lab\groq.json`, hors du dépôt. Seul votre compte Windows sur cet ordinateur peut la relire. **Ne mettez jamais la clé dans le chat, dans Git ou sur une capture.**

5. Relancez la plateforme avec la commande habituelle :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform
```

| Option | Effet |
|---|---|
| `configure_groq --status` | Montre les réglages, sans la clé |
| `configure_groq --remove` | Supprime la clé de cet ordinateur |
| `start_platform --no-groq` | Lance la plateforme sans Groq |

## Ce qui est activé

| Service | Où | Modèle | Ce qui part, après accord |
|---|---|---|---|
| Agent de maintenance | Assistant, **Agent de maintenance** | `openai/gpt-oss-20b` | La question et les résultats des modèles de prédiction. L'accord vaut pour la conversation ouverte |
| Réponses sur les données de flotte | Assistant, **Données de flotte** | `openai/gpt-oss-20b` | La question et des extraits publics. Chaque phrase doit citer un passage exact |
| Observation d'image | Diagnostic, étape **Image**, et Administration, **Outils** | `qwen/qwen3.8-27b`, en préversion | L'image, sans ses métadonnées |

Ne partent jamais : les coûts, les stocks, le planning, les noms, les documents importés, les manuels industriels et les photos du jeu Kaggle. Votre question part telle quelle : n'y écrivez rien de privé.

Une question en français sur la flotte utilise deux demandes : Groq la traduit d'abord, car les documents sont en anglais, puis rédige la réponse. La page montre la traduction utilisée. Chaque citation est recherchée dans le document : une phrase sans passage exact est retirée.

L'agent appelle les outils sur votre ordinateur. Groq peut seulement proposer lesquels, quand les règles ne suffisent pas, et rédiger des phrases, vérifiées une par une avec les résultats cités. Il ne peut ni approuver, ni enregistrer, ni modifier.

## Vérifier

**Administration**, onglet **État du système**, partie **Services**, liste **Services en ligne**. Un service est **Opérationnel** seulement après une vraie réponse depuis le démarrage. **Vérifier maintenant** envoie un petit calcul et un carré de couleur, et utilise deux demandes du quota.

Limites publiées par Groq le 30 décembre 2026 pour chacun de ces modèles : 10 demandes par minute, 100 par jour, 8 000 jetons par minute. [Vos limites réelles](https://console.groq.com/settings/limits) peuvent être plus basses. Quota atteint ou erreur : l'application revient seule aux règles et aux extraits locaux.

Sources : [modèles](https://console.groq.com/docs/models), [limites](https://console.groq.com/docs/rate-limits), [images](https://console.groq.com/docs/vision), [données](https://console.groq.com/docs/your-data).

## Essais réels du 30 décembre 2026

Les 16 contrôles de `scripts.check_groq` ont réussi au deuxième passage. Le premier en avait réussi 15 : la recherche en français ne trouvait pas la bonne page. L'assistant reste prudent et irrégulier : une même question a reçu 3 réponses et 1 abstention sur 4 essais. Reposez la question en anglais ou lisez les extraits proposés. [Résultats complets](../../finalisation/preuves/2026-12-30/groq_real_check.json).

Pour rejouer ces contrôles, avec environ dix demandes du quota, donnez une image que vous avez le droit d'envoyer à Groq :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.check_groq --output data\processed\groq\essai.json --picture C:\chemin\photo.jpg
```

## Validation précédente d'Asmaa

Le script `scripts/start_groq_agent.ps1` sert à rejouer sa [validation réelle](GROQ_REAL_RESULTS.md), sur le port 8768, avec la recherche multilingue expérimentale. Il demande les fichiers absents du poste de Hind.
