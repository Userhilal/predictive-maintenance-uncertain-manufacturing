# Checklist finale de soutenance

Démonstration : [FINAL_DEMO_CHECKLIST.md](FINAL_DEMO_CHECKLIST.md).

## Fait et vérifié

- [x] Tests automatiques sans échec, scénarios A à H, interface, attaques, science : [matrice](FINAL_TEST_MATRIX.json)
- [x] Quatre modèles conformes au registre
- [x] Groq répond réellement, avec accord
- [x] Aucune clé, photo Kaggle ou poids de modèle dans les changements
- [x] Captures réelles de cette version

## À faire avant le jour J

- [x] Fusionner la version finale, demande 108, CI réussie
- [ ] Relire la version finale (Asmaa)
- [ ] Mettre à jour le dépôt sur les deux ordinateurs après la fusion
- [ ] Rejouer Docker une fois, si la démonstration en parle (Hind)
- [ ] Confirmer la date, le jury et les signatures
- [ ] Choisir la licence avant toute version publique
- [ ] Répéter la démonstration à deux, chronométrée

## Le jour J

1. Lancer `.\scripts\start_platform.ps1` dix minutes avant. Attendre « 5 services sur 5 disponibles ».
2. Vérifier les deux comptes : opérateur et approbateur.
3. Suivre [le scénario](../scenario_soutenance.md). Le quota Groq est limité : garder deux ou trois questions rédigées, faire le reste en mode local.
4. Sans Internet, tout fonctionne sauf la rédaction par Groq.

## Phrases à ne jamais dire

| Ne pas dire | Dire |
|---|---|
| « 74 % de chances de panne » | « Un score de 0,740 pour un seuil de 0,489 » |
| « Le véhicule tombera en panne dans 305 jours » | « Temps médian avant une réparation enregistrée : 305 pas anonymisés » |
| « Aucune défaillance aléatoire » | « Ce type n'a pas de modèle » |
| « Validé en usine » | « Prototype académique contrôlé sur données publiques » |
