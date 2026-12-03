# Phase 7 — Credit Health Score Engine Formal Verification Report

**Project:** CreditSetu: AI-Powered Alternative Credit Scoring for the Credit-Invisible  
**Phase:** Phase 7 — Credit Health Score Engine  
**Status:** Completed & Formally Verified  
**Date:** September 29, 2026  
**Engine Version:** `1.0`  
**Pillar Weights Version:** `1.0`  

---

## 1. Phase Objective
The objective of Phase 7 is to construct a deterministic, transparent, testable, versioned, and mathematically bounded **Credit Health Score Engine** (0–100). The engine consumes:
- Phase 4 financial behavioral features
- Phase 5 transaction graph topology features
- Phase 6 prototype machine learning model outputs

and produces four 0–100 pillar scores and a final 0–100 Credit Health Score for authenticated users, completely isolated by JWT authorization.

---

## 2. Scope
- **In-Scope:**
  - Income Stability pillar (0–100)
  - Expense Risk pillar (0–100)
  - Repayment Capacity pillar (0–100)
  - Business Growth pillar (0–100)
  - Final 0–100 Credit Health Score formula (`0.25 * P1 + 0.25 * P2 + 0.25 * P3 + 0.25 * P4`)
  - Score versioning (`score_engine_version = "1.0"`, `pillar_weights_version = "1.0"`)
  - Insufficient history policy (`sufficient_history: False`, `status: "INSUFFICIENT_DATA"` for `< 3` transactions)
  - Authenticated score API endpoint (`GET /api/v1/score`)
  - Minimal score inspection UI panel
  - Comprehensive unit, integration, directionality, determinism, and data leakage tests
  - Manual expected-vs-actual score calculation verifications (3 cases)
  - 100% regression suite passing (108 items across Phases 1–7)

- **Out-of-Scope (Strictly Forbidden & Not Implemented):**
  - SHAP feature attribution & SHAP plots (Phase 8)
  - Counterfactual simulations & recommendations (Phase 8)
  - CreditBot / conversational AI assistant (Phase 9)
  - Lender underwriting portal / lender dashboard (Phase 9)
  - Automated loan approvals/rejections or credit limits
  - Real RBI Account Aggregator or live bank/UPI API credentials

---

## 3. Official Project Requirements
The official CreditSetu project report explicitly establishes:
1. Four core behavioral analysis areas:
   - Income Stability
   - Expense Risk
   - Repayment Capacity
   - Business Growth
2. A single overall explainable Credit Health Score scaled from **0 to 100**.

---

## 4. What the Official Report Does NOT Specify
The official report does **NOT** specify:
- Exact sub-metric formulas or piecewise normalization bounds for pillars
- Exact numerical pillar weights
- Exact minimum transaction history cutoff thresholds
- Exact score aggregation clipping rules
- Exact model-to-pillar integration equations

---

## 5. Engineering Assumptions & Prototype Design Decisions
Every scoring detail introduced in Phase 7 is explicitly designated as an **ENGINEERING ASSUMPTION / PROTOTYPE DESIGN DECISION**:
- Equal 25% weight distribution across the 4 primary pillars.
- Minimum history threshold of $\ge 3$ transactions over 90 days.
- Linear bounding and absolute reference-based linear normalization with clipping to enforce $0.0 \le \text{Score} \le 100.0$.
- Usage of cash-flow and balance metrics strictly as *repayment capacity proxies* (not verified loan repayment histories).
- Usage of growth trend metrics strictly as *business activity proxies* (not verified business ownership).

---

## 6. Four Primary Pillars Definition & Machine-Readable Names

| Pillar Display Name | Machine-Readable Key | Primary Focus | Output Scale |
| :--- | :--- | :--- | :--- |
| **Income Stability** | `income_stability` | Level, active months, CV, and frequency of inflows | 0–100 |
| **Expense Risk** | `expense_risk` | Expense-to-income ratio, high-expense periods, net cash flow | 0–100 |
| **Repayment Capacity** | `repayment_capacity` | Cash buffer ratio, average balance, minimum balance cushion | 0–100 |
| **Business Growth** | `business_growth` | Inflow trend, volume trend, net cash flow trend | 0–100 |

---

## 7. Exact Formulas & Sub-Metric Weights

### Pillar 1 — Income Stability (`income_stability`)
$$\text{Income Stability Score} = 0.30 \cdot S_{\text{level}} + 0.25 \cdot S_{\text{active}} + 0.25 \cdot S_{\text{consistency}} + 0.20 \cdot S_{\text{frequency}}$$
1. $S_{\text{level}} = \text{clip}\left(\frac{\text{avg\_monthly\_income}}{50000.0}, 0, 1\right) \times 100$
2. $S_{\text{active}} = \left(\frac{\text{active\_inflow\_months}}{3.0}\right) \times 100$
3. $S_{\text{consistency}} = \text{clip}\left(1.0 - \text{income\_cv}, 0, 1\right) \times 100$
4. $S_{\text{frequency}} = \text{clip}\left(\frac{\text{income\_frequency\_per\_month}}{4.0}, 0, 1\right) \times 100$

### Pillar 2 — Expense Risk (`expense_risk`)
$$\text{Expense Risk Score} = 0.40 \cdot S_{\text{ETI}} + 0.30 \cdot S_{\text{high\_exp}} + 0.30 \cdot S_{\text{NCF}}$$
1. $S_{\text{ETI}} = \text{clip}\left(\frac{1.2 - \text{expense\_to\_income\_ratio}}{1.2}, 0, 1\right) \times 100$
2. $S_{\text{high\_exp}} = \left(1.0 - \text{high\_expense\_period\_ratio}\right) \times 100$
3. $S_{\text{NCF}} = \text{clip}\left(\frac{\text{net\_cash\_flow} + 15000.0}{30000.0}, 0, 1\right) \times 100$

### Pillar 3 — Repayment Capacity (`repayment_capacity`)
$$\text{Repayment Capacity Score} = 0.40 \cdot S_{\text{buffer}} + 0.30 \cdot S_{\text{avg\_bal}} + 0.30 \cdot S_{\text{min\_bal}}$$
1. $S_{\text{buffer}} = \text{clip}\left(\frac{\text{cash\_buffer\_ratio}}{2.0}, 0, 1\right) \times 100$
2. $S_{\text{avg\_bal}} = \text{clip}\left(\frac{\text{average\_balance}}{25000.0}, 0, 1\right) \times 100$
3. $S_{\text{min\_bal}} = \text{clip}\left(\frac{\text{minimum\_balance}}{5000.0}, 0, 1\right) \times 100$

### Pillar 4 — Business Growth (`business_growth`)
$$\text{Business Growth Score} = 0.40 \cdot S_{\text{inflow\_growth}} + 0.30 \cdot S_{\text{vol\_growth}} + 0.30 \cdot S_{\text{trend}}$$
1. $S_{\text{inflow\_growth}} = \text{clip}\left(\frac{\text{inflow\_growth\_trend\_proxy} + 0.5}{1.0}, 0, 1\right) \times 100$
2. $S_{\text{vol\_growth}} = \text{clip}\left(\frac{\text{transaction\_volume\_trend\_proxy} + 0.5}{1.0}, 0, 1\right) \times 100$
3. $S_{\text{trend}} = 100.0 \text{ (POSITIVE)}, 50.0 \text{ (NEUTRAL)}, 0.0 \text{ (NEGATIVE)}$

---

## 8. Normalization Strategy
All sub-metrics use absolute reference-based linear normalization with clipping via `_clip(val, 0.0, 100.0)`. No population-relative percentile ranking is used, ensuring individual scores remain 100% independent of other users' data.

---

## 9. Pillar Weights & Final Score Formula
$$\text{Pillar Weights:} \quad w_{\text{income\_stability}} = 0.25, \quad w_{\text{expense\_risk}} = 0.25, \quad w_{\text{repayment\_capacity}} = 0.25, \quad w_{\text{business\_growth}} = 0.25$$

$$\text{Final Credit Health Score} = \text{clip}\left(\text{round}\left(0.25 \cdot P_1 + 0.25 \cdot P_2 + 0.25 \cdot P_3 + 0.25 \cdot P_4, 1\right), 0.0, 100.0\right)$$

---

## 10. Score Bands & Presentation Categories
No automated decision bands (such as "Approved", "Rejected", or "Creditworthy") are assigned. The final output is solely a continuous decision-support health score from 0.0 to 100.0.

---

## 11. Phase 6 ML Output Usage
Phase 6 ML outputs are intentionally excluded from the mathematical Score Engine v1.0 aggregation because the Phase 6 supervised model was trained on synthetic target labels directly derived from financial input features and therefore does not provide an independently validated real-world credit signal. They may still be executed as part of end-to-end pipeline verification.

---

## 12. Phase 5 Graph Feature Usage
Phase 5 graph topological metrics (`unique_counterparty_count`) are explicitly removed from the Business Growth pillar as they only serve as a weak transaction-network activity proxy and not as evidence of business ownership or creditworthiness. They remain part of the broader Phase 5 analytical context but are intentionally excluded from the final deterministic score.

---

## 13. Missing Data & Insufficient History Handling
If `transaction_count < 3` or `transaction_count == 0`:
- `sufficient_history` is set to `False`.
- `status` is set to `"INSUFFICIENT_DATA"`.
- Pillar scores and final score safely return `null`. A numeric 0–100 score is only returned when sufficient data exists.

---

## 14. Data Cutoff & Leakage Controls
Transactions occurring after `as_of_date` are strictly excluded from all feature calculations, graph metrics, ML inference, and score engine evaluations.

---

## 15. Score Engine Versioning
- `score_engine_version`: `"1.0"`
- `pillar_weights_version`: `"1.0"`

---

## 16. API Specification & Response Schema

### Endpoint
`GET /api/v1/score` (Authenticated via JWT Bearer)

### Response Schema (JSON)
```json
{
  "score_engine_version": "1.0",
  "pillar_weights_version": "1.0",
  "user_id": "USR_E01476100E26",
  "as_of_date": "2026-09-29T15:42:00",
  "credit_health_score": 72.5,
  "pillar_scores": {
    "income_stability": 75.0,
    "expense_risk": 70.0,
    "repayment_capacity": 80.0,
    "business_growth": 65.0
  },
  "data_quality": {
    "transaction_count": 6,
    "sufficient_history": true,
    "status": "SUFFICIENT"
  },
  "disclosure": "Prototype behavioral score. Not a lending decision or loan approval."
}
```

---

## 17. Security & User Isolation
- Enforces JWT Bearer Token validation.
- Computes score strictly for `current_user.user_id`.
- Rejects unauthenticated requests with `401 Unauthorized`.
- Prevents cross-user data leakage.

---

## 18. Manual Score Verification (4 Synthetic Profiles)

### Case 1: Raw Feature Verification to Final Score
- **Raw Feature Values (Input):**
  - Income: `average_monthly_income = 50000.0`, `active_inflow_months = 3`, `income_coefficient_of_variation = 0.0`, `income_frequency_per_month = 4.0`
  - Expense: `expense_to_income_ratio = 0.6`, `high_expense_period_ratio = 0.0`, `net_cash_flow = 15000.0`
  - Repayment: `cash_buffer_ratio = 2.0`, `average_balance = 25000.0`, `minimum_balance = 5000.0`
  - Growth: `inflow_growth_trend_proxy = 0.5`, `transaction_volume_trend_proxy = 0.5`, `net_cash_flow_trend = "POSITIVE"`
- **Sub-metric Normalization & Individual Pillar Calculation:**
  - Income Stability:
    - $S_{\text{level}} = (50000.0 / 50000.0) \times 100 = 100.0$
    - $S_{\text{active}} = (3 / 3) \times 100 = 100.0$
    - $S_{\text{consistency}} = (1.0 - 0.0) \times 100 = 100.0$
    - $S_{\text{frequency}} = (4.0 / 4.0) \times 100 = 100.0$
    - $P_1 = 0.3(100) + 0.25(100) + 0.25(100) + 0.2(100) = 100.0$
  - Expense Risk:
    - $S_{\text{ETI}} = ((1.2 - 0.6) / 1.2) \times 100 = 50.0$
    - $S_{\text{high\_exp}} = (1.0 - 0.0) \times 100 = 100.0$
    - $S_{\text{NCF}} = ((15000.0 + 15000.0) / 30000.0) \times 100 = 100.0$
    - $P_2 = 0.4(50) + 0.3(100) + 0.3(100) = 80.0$
  - Repayment Capacity:
    - $S_{\text{buffer}} = (2.0 / 2.0) \times 100 = 100.0$
    - $S_{\text{avg\_bal}} = (25000.0 / 25000.0) \times 100 = 100.0$
    - $S_{\text{min\_bal}} = (5000.0 / 5000.0) \times 100 = 100.0$
    - $P_3 = 0.4(100) + 0.3(100) + 0.3(100) = 100.0$
  - Business Growth:
    - $S_{\text{inflow\_growth}} = ((0.5 + 0.5) / 1.0) \times 100 = 100.0$
    - $S_{\text{vol\_growth}} = ((0.5 + 0.5) / 1.0) \times 100 = 100.0$
    - $S_{\text{trend}} = 100.0$
    - $P_4 = 0.4(100) + 0.3(100) + 0.3(100) = 100.0$
- **Four Pillar Scores:** P1 = 100.0, P2 = 80.0, P3 = 100.0, P4 = 100.0
- **Final weighted Credit Health Score:** $0.25(100.0) + 0.25(80.0) + 0.25(100.0) + 0.25(100.0) = 95.0$
- **Result:** **MATCH** ($\Delta = 0.0$)

### Case A: Stable Synthetic Profile
- **Inputs:** P1 = 75.0, P2 = 70.0, P3 = 80.0, P4 = 65.0
- **Expected Final:** $0.25(75.0) + 0.25(70.0) + 0.25(80.0) + 0.25(65.0) = 72.5$
- **Implementation Output:** `72.5`
- **Result:** **MATCH** ($\Delta = 0.0$)

### Case B: Mixed Synthetic Profile
- **Inputs:** P1 = 50.0, P2 = 40.0, P3 = 55.0, P4 = 45.0
- **Expected Final:** $0.25(50.0) + 0.25(40.0) + 0.25(55.0) + 0.25(45.0) = 47.5$
- **Implementation Output:** `47.5`
- **Result:** **MATCH** ($\Delta = 0.0$)

### Case C: Weak / Insufficient Data Profile
- **Inputs:** 0 transactions
- **Expected Final:** `null` (`status: INSUFFICIENT_DATA`)
- **Implementation Output:** `null` (`status: INSUFFICIENT_DATA`)
- **Result:** **MATCH** ($\Delta = 0.0$)

---

## 19. Full Regression Test Results
- **Test File:** `tests/test_phase7_scoring.py` (26 test cases) -> **26 PASSED**
- **Full Suite:** `tests/test_phase1_backend.py` to `test_phase7_scoring.py` (108 total tests)
- **Result:** **108 PASSED, 0 FAILED** (100% Pass Rate)

---

## 20. Frontend Build & Backend Health Verification
- **Frontend Production Build (`npm --prefix frontend run build`):**  
  `dist/index.html` (0.61 kB), `dist/assets/index-orhe_1Kt.js` (253.62 kB) -> **SUCCESS**
- **Backend Health Check (`GET /health`):**  
  `{"status": "ok", "service": "CreditSetu backend", "phase": "7", "version": "0.7.0"}` -> **VERIFIED**

---

## 21. Summary of Files Created / Modified
1. `backend/services/score_engine.py` (New: Credit Health Score Engine service)
2. `backend/schemas/score.py` (New: Pydantic response models for score API)
3. `backend/routes/score.py` (New: Authenticated GET `/api/v1/score` router)
4. `backend/main.py` (Modified: Mounted score router, updated health/root endpoints to Phase 7 / v0.7.0)
5. `frontend/src/App.jsx` (Modified: Added score state, fetch hook, UI inspection panel, updated notices)
6. `tests/test_phase7_scoring.py` (New: 26 unit, integration, determinism, and manual verification tests)
7. `reports/PHASE_07_REPORT.md` (New: Official Phase 7 report)

---

## 22. Known Limitations & Governance Disclosures
1. **Prototype Signal:** The Credit Health Score is a decision-support prototype signal and NOT a real-world bank credit score, CIBIL score, or credit risk model.
2. **Synthetic Data Calibration:** Weights and thresholds are engineering assumptions designed for architectural validation.

---

## 23. Completion Status & Next Phase Recommendation
**PHASE 7 IS 100% COMPLETE AND FORMALLY VERIFIED.**

**Next Recommendation:** STOP and submit for formal user review before proceeding to Phase 8 (SHAP Explainability & Counterfactual Engine).
