# PHASE 05 REPORT: TRANSACTION GRAPH CONSTRUCTION ENGINE
**CreditSetu: AI-Powered Alternative Credit Scoring for the Credit-Invisible**

---

## 1. Phase Objective
Phase 5 implements a deterministic Transaction Graph Construction Engine that transforms Phase 3 stored bank/UPI transaction records belonging to an authenticated user into a structured transaction-network graph and deterministic graph-derived features (such as unique counterparty count and degree centrality metrics). This phase prepares graph features for future ML modeling phases without performing any credit scoring or automated lending decisions.

---

## 2. Scope
- **Included**:
  - Deterministic graph construction engine (`backend/services/graph_engine.py`).
  - Counterparty normalization strategy (prefix stripping, case normalization, non-alphanumeric cleaning).
  - Explicit fallback handling for missing/empty transaction descriptions (`CP_UNSPECIFIED_COUNTERPARTY`).
  - Directed edge representation reflecting financial cash flow direction:
    - CREDIT (Inflow): `Counterparty Node -> User Node`
    - DEBIT (Outflow): `User Node -> Counterparty Node`
  - Fixed-precision monetary aggregations (`Decimal` arithmetic).
  - Deterministic graph-derived metrics:
    - `unique_counterparty_count`
    - `incoming_counterparty_count`
    - `outgoing_counterparty_count`
    - `bi_directional_counterparty_count`
    - `incoming_degree`, `outgoing_degree`, `raw_total_degree`
    - `normalized_degree_centrality`
    - `total_graph_transaction_count`, `total_graph_amount`, `total_incoming_amount`, `total_outgoing_amount`, `max_single_counterparty_volume`
  - Authenticated API endpoint `GET /api/v1/graph-features` enforcing strict JWT ownership isolation.
  - Minimal frontend transaction graph inspection UI panel.
  - Unit, integration, reproducibility, and regression test suite (`tests/test_phase5_graph.py`).
- **Excluded (STRICTLY FORBIDDEN IN PHASE 5)**:
  - Credit Health Score generation (0–100 scoring, risk scores, approval probabilities strictly prohibited).
  - Machine learning models (XGBoost, Isolation Forest, model training/inference strictly prohibited).
  - Explainability mechanisms (SHAP values, counterfactual simulation strictly prohibited).
  - Lender or financial decision dashboards.

---

## 3. Official Requirements Addressed
The CreditSetu official report identifies transaction-network graph modeling as a core architectural component, specifically highlighting graph-based behavioral metrics such as degree centrality and unique counterparty interaction counts to evaluate transaction velocity and counterparty network diversity for credit-invisible informal earners.

---

## 4. What the Official Report Does NOT Specify & Engineering Assumptions
The official report establishes the high-level transaction graph concept and degree centrality metric but does **NOT** specify exact graph storage schemas, node/edge definitions, edge direction rules, description-matching strategies, or mathematical normalization choices.

All detailed choices introduced in Phase 5 are explicit **ENGINEERING ASSUMPTIONS / IMPLEMENTATION DECISIONS**:
1. **Dynamic Graph Construction**: The graph is constructed dynamically on-demand from stored SQLite transaction records. SQLite remains the single source of truth; dedicated graph tables (or Neo4j) are omitted to maintain prototype simplicity.
2. **Deterministic Description Normalization**: Raw transaction descriptions are converted to uppercase, stripped of transactional noise prefixes (`UPI RECEIVED FROM `, `PAYMENT TO `, `MOCK AA: `, etc.), and converted to snake_case keys prefixed with `CP_`.
3. **Missing Description Policy**: Transactions missing descriptions map to `CP_UNSPECIFIED_COUNTERPARTY` and are tracked via `unspecified_counterparty_count` in metadata. No synthetic entity names are fabricated.
4. **Directed Edge Flow**: Edges are directed to mirror real cash movement ($CP \to User$ for CREDIT inflow; $User \to CP$ for DEBIT outflow).
5. **Normalized Degree Centrality Formula**: 
   $$\text{normalized\_degree\_centrality} = \frac{\text{unique\_counterparty\_count}}{\max(1, \text{node\_count} - 1)}$$
   For an ego network of 1 User node + $K$ Counterparty nodes, this ratio equals $1.0$ when $K > 0$, representing maximal centrality for the central user hub.

---

## 5. Existing Architecture Reused
- **FastAPI / Python 3.11**: Web API framework.
- **SQLAlchemy / SQLite**: Database ORM and transaction persistence (`Transaction` model).
- **JWT Authentication**: User identity verification (`get_current_user`).
- **Decimal Precision**: Monetary amounts aggregated using `Decimal` fixed-precision arithmetic to prevent floating-point rounding errors.

---

## 6. Graph Model & Topology Specification

```
Incoming CREDIT Inflow:
  [ Counterparty Node: CP_STORE_ALPHA ]  ──(Directed Edge)──>  [ User Node: USER_USR_123 ]

Outgoing DEBIT Outflow:
  [ User Node: USER_USR_123 ]  ──(Directed Edge)──>  [ Counterparty Node: CP_UTILITY_COMPANY ]
```

### 6.1 Node Definitions
- **User Node**: `USER_<user_id>` (Type: `USER`). Represents the authenticated CreditSetu user (ego node).
- **Counterparty Node**: `CP_<NORMALIZED_KEY>` (Type: `COUNTERPARTY`). Represents distinct transaction counterparties extracted from descriptions.

### 6.2 Edge Definitions
- **Source Node**: `CP_<key>` for CREDIT; `USER_<user_id>` for DEBIT.
- **Target Node**: `USER_<user_id>` for CREDIT; `CP_<key>` for DEBIT.
- **Edge Attributes**:
  - `transaction_count` (Integer): Total transactions between node pair.
  - `total_amount` (Float / Decimal): Aggregated monetary volume.
  - `first_transaction_date` (ISO-8601 String): Date of oldest transaction in edge.
  - `last_transaction_date` (ISO-8601 String): Date of newest transaction in edge.

---

## 7. Counterparty Identification & Normalization Rules

Raw description text is processed via the following deterministic pipeline:
1. Strip leading/trailing whitespace. Convert string to uppercase.
2. Strip common transactional prefixes using regex patterns (`UPI RECEIVED FROM `, `UPI PAYOUT TO `, `PAYMENT TO `, `PAYMENT FROM `, `MOCK AA: `, `DEPOSIT FROM `, etc.).
3. Replace non-alphanumeric characters with underscores (`_`).
4. If resulting string is empty or original description was `None`, return `("CP_UNSPECIFIED_COUNTERPARTY", True)`.
5. Otherwise, return `("CP_" + clean_text, False)`.

---

## 8. Time Window & Data Leakage Prevention
- **Analysis Window**: 90 days ending at `as_of_date` cutoff (`Transaction.transaction_date <= cutoff_date` and `Transaction.transaction_date >= (cutoff_date - 90 days)`).
- **Timezone Safety**: `as_of_date` is converted to a timezone-naive UTC datetime object to ensure safe comparison against SQLite database datetime records.
- **No Future Data Leakage**: Transactions dated after `as_of_date` are strictly excluded from graph construction.

---

## 9. API Endpoint Specification

### `GET /api/v1/graph-features`
- **Security**: Requires HTTP Bearer JWT Authentication (`Authorization: Bearer <token>`).
- **Query Parameters**:
  - `as_of_date` (Optional, ISO-8601 string): Cutoff timestamp. Defaults to current UTC time.
  - `window_days` (Optional, Integer): Historical analysis window (default `90`).
- **Response**: `200 OK` JSON matching `GraphFeatureSetResponseSchema`.
- **User Isolation**: Automatically extracts features for `current_user.user_id`. Clients cannot request graphs for other users.

---

## 10. Manual Expected vs Actual Verification

Synthetic transaction dataset created for manual calculation verification:
- **User**: Test User Alpha
- **Transactions**:
  1. `S1`: 2026-09-01 | CREDIT | ₹10,000.00 | Description: "Merchant Alpha"
  2. `S2`: 2026-09-02 | DEBIT  | ₹ 2,000.00 | Description: "Merchant Alpha"
  3. `S3`: 2026-09-03 | CREDIT | ₹ 5,000.00 | Description: "Store Beta"
  4. `S4`: 2026-09-04 | DEBIT  | ₹ 3,000.00 | Description: "Utility Gamma"

### Verification Table:

| Metric / Attribute | Formula / Definition | Expected Manual Value | Pipeline Output | Status |
| :--- | :--- | :--- | :--- | :--- |
| `transaction_count` | Total transactions | `4` | `4` | **PASSED** |
| `node_count` | User node + Unique CPs | `1 + 3 = 4` | `4` | **PASSED** |
| `edge_count` | Unique directed edges | `4` | `4` | **PASSED** |
| `unique_counterparty_count` | Distinct CPs | `3` (Alpha, Beta, Gamma) | `3` | **PASSED** |
| `incoming_counterparty_count` | CPs providing CREDIT | `2` (Alpha, Beta) | `2` | **PASSED** |
| `outgoing_counterparty_count` | CPs receiving DEBIT | `2` (Alpha, Gamma) | `2` | **PASSED** |
| `bi_directional_counterparty_count` | CPs with CREDIT & DEBIT | `1` (Alpha) | `1` | **PASSED** |
| `total_graph_amount` | $10000 + 2000 + 5000 + 3000$ | `₹20,000.00` | `₹20,000.00` | **PASSED** |
| `total_incoming_amount` | $10000 + 5000$ | `₹15,000.00` | `₹15,000.00` | **PASSED** |
| `total_outgoing_amount` | $2000 + 3000$ | `₹5,000.00` | `₹5,000.00` | **PASSED** |
| `max_single_counterparty_volume` | Alpha total ($10000 + 2000$) | `₹12,000.00` | `₹12,000.00` | **PASSED** |
| `incoming_degree` | Incoming edges to User | `2` | `2` | **PASSED** |
| `outgoing_degree` | Outgoing edges from User | `2` | `2` | **PASSED** |
| `normalized_degree_centrality` | $3 / (4 - 1)$ | `1.0` | `1.0` | **PASSED** |

---

## 11. Test Results & Regression Verification

Full test execution output (`backend\.venv\Scripts\python.exe -m pytest`):

```
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-8.2.2, pluggy-1.6.0
rootdir: D:\aiaipd_5th_sem\CreditSetu
configfile: pytest.ini
testpaths: tests
collected 71 items

tests\test_phase1_backend.py ..........                                  [ 14%]
tests\test_phase2_auth.py ............                                   [ 30%]
tests\test_phase3_transactions.py ..................                     [ 56%]
tests\test_phase4_features.py .................                          [ 80%]
tests\test_phase5_graph.py ..............                                [100%]

================== 71 passed, 1 warning in 61.99s (0:01:01) ===================
```

### Breakdown by Phase:
- **Phase 1 Regression Tests**: 10/10 PASSED
- **Phase 2 Regression Tests**: 12/12 PASSED
- **Phase 3 Regression Tests**: 18/18 PASSED
- **Phase 4 Feature Tests**: 17/17 PASSED
- **Phase 5 Graph Engine Tests**: 14/14 PASSED
- **Total Test Suite**: **71 PASSED, 0 FAILED**

---

## 12. Frontend Build & Backend Health Verification
- **Frontend Build (`npm run build`)**: Vite production build succeeded with `0` errors (`dist/assets/index-CJXY0J4F.js` 244.89 kB).
- **Backend Health Check (`GET /health`)**: Returned `{"status":"ok","service":"CreditSetu backend","phase":"5","version":"0.5.0"}`.

---

## 13. Files Created & Modified

### Files Created:
1. `backend/services/graph_engine.py`: Graph construction and metric calculation engine.
2. `backend/schemas/graph_features.py`: Pydantic response schemas for graph features.
3. `backend/routes/graph_features.py`: FastAPI route handler for `GET /api/v1/graph-features`.
4. `tests/test_phase5_graph.py`: Comprehensive Phase 5 test suite (14 test cases).
5. `reports/PHASE_05_REPORT.md`: Phase 5 report documentation.

### Files Modified:
1. `backend/main.py`: Mounted `graph_features_router` under `/api/v1`, updated phase to `"5"` and version to `"0.5.0"`.
2. `frontend/src/App.jsx`: Added Phase 5 Transaction Graph Inspection UI panel and updated header badge.

---

## 14. Security & Governance Verification
1. **Authentication Required**: `GET /api/v1/graph-features` rejects unauthenticated requests with `401 Unauthorized`.
2. **User Ownership Isolation**: Graph construction queries transactions filtered strictly by `Transaction.user_id == current_user.user_id`.
3. **No Financial Data Leakage**: Graph data is served over TLS/HTTPS JSON responses without sensitive PII or raw secrets logged.
4. **Data Leakage Control**: Cutoff date filtering (`Transaction.transaction_date <= cutoff_date`) strictly excludes transactions after `as_of_date`.
5. **Zero Credit Scoring**: Graph features remain pure graph topology metrics without conversion into credit scores (0–100) or ML predictions.

---

## 15. Known Issues & Limitations
1. Counterparty extraction relies on deterministic normalization of raw transaction description strings. Variations in merchant description formatting (e.g. spelling errors in raw bank statements) may create separate counterparty nodes.
2. Graph data is calculated dynamically on-demand from stored transactions. No persistent graph caching is implemented in Phase 5.

---

## 16. Explicit Future Functionality NOT Implemented
- [x] Credit score calculation (0–100 scoring): **NOT IMPLEMENTED**
- [x] ML model training / inference (XGBoost, Isolation Forest): **NOT IMPLEMENTED**
- [x] Explainability (SHAP / Counterfactuals): **NOT IMPLEMENTED**
- [x] Lender / Underwriter portal: **NOT IMPLEMENTED**
- [x] User financial dashboard: **NOT IMPLEMENTED**
- [x] CreditBot / Chatbot: **NOT IMPLEMENTED**

---

## 17. Phase Completion Status

```
============================================================
PHASE 5 COMPLETE — AWAITING USER REVIEW
============================================================
```

Phase 5 Transaction Graph Construction Engine is 100% complete, fully tested (71/71 tests passing), reproducible, mathematically verified, and compliant with all project governance boundaries.

---

## 18. Next Phase Recommendation
Upon user review and formal approval of Phase 5, the recommended next step is **Phase 6 — Machine Learning Model Engine** (training and evaluating XGBoost and Isolation Forest risk models using Phase 4 and Phase 5 features). Do **NOT** proceed to Phase 6 until explicit authorization is granted by the user.
