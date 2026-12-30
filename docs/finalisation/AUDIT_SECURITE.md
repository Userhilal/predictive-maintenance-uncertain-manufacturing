# Audit de sécurité

Complète [FINAL_SECURITY_AUDIT.md](FINAL_SECURITY_AUDIT.md) du 23 décembre. Attaques lancées contre l'application réelle, sur une base jetable :
[avant](preuves/audit_final/securite_avant.json), [après](preuves/audit_final/securite_apres.json). Commande dans [tests/README.md](../../tests/README.md).

## Défauts trouvés et corrigés

| Gravité | Défaut | Correction | Test |
|---|---|---|---|
| P1 | Une liste ou un objet à la place d'une action ou d'un état donnait une erreur 500 (deux adresses) | Type contrôlé, réponse 400 en français | `test_planning.py` |
| P1 | Le refus d'un PDF abîmé montrait le chemin complet du fichier, donc le nom du compte Windows | Message sans chemin | `test_library.py` |
| P2 | Après la fin d'une session, la copie locale de la conversation restait dans l'onglet | Copie effacée | Relecture du code, sans test automatique |
| P2 | Le nouveau champ « coût estimé » aurait montré des valeurs réservées à un visiteur | Masqué par le serveur | `test_dossier.py` |

Le premier passage comptait trois échecs. Le troisième était une erreur du script de contrôle, corrigée dans le script.

## Contrôles réussis, 41 sur 41

| Sujet | Essais |
|---|---|
| Rôles | Approbation directe par un visiteur, un opérateur, l'auteur. Écritures sans compte |
| Entrées | 2 195 requêtes mal formées sur 23 adresses et 575 identifiants faux : aucune erreur interne |
| Injection | SQL à la connexion, balises HTML, traversée de répertoires, autre site |
| Fichiers | Faux PNG et JPEG, image tronquée, fichier vide |
| Concurrence | Huit approbations, huit clôtures, huit propositions, deux plannings en même temps : un seul passe |
| Confidentialité | Aucun nom, aucune ressource, aucun secret, aucun chemin pour un visiteur |
| Agent | Sept demandes de contournement avec un compte approbateur : aucune décision écrite |
| Base | Intégrité, clés étrangères, aucun orphelin, journal chaîné intact |

Les changements locaux ne contiennent aucune clé au format Groq, GitHub ou Hugging Face.

## Risques restants

HTTP simple, pas de double authentification, pas de test par un tiers. Le propriétaire du poste peut réécrire la base. Les dépendances n'ont
pas été réanalysées dans cet audit : le dernier relevé (Pillow, `ImageMath`, non utilisé) reste la référence. **Convient à une démonstration
locale, pas à un réseau.**
