# Audit de sécurité

> Suite du 30 décembre : [AUDIT_SECURITE.md](AUDIT_SECURITE.md).

Mené le 2026-12-23 sur l'application locale, par relecture du code, tests automatiques et environ 950 requêtes mal formées. L'application écoute sur `127.0.0.1` seulement.

## Défauts trouvés et corrigés

| # | Gravité | Défaut | Correction | Test |
|---|---|---|---|---|
| 1 | Haute | Titre, version, empreinte et adresse d'un document confidentiel lisibles sans compte, dans un diagnostic ou un rapport | Filtre sur le serveur à chaque lecture, y compris pour les enregistrements anciens | `tests/rag/test_library.py`, UI-19 |
| 2 | Haute | Un visiteur pouvait annuler une proposition en attente en changeant l'analyse ou la photo | Auteur ou approbateur seulement. Un changement calculé sur une version ancienne est refusé | `tests/integration/test_planning.py`, `test_platform.py` |
| 3 | Moyenne | Noms des personnes lisibles sans compte | Masqués dans les décisions, dossiers, diagnostics et rapports | `test_simulation_and_follow_up.py` |
| 3 bis | Moyenne | Noms et textes libres encore lisibles sans compte : ressources et conflits (trouvé par Asmaa), motif gardé dans le journal, motif de la proposition, remarque du planning, approbateur d'un document public (trouvés par Hind en relisant) | Masqués au même endroit, y compris dans les rapports déjà enregistrés | `test_simulation_and_follow_up.py`, `test_platform.py` |
| 4 | Moyenne | Une liste ou un objet à la place d'un texte coupait la connexion (8 cas) | Réponse 400. Toute erreur imprévue donne une réponse 500 sans détail, et le détail va au journal | `test_platform.py` |
| 5 | Moyenne | Aucune limite de débit | 600 envois et 30 connexions par minute et par adresse, puis 429 | `test_simulation_and_follow_up.py` |

## Contrôles réussis

| Sujet | Constat |
|---|---|
| Authentification | Mots de passe hachés avec scrypt et sel. Blocage 15 minutes après 5 échecs. Session de 8 heures, cookie `HttpOnly` et `SameSite=Strict` |
| Autorisation | Décidée sur le serveur. L'auteur d'une proposition industrielle ne peut pas l'approuver. Une décision n'est prise qu'une fois |
| Requêtes d'une autre origine | `Host` ou `Origin` étranger : 403 |
| Traversée de chemin | 404. Les fichiers servis viennent d'une liste fixe |
| Injection SQL | Toutes les valeurs reçues sont passées en paramètres. Seuls des noms de colonnes fixes sont écrits dans les requêtes |
| Script injecté (XSS) | Textes insérés sans HTML, politique de contenu limitée aux fichiers de l'application |
| Envoi de fichiers | Taille, type et décodage contrôlés. PDF, image ou texte seulement |
| Injection de consignes | L'agent n'a aucun outil pour approuver ou fermer. Une demande qui cherche à changer ses règles est refusée (UI-17) |
| Modèles | SHA-256 vérifié avant tout chargement. Un fichier modifié arrête le démarrage |
| Journal | Chaîne d'empreintes, ajout seul |
| Secrets | Aucun trouvé dans les fichiers ni dans tout l'historique Git (formats Groq, GitHub, Hugging Face). `.env` et `data/` sont ignorés |
| Conteneur | Sans droits administrateur, système et données en lecture seule |

## Dépendances

Contrôle avec `pip-audit`.

| Environnement | Alertes | Décision |
|---|---|---|
| Application, agent, MLflow, documents | 1 : Pillow 13.0.0, CVE-2026-137940, sans correctif publié | Elle touche `ImageMath`, que le code n'utilise pas. Risque accepté, à revoir à la prochaine version |
| `vision_env` | 53 : Pillow et transformers | Ancienne expérience séparée, que l'application n'utilise pas. Ne pas l'employer avec des fichiers inconnus |

## Risques restants

- Le trafic est en HTTP simple. C'est acceptable sur un seul ordinateur, pas sur un réseau.
- Une personne qui peut écrire dans le fichier SQLite peut reconstruire tout le journal. Il détecte une erreur ou une modification partielle, pas un propriétaire malveillant.
- Un diagnostic, une évaluation et un rapport restent possibles sans compte. C'est un choix pour la démonstration.
- Pas de double authentification, pas d'annuaire, pas de test d'intrusion par un tiers.

**Conclusion : adapté à une démonstration locale, pas à une exposition sur un réseau.**
