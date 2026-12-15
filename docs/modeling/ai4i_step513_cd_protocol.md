# AI4I Tasks C and D — Protocol before analysis

Use the pinned Task B manifest and binary, unchanged candidate environment and
Train-fitted transformations. Verify all previous output hashes, original code and
dependency files (historical Git blobs allowing recorded Windows line endings),
and every previously locked package version. Separate the new explain group.
Reuse only. Require matching Validation identities, labels, raw and calibrated
outputs and tree mean at absolute 1e-12, relative zero. No fitting, Test,
threshold selection or policy change. Use only pinned split-specific Validation
metadata after checking labels, types and numeric transformations. Historical
flags cannot enter scoring or selection.

- MDI for eight columns and sum for type. Validation permutation by six groups.
  Reset NumPy default_rng(42) per group for the same 30 shuffled orders.
  Jointly shuffle all three type columns. Record original AP minus shuffled AP
  (positive RF score) and shuffled minus original Brier after archived sigmoid.
  Report means, sample SD and empirical quantiles, including negative differences.
  Random shuffle spread does not quantify generalization. Correlation may mask
  importance or create atypical operating combinations. MDI favors variables
  offering more split candidates and reflects weighted training splits.
- Exact TreeSHAP, tree_path_dependent with fitted Train node weights only,
  model_output raw, class index 1 after checking classes [0,1]. Verify every
  base plus eight contributions against RF predict_proba[:,1] at atol 1e-8,
  rtol 0 (allow accumulated floating point error across 200 trees, well below
  plotted precision). Explain the uncalibrated probability, never sigmoid as
  additive. Compare mean absolute contributions, summing signed type effects
  per row before absolute value for group summaries. This grouping is descriptive.
  Show signed effects vs physical values and descriptive quartile contrasts.
- Use all nine FN, top five FP by sigmoid, and TP and TN at indices
  floor(q*(n-1)) after increasing sigmoid sort for q=.1,.3,.5,.7,.9.
  Also tag the five most dispersed Validation rows overall. Resolve ties by
  ascending UDI, merge duplicate selections and retain all tags. These are
  illustrative cases, not representative prevalence estimates.
- Compare full confusion groups, highest five FP, top five dispersion and FN by
  mechanism. Contrast mean score with tree spread and fraction of individual
  tree scores >= 0.5 (descriptive only). Retain Task B review rank <=149 and
  threshold 0.16. Pending reviews are unresolved. No causal inference.
- Write all individual and graphical outputs only under a new ignored UTC folder.
  Aggregate reporting only in Git. Preserve Task A and B unchanged.
