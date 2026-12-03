# PHASE 04 REPORT: FEATURE ENGINEERING PIPELINE (CORRECTED)
**CreditSetu: AI-Powered Alternative Credit Scoring for the Credit-Invisible**

---

## 1. Phase Objective
Phase 4 implements a deterministic, testable, and explainable feature-engineering pipeline that converts stored bank/UPI transaction records (from Phase 3) into structured financial behavioral features. These features organize transaction history into the four official behavioral areas defined in the CreditSetu architectural design.

---

## 2. Scope
- **Included**:
  - Deterministic feature extraction service (`backend/services/feature_engineering.py`).
  - Organized feature domains: Income Stability, Expense Risk, Repayment Capacity Proxies, and Business Growth Proxies.
  - Data quality & history sufficiency metadata (`transaction_count`, `credit_count`, `debit_count`, `missing_balance_count`, `sufficient_history`).
  - Time-window filtering with cutoff date (`as_of_date`) for data leakage prevention.
  - Safe zero-division and empty history handling policies (returns `null`/`None` or standard baseline defaults, never fabricates data or crashes).
  - Authenticated API endpoint `GET /api/v1/features` enforcing strict JWT ownership boundaries.
  - Minimal frontend inspection UI panel displaying extracted behavioral metrics.
  - Unit, integration, reproducibility, and regression test suite (`tests/test_phase4_features.py`).
- **Excluded (STRICTLY FORBIDDEN IN PHASE 4)**:
  - Credit score generation (0–100 scoring, risk scores, approval probabilities strictly prohibited).
  - Machine learning models (XGBoost, Isolation Forest, model training/inference strictly prohibited).
  - Transaction graph construction (degree centrality, counterparty graph metrics strictly prohibited).
  - Explainability mechanisms (SHAP values, counterfactual simulation strictly prohibited).
  - Lender or financial decision dashboards.

---

## 3. Official Report Requirements Addressed
The CreditSetu official report identifies four core financial behavioral areas for assessing creditworthiness among informal earners:
1. **Income Stability**: Measuring consistency and frequency of incoming cash flows.
2. **Expense Risk**: Measuring outgoing cash flow patterns and high-outflow volatility.
3. **Repayment Capacity**: Proxies for liquidity buffers and net cash flow available for debt service.
4. **Business Growth**: Proxies for transactional velocity and inflow activity trends over time.

---

## 4. What the Official Report Does NOT Specify & Engineering Assumptions
The official report defines the four high-level behavioral areas but does **NOT** specify exact mathematical formulas, variable names, sub-period durations, or thresholds.

All specific formulas introduced in Phase 4 are explicit **ENGINEERING ASSUMPTIONS** and have been corrected during review:
- **`average_monthly_income` = `total_income / 3.0`**: Based on the 90-day analysis window divided into three 30-day sub-periods. This prevents zero-income 30-day periods from being misleadingly excluded.
- **`average_monthly_expense` = `total_expense / 3.0`**: Based on the 90-day analysis window divided into three 30-day sub-periods, ensuring zero-expense periods are represented accurately.
- **`high_expense_period_ratio`**: Calculated as the proportion of the three 30-day sub-periods where period outflow exceeds $1.5 \times \text{average\_monthly\_expense}$.
- **`income_coefficient_of_variation`**: Computed as the sample coefficient of variation ($\sigma / \mu$) across the three 30-day credit inflow sub-periods ($P_1, P_2, P_3$).

---

## 5. Feature Engineering Architecture
The feature engineering pipeline follows a clean, deterministic, functional workflow:

```
Stored Transactions (SQLite/PostgreSQL)
        ↓
Input Validation & User Ownership Enforcement
        ↓
As-Of Cutoff Date Filtering (Data Leakage Prevention & Naive UTC Conversion)
        ↓
Time Window Sub-Segment Aggregation (Period 1, Period 2, Period 3)
        ↓
Behavioral Feature Extraction (Income, Expense, Repayment, Growth)
        ↓
Feature Validation & Data Quality Metadata Tagging
        ↓
Structured Pydantic Feature Output Response (JSON)
```

- Service location: `backend/services/feature_engineering.py`
- Pydantic schema location: `backend/schemas/features.py`
- Route handler location: `backend/routes/features.py`

---

## 6. Feature List
| Behavioral Group | Feature Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Metadata** | `user_id` | String | Authenticated user ID |
| **Metadata** | `as_of_date` | Datetime | Historical cutoff timestamp |
| **Metadata** | `feature_version` | String | Constant (`"1.0"`) |
| **Data Quality** | `transaction_count` | Integer | Total transactions in window |
| **Data Quality** | `earliest_transaction_date` | String/Null | ISO date of oldest tx |
| **Data Quality** | `latest_transaction_date` | String/Null | ISO date of newest tx |
| **Data Quality** | `days_of_history` | Integer | Date range span |
| **Data Quality** | `sufficient_history` | Boolean | True if transaction_count >= 3 |
| **Data Quality** | `missing_balance_count` | Integer | Count of transactions missing balance |
| **Income Stability** | `total_income` | Float | Sum of CREDIT transaction amounts |
| **Income Stability** | `income_transaction_count` | Integer | Total CREDIT transaction count |
| **Income Stability** | `average_income_per_transaction` | Float/Null | total_income / income_transaction_count |
| **Income Stability** | `average_monthly_income` | Float | total_income / 3.0 (Corrected) |
| **Income Stability** | `income_frequency_per_month` | Float | Estimated monthly credit frequency |
| **Income Stability** | `active_inflow_months` | Integer | Count of 30-day periods with credits > 0 |
| **Income Stability** | `zero_inflow_months` | Integer | Count of 30-day periods with 0 credits |
| **Income Stability** | `income_coefficient_of_variation` | Float/Null | Standard deviation / Mean across 30-day inflows |
| **Expense Risk** | `total_expense` | Float | Sum of DEBIT transaction amounts |
| **Expense Risk** | `expense_transaction_count` | Integer | Total DEBIT transaction count |
| **Expense Risk** | `average_expense_per_transaction` | Float/Null | total_expense / expense_transaction_count |
| **Expense Risk** | `average_monthly_expense` | Float | total_expense / 3.0 (Corrected) |
| **Expense Risk** | `expense_to_income_ratio` | Float/Null | total_expense / total_income |
| **Expense Risk** | `high_expense_period_ratio` | Float | Proportion of periods > 1.5 * avg_monthly_expense |
| **Expense Risk** | `net_cash_flow` | Float | total_income - total_expense |
| **Repayment Capacity** | `average_balance` | Float/Null | Mean of balance_after_transaction values |
| **Repayment Capacity** | `minimum_balance` | Float/Null | Minimum of balance_after_transaction values |
| **Repayment Capacity** | `ending_balance` | Float/Null | Balance of latest transaction |
| **Repayment Capacity** | `cash_buffer_ratio` | Float/Null | average_balance / average_monthly_expense |
| **Business Growth** | `inflow_growth_trend_proxy` | Float/Null | (Inflow_P3 - Inflow_P1) / Inflow_P1 |
| **Business Growth** | `transaction_volume_trend_proxy` | Float/Null | (TxCount_P3 - TxCount_P1) / TxCount_P1 |
| **Business Growth** | `net_cash_flow_trend` | String | `"POSITIVE"`, `"NEGATIVE"`, or `"NEUTRAL"` |

---

## 7. Exact Formulas & Definitions (Engineering Decisions)

### 7.1 Income Stability
1. **`total_income`**: $\sum \text{amount}_{\text{CREDIT}}$
2. **`average_monthly_income`**: $\frac{\text{total\_income}}{3.0}$ (Corrected formula).
3. **`income_frequency_per_month`**: $\frac{\text{income\_transaction\_count}}{\max(\text{days\_of\_history}, 1)} \times 30.0$
4. **`active_inflow_months`**: $\sum_{i=1}^3 \mathbb{I}(C_i > 0)$ across the three 30-day sub-periods ($P_1, P_2, P_3$).
5. **`zero_inflow_months`**: $3 - \text{active\_inflow\_months}$.
6. **`income_coefficient_of_variation`**: $\frac{\sigma_{\text{inflows}}}{\mu_{\text{inflows}}}$ where $\mu_{\text{inflows}} = \frac{\text{total\_income}}{3.0}$ and $\sigma_{\text{inflows}} = \sqrt{\frac{\sum_{i=1}^3 (C_i - \mu)^2}{3.0}}$. Returns `None` if $\mu = 0$.

### 7.2 Expense Risk
1. **`total_expense`**: $\sum \text{amount}_{\text{DEBIT}}$
2. **`average_monthly_expense`**: $\frac{\text{total\_expense}}{3.0}$ (Corrected formula).
3. **`expense_to_income_ratio`**: $\frac{\text{total\_expense}}{\text{total\_income}}$. Returns `None` if $\text{total\_income} = 0$.
4. **`high_expense_period_ratio`**: $\frac{\sum_{i=1}^3 \mathbb{I}(D_i > 1.5 \times \text{average\_monthly\_expense})}{3.0}$. Returns `0.0` if $\text{average\_monthly\_expense} = 0$.
5. **`net_cash_flow`**: $\text{total\_income} - \text{total\_expense}$.

### 7.3 Repayment Capacity (Proxies)
1. **`average_balance`**: Mean of non-null `balance_after_transaction` values in the window. Returns `None` if no balance data exists.
2. **`minimum_balance`**: Minimum of non-null `balance_after_transaction` values in the window. Returns `None` if no balance data exists.
3. **`ending_balance`**: `balance_after_transaction` of the latest transaction in window. Returns `None` if no balance data exists.
4. **`cash_buffer_ratio`**: $\frac{\text{average\_balance}}{\text{average\_monthly\_expense}}$. Returns `None` if `average_balance` is `None` or $\text{average\_monthly\_expense} = 0$.

### 7.4 Business Growth (Proxies)
Sub-periods ($P_1$: Days 1–30, $P_2$: Days 31–60, $P_3$: Days 61–90):
1. **`inflow_growth_trend_proxy`**: $\frac{C_3 - C_1}{C_1}$. Returns `None` if $C_1 = 0$.
2. **`transaction_volume_trend_proxy`**: $\frac{N_3 - N_1}{N_1}$. Returns `None` if $N_1 = 0$.
3. **`net_cash_flow_trend`**: `"POSITIVE"` if $F_3 > F_1$, `"NEGATIVE"` if $F_3 < F_1$, else `"NEUTRAL"`.

---

## 8. Missing & Insufficient Data Policy
- **Empty History**: If `transaction_count == 0`, `sufficient_history` is set to `False`. All non-calculable features return `None`/`null` or `0.0` for basic sums.
- **Short History**: If `transaction_count < 3`, `sufficient_history` is set to `False`. Calculations proceed deterministically without crashing.
- **Missing Balances**: Missing balance values do not disrupt income or expense feature extraction. Balance-derived metrics return `None` if balance data is missing.
- **No Data Fabrication**: The pipeline never generates synthetic transaction data or default baseline scores for missing fields.

---

## 9. API Endpoint Specification

### `GET /api/v1/features`
- **Security**: Requires HTTP Bearer JWT Authentication (`Authorization: Bearer <token>`).
- **Query Parameters**: `as_of_date` (Optional, ISO-8601 string).
- **Response**: `200 OK` JSON object matching `FeatureSetResponseSchema`.
- **User Isolation**: Automatically extracts features for `current_user.user_id`. Cannot request features for other users.

---

## 10. Expanded Manual Expected vs Actual Verification

Synthetic datasets were constructed to manually verify all core formula calculations against pipeline output:

### Verification Table:

| Test Scenario / Metric | Input Data Description | Expected Value | Pipeline Output | Verification Status |
| :--- | :--- | :--- | :--- | :--- |
| **`total_income`** | Credits: ₹10,000, ₹5,000 | ₹15,000.00 | ₹15,000.00 | **PASSED** |
| **`average_monthly_income`** | total_income = ₹15,000 | 15000 / 3 = ₹5,000.00 | ₹5,000.00 | **PASSED** |
| **`total_expense`** | Debits: ₹2,000, ₹3,000 | ₹5,000.00 | ₹5,000.00 | **PASSED** |
| **`average_monthly_expense`** | total_expense = ₹5,000 | 5000 / 3 = ₹1,666.67 | ₹1,666.67 | **PASSED** |
| **`net_cash_flow`** | 15,000 - 5,000 | ₹10,000.00 | ₹10,000.00 | **PASSED** |
| **`expense_to_income_ratio`** | 5,000 / 15,000 | 0.3333 | 0.3333 | **PASSED** |
| **`active_inflow_months`** | P1=3000, P2=0, P3=6000 | 2 periods | 2 | **PASSED** |
| **`zero_inflow_months`** | P1=3000, P2=0, P3=6000 | 3 - 2 = 1 period | 1 | **PASSED** |
| **`income_coefficient_of_variation`** | P1=3000, P2=0, P3=6000 ($\mu=3000, \sigma=2449.49$) | 2449.49 / 3000 = 0.8165 | 0.8165 | **PASSED** |
| **`high_expense_period_ratio`** | P1=200, P2=200, P3=2600 ($\text{avg}=1000, \text{thresh}=1500$) | 1 / 3 = 0.3333 | 0.3333 | **PASSED** |
| **`inflow_growth_trend_proxy`** | P1=1000, P3=3000 | (3000 - 1000) / 1000 = 2.0 | 2.0 | **PASSED** |
| **`transaction_volume_trend_proxy`** | P1=1 tx, P3=3 tx | (3 - 1) / 1 = 2.0 | 2.0 | **PASSED** |
| **`net_cash_flow_trend`** | P1_net = +1000, P3_net = +3000 | P3 > P1 -> POSITIVE | POSITIVE | **PASSED** |
| **`cash_buffer_ratio`** | Avg Bal = ₹5,100, Avg Monthly Exp = ₹1,000 | 5100 / 1000 = 5.1 | 5.1 | **PASSED** |

---

## 11. Test Results & Regression Verification

Full test execution output (`backend\.venv\Scripts\python.exe -m pytest`):

```
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-8.2.2, pluggy-1.6.0
rootdir: D:\aiaipd_5th_sem\CreditSetu
configfile: pytest.ini
testpaths: tests
collected 57 items

tests\test_phase1_backend.py ..........                                  [ 17%]
tests\test_phase2_auth.py ............                                   [ 38%]
tests\test_phase3_transactions.py ..................                     [ 70%]
tests\test_phase4_features.py .................                          [100%]

======================= 57 passed, 1 warning in 44.36s ========================
```

### Breakdown by Phase:
- **Phase 1 Regression Tests**: 10/10 PASSED
- **Phase 2 Regression Tests**: 12/12 PASSED
- **Phase 3 Regression Tests**: 18/18 PASSED
- **Phase 4 Feature Tests (Expanded)**: 17/17 PASSED
- **Total**: **57 PASSED, 0 FAILED**

---

## 12. Security & Transport Encryption Documentation (Corrected)
- Production transport encryption must be enforced through HTTPS/TLS at deployment infrastructure. The Phase 4 API does not log raw financial transaction data or secrets.
- Authentication: Rejects unauthenticated requests with `401 Unauthorized`.
- User Isolation: Queries filter strictly by `Transaction.user_id == current_user.user_id`.

---

## 13. Scope Verification & Governance Checklist
- [x] Credit score calculation (0–100): **NOT IMPLEMENTED**
- [x] ML model training / inference (XGBoost, Isolation Forest): **NOT IMPLEMENTED**
- [x] Transaction graph builder / degree centrality: **NOT IMPLEMENTED**
- [x] Explainability (SHAP / Counterfactuals): **NOT IMPLEMENTED**
- [x] Lender / Underwriter portal: **NOT IMPLEMENTED**
- [x] User financial dashboard: **NOT IMPLEMENTED**
- [x] CreditBot / Chatbot: **NOT IMPLEMENTED**

---

## 14. Remaining Limitations
1. Features are computed over a prototype 90-day window divided into 30-day sub-periods.
2. Inflows are identified via normalized `CREDIT` transaction types without semantic merchant classification.
3. No persistent feature database snapshotting is implemented in Phase 4 (features are extracted deterministically on-demand from stored transactions).

---

## 15. Phase Completion Status

```
============================================================
PHASE 4 COMPLETE — AWAITING USER REVIEW
============================================================
```

Phase 4 feature engineering pipeline corrections are 100% complete, fully tested (57/57 tests passing), reproducible, mathematically verified, and compliant with all project boundaries.

---

## 16. Next Phase Recommendation
Do **NOT** proceed to Phase 5 until explicit authorization is granted by the user.
