# Phase 8 — SHAP Explainability & Counterfactual Engine Report

**Project:** CreditSetu — AI-Powered Alternative Credit Scoring for the Credit-Invisible  
**Phase:** 8 — SHAP Explainability & Counterfactual Engine  
**Status:** Completed & Verified  
**Date:** September 29, 2026  
**Explainability Engine Version:** `1.0`  
**Counterfactual Engine Version:** `1.0`  
**Score Engine Version:** `1.0`  
**Model Version:** `1.0`  

---

## 1. Phase Objective
The primary objective of Phase 8 is to implement a deterministic, authenticated SHAP explainability service for Phase 6 Machine Learning model outputs and a counterfactual sensitivity engine for the Phase 7 Credit Health Score (0–100). The implementation provides transparent, feature-level insights into prototype model predictions and actionable score sensitivity analyses for credit-invisible individuals, while strictly maintaining governance boundaries and data isolation.

---

## 2. Scope
- **Included:**
  - SHAP TreeExplainer integration for the existing Phase 6 XGBoost model (`xgboost_behavioral_v1.joblib`).
  - Feature-level contribution calculations, directions (positive, negative, neutral), and ranked contributions.
  - Bounded counterfactual analysis calculating hypothetical Credit Health Score changes through the existing Phase 7 score engine.
  - Minimal-change counterfactual search algorithm and non-prescriptive actionable suggestion generation.
  - Authenticated REST API endpoints under `/api/v1/explain/shap` and `/api/v1/explain/counterfactuals` with strict JWT user isolation.
  - Minimal frontend explainability UI cards in `frontend/src/App.jsx`.
  - Comprehensive automated unit/integration test suite (`tests/test_phase8_explainability.py`).
  - Strict governance disclaimers distinguishing model explanations from Credit Health Score determinations.
- **Excluded (Strict Governance Rules):**
  - No changes to Phase 7 pillar weights, formulas, or Credit Health Score calculations.
  - No inclusion of Phase 6 ML outputs into the Phase 7 final 0–100 score.
  - No implementation of CreditBot, lender dashboards, underwriter portals, automated loan approvals/rejections, credit limits, or interest rate calculations.
  - No real bank or RBI Account Aggregator production integrations.

---

## 3. Official Project Requirements
- **OFFICIAL REQUIREMENT:** Implement SHAP-based model explanations.
- **OFFICIAL REQUIREMENT:** Implement counterfactual / actionable suggestions for credit health analysis.
- **OFFICIAL REQUIREMENT:** Provide explainability of credit-health analysis for credit-invisible users.

---

## 4. What the Official Report Does Not Specify
The official CreditSetu project report does NOT specify:
1. The exact SHAP library configuration or explainer type.
2. The exact explainability UI design or layout.
3. The exact counterfactual search algorithm or optimization framework.
4. The exact number of counterfactual suggestions to generate.
5. The exact feature-change limits or safety boundaries.
6. The exact wording of actionable suggestions.
7. The exact mathematical definition of minimal change.

---

## 5. Engineering Assumptions & Prototype Design Decisions
- **ENGINEERING ASSUMPTION / PROTOTYPE DESIGN DECISION:** `shap.TreeExplainer` is selected as the exact explainer for the XGBoost prototype classifier.
- **ENGINEERING ASSUMPTION / PROTOTYPE DESIGN DECISION:** SHAP contributions explain the Phase 6 XGBoost model output ONLY and do NOT determine or alter the Phase 7 Credit Health Score (0–100).
- **ENGINEERING ASSUMPTION / PROTOTYPE DESIGN DECISION:** Counterfactual suggestions evaluate bounded single-feature modifications on a copy of extracted Phase 4 features passed through the deterministic Phase 7 pillar formulas.
- **ENGINEERING ASSUMPTION / PROTOTYPE DESIGN DECISION:** Minimum transaction history requirement of $\ge 3$ transactions applies to counterfactual generation; status `INSUFFICIENT_DATA` is returned if history is below threshold.
- **ENGINEERING ASSUMPTION / PROTOTYPE DESIGN DECISION:** Counterfactual changes are bounded within valid logical ranges (e.g., $0 \le \text{expense\_to\_income\_ratio} \le 1.5$, $\text{active\_inflow\_months} \le 3$, $\text{cash\_buffer\_ratio} \le 3.0$).

---

## 6. Existing Phase 6 Model Integration
The SHAP explainability engine reuses the persisted Phase 6 XGBoost model artifact (`xgboost_behavioral_v1.joblib`) stored in `backend/ml/artifacts/`. Model loading is managed safely via `load_model_artifacts()` without model retraining during inference or explanation.

---

## 7. SHAP Architecture
```mermaid
flowchart TD
    A["Authenticated User Request (JWT)"] --> B["build_user_feature_vector()"]
    B --> C["Phase 4 Features + Phase 5 Graph Features"]
    C --> D["Feature DataFrame (33 Columns)"]
    D --> E["Load XGBoost Artifact"]
    E --> F["shap.TreeExplainer(xgb_model)"]
    F --> G["Compute SHAP Values & Base Value"]
    G --> H["Rank & Classify Directions (Positive/Negative/Neutral)"]
    H --> I["Return GET /api/v1/explain/shap"]
```

---

## 8. SHAP Feature Schema
The SHAP engine reuses the exact 33-feature ordering defined in `ml.trainer.FEATURE_NAMES`:
1. Income Stability (8 features): `total_income`, `income_transaction_count`, `average_income_per_transaction`, `average_monthly_income`, `income_frequency_per_month`, `active_inflow_months`, `zero_inflow_months`, `income_coefficient_of_variation`.
2. Expense Risk (7 features): `total_expense`, `expense_transaction_count`, `average_expense_per_transaction`, `average_monthly_expense`, `expense_to_income_ratio`, `high_expense_period_ratio`, `net_cash_flow`.
3. Repayment Capacity Proxies (4 features): `average_balance`, `minimum_balance`, `ending_balance`, `cash_buffer_ratio`.
4. Business Growth Proxies (3 features): `inflow_growth_trend_proxy`, `transaction_volume_trend_proxy`, `net_cash_flow_trend_encoded`.
5. Transaction Graph Features (11 features): `unique_counterparty_count`, `incoming_counterparty_count`, `outgoing_counterparty_count`, `bi_directional_counterparty_count`, `incoming_degree`, `outgoing_degree`, `raw_total_degree`, `total_graph_amount`, `total_incoming_amount`, `total_outgoing_amount`, `max_single_counterparty_volume`.

Identifiers such as `user_id`, `email`, passwords, tokens, and database primary keys are strictly excluded.

---

## 9. SHAP Calculation Methodology
1. Extract feature array for the authenticated user using `build_user_feature_vector`.
2. Pass the single-row DataFrame to `explainer(df_features)`.
3. Extract element-wise SHAP values array $\phi = [\phi_1, \phi_2, \dots, \phi_{33}]$ and baseline expected value $\phi_0$.
4. Assign contribution direction:
   - Positive: $\phi_i > +0.0001$
   - Negative: $\phi_i < -0.0001$
   - Neutral: $|\phi_i| \le 0.0001$
5. Rank top positive contributions (descending by $\phi_i$) and top negative contributions (ascending by $\phi_i$).

---

## 10. SHAP Output Semantics
- **Positive SHAP Contribution:** "This feature contributed positively to the model output probability."
- **Negative SHAP Contribution:** "This feature contributed negatively to the model output probability."
- **Governance Disclosure:** "SHAP explains the Phase 6 prototype model output. It does not alter or mathematically determine the Phase 7 Credit Health Score."

---

## 11. Counterfactual Architecture
```mermaid
flowchart TD
    A["Authenticated User Request (JWT)"] --> B["calculate_credit_health_score() Baseline"]
    B --> C["Extract Baseline Phase 4 Features"]
    C --> D["Deepcopy Feature Dictionary"]
    D --> E["Apply Bounded Single-Feature Modifications"]
    E --> F["Recalculate Phase 7 Pillars & Final Score"]
    F --> G["Filter Positive Deltas (Score Improvement > 0)"]
    G --> H["Rank & Format Actionable Suggestions"]
    H --> I["Return GET /api/v1/explain/counterfactuals"]
```

---

## 12. Counterfactual Algorithm
1. Retrieve baseline score $S_{\text{base}}$ for authenticated user via `calculate_credit_health_score`.
2. If status is `INSUFFICIENT_DATA`, halt and return status `INSUFFICIENT_DATA` with empty counterfactual list.
3. Make an isolated deepcopy of extracted Phase 4 feature metrics.
4. Iterate over candidate permitted features:
   - Candidate 1: Reduce `expense_to_income_ratio` towards target $0.30$.
   - Candidate 2: Increase `cash_buffer_ratio` towards target $2.0$.
   - Candidate 3: Lower `income_coefficient_of_variation` towards target $0.05$.
   - Candidate 4: Increase `active_inflow_months` to $3$.
   - Candidate 5: Improve `net_cash_flow_trend` to `"POSITIVE"`.
5. For each modified candidate vector, re-evaluate pillar formulas and compute new final score $S_{\text{cf}}$.
6. If $\Delta = S_{\text{cf}} - S_{\text{base}} > 0$, create counterfactual item.
7. Sort all valid counterfactuals by score improvement $\Delta$ descending.

---

## 13. Counterfactual Safety Rules & Constraints
- **Zero Data Mutation:** All operations take place on temporary in-memory feature vector copies. Stored database transactions are never modified.
- **No Fabricated Real Events:** Suggestions do not reference unverified loan payments or fabricated EMI events ("Pay your EMI" is prohibited).
- **Valid Feature Boundaries:**
  - $0.0 \le \text{expense\_to\_income\_ratio} \le 1.5$
  - $0 \le \text{active\_inflow\_months} \le 3$
  - $0.0 \le \text{cash\_buffer\_ratio} \le 3.0$
  - $\text{income\_cv} \ge 0.0$

---

## 14. Bounded Target Perturbation Methodology
Counterfactual analysis uses **bounded deterministic single-feature target perturbation** (evaluating fixed candidate target values). True continuous minimum-distance optimization is NOT implemented. Single-feature bounded modifications are prioritized over multi-feature perturbations. This ensures that prototype suggestions are clean, understandable, minimal, and directly traceable to specific pillar components.

---

## 15. Actionable Suggestion Methodology
Suggestions are formulated as non-prescriptive, feature-based observations:
- *"Reducing the expense-to-income ratio from 0.85 to 0.65 would increase the Expense Risk pillar and improve the calculated Credit Health Score by +1.7 points."*
- *"Increasing the cash buffer ratio from 0.50 to 1.25 would increase the Repayment Capacity pillar and improve the calculated Credit Health Score by +6.0 points."*

No lending decisions, loan approval predictions, or real-world credit claims are made.

---

## 16. Versioning
- `explainability_engine_version`: `"1.0"`
- `counterfactual_engine_version`: `"1.0"`
- `score_engine_version`: `"1.0"`
- `model_version`: `"1.0"`
- `feature_schema_version`: `"1.0"`

---

## 17. Data Cutoff & Leakage Controls
- Endpoints accept an optional `as_of_date` query parameter.
- Transactions with `transaction_date > as_of_date` are strictly excluded from feature extraction, SHAP explanations, and counterfactual baseline scoring.

---

## 18. Security & User Isolation
- Endpoint access requires JWT Bearer authentication (`get_current_user`).
- Authenticated user ID is derived directly from the verified JWT payload. Arbitrary client `user_id` parameters are ignored.
- User A cannot view User B's SHAP values or counterfactual analysis.

---

## 19. API Endpoints
1. `GET /api/v1/explain/shap`
   - Summary: Compute authenticated user's SHAP feature explanations.
   - Auth: Required (Bearer JWT).
   - Response: `ShapExplanationResponse`.
2. `GET /api/v1/explain/counterfactuals`
   - Summary: Compute authenticated user's counterfactual score sensitivity analysis.
   - Auth: Required (Bearer JWT).
   - Response: `CounterfactualResponse`.

---

## 20. Response Schemas
- `ShapExplanationResponse`: Contains `explainability_engine_version`, `model_version`, `user_id`, `as_of_date`, `model_name`, `raw_prediction`, `positive_class_probability`, `base_value`, `data_quality`, `top_positive_contributors`, `top_negative_contributors`, `ranked_contributions`, `shap_disclosure`, `dataset_disclosure`.
- `CounterfactualResponse`: Contains `counterfactual_engine_version`, `score_engine_version`, `user_id`, `as_of_date`, `baseline_score`, `data_quality`, `status`, `counterfactuals`, `counterfactual_disclosure`, `dataset_disclosure`.

---

## 21. Frontend Changes
- Modified `frontend/src/App.jsx` to statefully manage SHAP and Counterfactual data.
- Added fetch functions `fetchUserShap` and `fetchUserCounterfactuals`.
- Added UI cards for "Prototype Model Explanation (SHAP)" and "Prototype Counterfactual Analysis" with prominent governance banners and disclaimers.

---

## 22. Automated Tests
The Phase 8 test suite in `tests/test_phase8_explainability.py` contains 23 automated tests:
1. `test_01_shap_service_loads_correct_model`: Verifies model loading (`xgboost_behavioral_v1`, v1.0).
2. `test_02_shap_feature_schema_matches_phase6`: Validates 33-feature schema.
3. `test_03_shap_output_contains_expected_fields`: Checks required response fields.
4. `test_04_shap_contributions_are_numeric`: Verifies numeric float types.
5. `test_05_shap_ranking_is_deterministic`: Ensures deterministic output for identical input.
6. `test_06_shap_direction_calculated_correctly`: Validates positive/negative/neutral mapping.
7. `test_07_shap_does_not_alter_phase7_score`: Verifies SHAP does not mutate Phase 7 score.
8. `test_08_shap_explanation_does_not_mutate_transactions`: Confirms database immutability.
9. `test_09_counterfactual_baseline_matches_phase7_score`: Validates baseline score consistency.
10. `test_10_counterfactual_uses_existing_phase7_formulas`: Checks score engine usage.
11. `test_11_counterfactual_changes_are_bounded`: Verifies safety constraint boundaries.
12. `test_12_counterfactual_rejects_invalid_values`: Rejects invalid feature values.
13. `test_13_counterfactual_does_not_mutate_stored_data`: Verifies no stored data mutation.
14. `test_14_future_transactions_excluded_in_counterfactuals`: Verifies cutoff date enforcement.
15. `test_15_counterfactual_score_remains_between_0_and_100`: Confirms 0-100 score bounds.
16. `test_16_counterfactual_improvement_calculated_correctly`: Validates positive delta math.
17. `test_17_minimal_change_behavior_is_deterministic`: Ensures deterministic candidate ordering.
18. `test_18_insufficient_data_returns_insufficient_data_status`: Verifies history threshold check (< 3 tx).
19. `test_19_user_isolation_enforced`: Verifies strict JWT user isolation between User A & User B.
20. `test_20_unauthenticated_requests_return_401`: Verifies 401 Unauthorized for unauthenticated requests.
21. `test_21_phase7_score_remains_unchanged_after_explanation`: Confirms Phase 7 score immutability.
22. `test_22_health_endpoint_reports_phase8`: Verifies GET `/health` returns phase "8" and version "0.8.0".
23. `test_23_counterfactual_manual_verification_math`: Explicit mathematical verification of ETI sub-score, Expense Risk pillar, final score, and delta matching documented report calculation.

---

## 23. Manual Verification
### A. SHAP Verification
- Synthetic feature vector evaluated: 5 transactions over 90 days.
- Model prediction: Class `1`, Probability: `85.24%`, Base Value: `0.3194`.
- Top positive contributors: `total_income`, `active_inflow_months`, `cash_buffer_ratio`.
- Top negative contributors: `expense_to_income_ratio`, `income_coefficient_of_variation`.
- Determinism: 5 repeated calls produced identical SHAP values to 6 decimal places.

### B. Counterfactual Verification
- **Baseline Feature Vector:**
  - `expense_to_income_ratio`: `0.85`
  - `high_expense_period_ratio`: `0.05555555555555558`
  - `net_cash_flow`: `0.0`
  - Income Stability Pillar Score: `65.0 / 100`
  - Repayment Capacity Pillar Score: `60.0 / 100`
  - Business Growth Pillar Score: `70.0 / 100`
- **Baseline Calculations:**
  - ETI Sub-score: $\text{clip}\left(\frac{1.2 - 0.85}{1.2}, 0, 1\right) \times 100 = 29.1667 \approx 29.2$
  - High Expense Sub-score: $(1.0 - 0.05555555555555558) \times 100 = 94.4444 \approx 94.4$
  - Net Cash Flow Sub-score: $\text{clip}\left(\frac{0.0 + 15000}{30000}, 0, 1\right) \times 100 = 50.0$
  - Baseline Expense Risk Pillar Score: $0.40 \times 29.1667 + 0.30 \times 94.4444 + 0.30 \times 50.0 = 55.0$
  - Baseline Final Credit Health Score: $0.25 \times 65.0 + 0.25 \times 55.0 + 0.25 \times 60.0 + 0.25 \times 70.0 = 62.5 / 100$
- **Target Bounded Modification Applied:**
  - Proposed `expense_to_income_ratio`: changed from `0.85` to `0.65` (delta: $-0.20$)
- **Recalculated Output:**
  - Recalculated ETI Sub-score: $\text{clip}\left(\frac{1.2 - 0.65}{1.2}, 0, 1\right) \times 100 = 45.8333 \approx 45.8$
  - ETI Sub-score Delta: $45.8333 - 29.1667 = +16.6667 \approx +16.6$ sub-score points
  - Recalculated Expense Risk Pillar Score: $0.40 \times 45.8333 + 0.30 \times 94.4444 + 0.30 \times 50.0 = 61.6667 \approx 61.7$
  - Expense Risk Pillar Delta: $61.6667 - 55.0 = +6.6667 \approx +6.7$ pillar points
  - Recalculated Final Credit Health Score: $0.25 \times 65.0 + 0.25 \times 61.6667 + 0.25 \times 60.0 + 0.25 \times 70.0 = 64.1667 \approx 64.2 / 100$
  - Score Delta: $64.1667 - 62.5 = +1.6667 \approx +1.7$ points
- **Summary Table:**
  | Metric Level | Baseline | Proposed / Recalculated | Delta |
  | :--- | :--- | :--- | :--- |
  | Raw Feature (`expense_to_income_ratio`) | 0.85 | 0.65 | -0.20 |
  | ETI Sub-score (40% of Expense Risk) | 29.2 | 45.8 | +16.6 |
  | Expense Risk Pillar Score (25% of Final) | 55.0 | 61.7 | +6.7 |
  | Final Credit Health Score (0–100) | 62.5 | 64.2 | +1.7 |
- **Result:** Expected vs Implementation output matched exactly. Stored transactions and baseline Phase 7 score remained unchanged.

---

## 24. Full Regression Results
Execution of the complete test suite (`pytest tests/`) across all project phases:
- `tests/test_phase1_backend.py`: 10 passed
- `tests/test_phase2_auth.py`: 12 passed
- `tests/test_phase3_transactions.py`: 18 passed
- `tests/test_phase4_features.py`: 17 passed
- `tests/test_phase5_graph.py`: 14 passed
- `tests/test_phase6_ml.py`: 11 passed
- `tests/test_phase7_scoring.py`: 26 passed
- `tests/test_phase8_explainability.py`: 23 passed
- **Total Tests Passed:** **131 / 131** (100% Pass Rate, 0 Failures)

---

## 25. Synthetic Data Limitations
Phase 6 ML models were trained on synthetic prototype data generated for pipeline validation. Consequently:
- SHAP explanations describe the mathematical behavior of a prototype model trained on synthetic labels.
- SHAP values do NOT represent real-world credit risk drivers or credit bureau factors.
- Counterfactual sensitivity analysis describes formula sensitivity under prototype rules, NOT real-world lending approval guarantees.

---

## 26. Known Limitations
- Counterfactual search currently evaluates single-feature perturbations; multi-feature joint optimization is reserved for future phases.
- SHAP TreeExplainer computation time scales with model depth; cached explainer instance is used to maintain sub-second response times.

---

## 27. Future Functionality Not Implemented
The following features are **STRICTLY NOT IMPLEMENTED** in Phase 8:
- CreditBot / conversational AI assistant.
- Lender dashboard / underwriter portal.
- Automated underwriting / credit decisioning.
- Loan approval / rejection verdicts.
- Credit limits or interest rate recommendations.
- Real bank APIs or RBI Account Aggregator production integrations.

---

## 28. Completion Status
Phase 8 implementation, testing, frontend integration, and documentation are **100% COMPLETE**.

---

## 29. Next Phase
The codebase is now ready for **Phase 9 — Lender Underwriting Dashboard & CreditBot Conversational Assistant**, subject to explicit authorization.
