# G1 — Audit de libération au 15 décembre 2026

**BLOCKED_PENDING_REQUIRED_APPROVAL** pour G2. Autorisation limitée à G1.
Base examinée au commit 4cba65d. Aucun accès à la partition protégée, même pour audit.
Les numéros de ligne renvoient à cette base. Les documents Markdown cités par nom
court se trouvent dans docs/modeling.

## Conditions cumulatives

Texte exact de `configs/ai4i_test_access_policy.json`, liste
`future_test_release_requirements` (lignes 32–41). F désigne le manifeste
`freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json` et le rapport
`ai4i_step513_task_f_verification.md`. Le responsable valide les choix scientifiques
internes, le vérificateur logiciel contrôle la concordance des octets. La liste ne
désigne aucun signataire externe.

| Ligne et condition | État et preuve | Pièce manquante et autorité |
|---|---|---|
| 33 “Explicit approval of the final evaluation phase” | **Bloquant**. La demande courante exclut explicitement G2. | Autorisation distincte du responsable et libération formelle documentée par l'autorité du projet. Mandat du signataire à consigner. |
| 34 “Completed model selection” | Satisfaite. ai4i_step512_validation_results.md, choix RF par AP sur Validation confirmé dans F. | Aucune pour le choix interne, responsable du projet. |
| 35 “Frozen model configuration” | Satisfaite. F, model.params et SHA du binaire Train contrôlés. | Aucune pour le gel interne, responsable et contrôle logiciel. |
| 36 “Frozen feature contract” | Satisfaite. F, inputs, huit colonnes ordonnées, standardisation Train, contrat et sources de développement contrôlés. | Aucune pour la définition, responsable. Conformité des entrées à vérifier à l'ouverture autorisée. |
| 37 “Frozen decision threshold” | Satisfaite. F, seuil inclusif 0,16 et politique complémentaire distincte. | Aucune, responsable. |
| 38 “Completed probability calibration if applicable” | Satisfaite. ai4i_step513_task_a_calibration_results.md, OOF Train, Sigmoid sur score agrégé, coefficients liés à F. | Aucune, responsable. |
| 39 “Frozen evaluation protocol” | Satisfaite. ai4i_step513_task_g_protocol.md vérifié par empreinte. Calculs G1 identifiés séparément. | Aucune pour la méthode, responsable. Le connecteur final devra être revu et figé avant usage. |
| 40 “Verified original source fingerprints” | Preuve historique disponible. ai4i_step511_technical_acceptance_evidence.md lignes 14–45, AI4I_MODEL_INPUT_DATA_VALIDATED et PASS_LOCAL_AUDIT_NO_FORMAL_SIGNOFF. G1 reconfirme les sources autorisées et les preuves A–F. | Responsable des originaux et contrôleur technique. Joindre à la libération les empreintes originales attestées. Aucune attestation nouvelle des octets protégés en G1. **Bloquer** sans référence fiable ou en cas de divergence au contrôle autorisé avant calcul. |

## Règles complémentaires et portée des accords

- `configs/ai4i_test_access_policy.json` lignes 6, 13–22, 42–44 conserve
  `"current_project_step": "5.1.1"`, `"development_loading_allowed": false`,
  `"read_only_integrity_audit_allowed": true`, `"final_evaluation_allowed_at_current_step": false`,
  `"physical_file_isolation": false`, `"original_test_file_must_remain_unchanged": true`.
  Respect vérifié en G1. Dans src/prediction/ai4i/access_policy.py lignes 40–43 et
  189–228 seules les finalités development_loading et integrity_audit existent.
  Cette dernière n'est jamais un canal d'évaluation. L'autorité de libération doit
  valider un mécanisme distinct avant tout accès. Les contrôles sont applicatifs.
- `configs/ai4i_evaluation_protocol.json` lignes 53–57, 64, 82, 86–87 impose
  `"protected_test_used_during_development": false`,
  `"final_test_access_requires_formal_release": true`,
  “Predeclare candidate thresholds, choose using validation precision-recall trade-off and documented operational preference, freeze before single protected-Test assessment”,
  “one final protected holdout evaluation only after all choices locked and formal release”,
  `"fit_requires_disjoint_or_oof_predictions": true` et `"never_fit_to_test": true`.
  Les interdictions d'entraînement, prédiction et évaluation de 5.1.1 restent historiques.
  Le seuil de référence 0,5 de cette étape ne remplace pas le seuil calibré de F.
  Sélection et calibration documentées en 5.1.2 et A–F. Libération encore absente.
- ai4i_baseline_protocol.md lignes 61–64 mentionne “Formal Stage 5/6 signoff”,
  “Supervisor decision”, “Not granted”, puis “Step 5.1.2 training authorization”,
  “Explicit supervisor authorization”, “Not granted” et “Do not mark Step 5.1.1 complete until the expanded local suite, source fingerprints, reviewer feedback and formal required approvals have been checked.”
  ai4i_step511_technical_acceptance_evidence.md lignes 69–77 confirme
  `formal_signoff_granted: false`, `step_5_1_2_training_authorized: false` et
  “Stage 5/6 review signoffs may still be required.” Suite et audit locaux réussis.
  L'acceptation académique complète reste sans preuve. Demander à l'encadrant la décision
  Stage 5/6 et les éventuels avis requis, ou une clarification de leur applicabilité.
- ai4i_step512_execution_protocol.md lignes 3, 42, 50 rapporte la consigne d'avancer et
  exige “An eventual final test run requires separate approved release and frozen choices.”
  ainsi que “Review error cases and threshold selection; record any model-selection bias and calibration limitations before requesting a protected Test release.”
  Les rapports A, C/D, E et F couvrent cette analyse interne. ai4i_step512_validation_results.md
  ligne 9 précise “The supervisor's instruction to advance was reported by the owner; it is not a formal final Test release or retrospective signoff of all preceding stages.”
  Aucun texte examiné ne désigne expressément l'encadrant comme signataire obligatoire
  de G2 ni ne spécifie la forme de signature. Ne pas confondre son rôle historique
  avec le mandat de libération, qui reste à établir.
- ai4i_baseline_protocol.md ligne 28 exige “Freeze model, feature contract, settings, score conversion, calibration strategy (if supportable), decision threshold, and the evaluation script. After formal release, perform **one final untouched Test evaluation**. No additional tuning or Test-based changes after viewing Test results.”
  Le responsable technique doit figer le code complet de la révision autorisée,
  y compris le futur lecteur. Les empreintes G1 couvrent uniquement la préparation.
- ai4i_step513_task_g_protocol.md lignes 3–12 exige “Require review of F, explicit separate owner authorization for G and all formal release conditions of the historical access policy, including source integrity and approved final phase. No automatic unlock.”
  Revue de F acquise par validation explicite du responsable dans la demande G1.
  Autorisation G2 et acte de libération absents. Le même texte impose “Verify the trusted freeze digest, exact binary, dependencies, code, feature and data contracts before any scoring. Only after authorized release use the original untouched holdout once, preserve row order and identity alignment, and fail closed on inconsistency. No imputation, exclusions, refitting, recalibration, new threshold, batch quantile, feature selection, perturbation or policy revision. No second holdout pass. Retain scores privately and report all outcomes.”
  Les vérifications sur preuves de développement sont faites. Les contrôles propres
  à l'entrée protégée sont réservés à l'unique passage après libération.
