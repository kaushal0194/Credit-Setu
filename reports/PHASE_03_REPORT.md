# Phase 3 Completion Report – Bank Transaction Ingestion & Data Pipeline

**Project Name:** CreditSetu – AI-Powered Alternative Credit Scoring for the Credit-Invisible  
**Phase:** Phase 3 – Bank Transaction Ingestion & Data Pipeline ONLY  
**Date:** September 29, 2026  
**Status:** COMPLETE & VERIFIED (Phase 3 Review Corrections Applied)  

---

## 1. Phase Objective

The objective of Phase 3 was to build a clean, validated, and secure bank/UPI transaction ingestion pipeline for **CreditSetu**. This phase enables authenticated users to ingest transaction data via manual CSV file upload or via a simulated MOCK Account Aggregator consent interface, normalizes raw inputs into a canonical internal schema, enforces strict user ownership isolation, and persists verified records into SQLite storage for consumption by future feature engineering phases.

---

## 2. Scope

The scope of Phase 3 is strictly limited to:
* Data model definition for transaction persistence (`Transaction` table).
* Validation and normalization of incoming transaction records.
* Authenticated CSV upload endpoint (`POST /api/v1/transactions/upload-csv`).
* MOCK Account Aggregator ingestion endpoint (`POST /api/v1/transactions/mock-account-aggregator`).
* Authenticated user transaction retrieval endpoint (`GET /api/v1/transactions`).
* Automated unit & integration testing suite (40 total tests).
* Minimal React frontend UI for CSV file upload, Mock AA stream simulation, and stored transaction ledger table.

---

## 3. Requirements Addressed

* **Transaction Persistence**: Created persistent database storage for verified transaction records using `Numeric(12, 2)` fixed-precision fields.
* **Global `transaction_id` Uniqueness**: Enforced system-wide global primary key uniqueness for `transaction_id` across all database records.
* **CSV Ingestion**: Implemented multipart CSV upload parsing, column header validation, and error rejection.
* **Mock Account Aggregator**: Implemented a simulated RBI Account Aggregator consent ingestion endpoint sharing the same internal validation and normalization pipeline as CSV.
* **Normalization**: Normalized raw transaction types (`cr`, `dr`, `income`, `expense`, `deposit`, `withdrawal`) to canonical `CREDIT` / `DEBIT` values.
* **Date Parsing**: Supported ISO formats, `YYYY-MM-DD`, `DD-MM-YYYY`, and datetime strings.
* **User Ownership Isolation**: Strictly bound all ingested records to the authenticated JWT `user_id`, ignoring any `user_id` fields inside incoming files.
* **User Transaction Retrieval**: Implemented authenticated query endpoint returning records belonging exclusively to the current user.

---

## 4. Architecture Changes

```
               +-------------------------------------------------------+
               |  HTTP Request (Bearer JWT Authorization Header)       |
               +-------------------------------------------------------+
                                          |
                        [FastAPI Authentication Middleware]
                                          |
                      Extracts Authenticated User (user_id)
                                          |
             +----------------------------+----------------------------+
             |                                                         |
[POST /upload-csv (File)]                       [POST /mock-account-aggregator (JSON)]
             |                                                         |
             +----------------------------+----------------------------+
                                          |
                 +----------------------------------------------------+
                 | Shared Service: transaction_ingestion.py          |
                 | - Field Validation (amount > 0, date formats)      |
                 | - Type Normalization (CR/DR -> CREDIT/DEBIT)      |
                 | - Global Duplicate Check (transaction_id system-wide)|
                 | - User Ownership Binding (user_id = JWT identity)  |
                 | - Fixed Precision (Numeric(12,2) / Decimal)        |
                 +----------------------------------------------------+
                                          |
                         [SQLAlchemy ORM Transaction Model]
                                          |
                       [SQLite Database: creditsetu.db]
                                          |
               +-------------------------------------------------------+
               | GET /api/v1/transactions (Returns User's Tx Records)   |
               +-------------------------------------------------------+
```

---

## 5. Transaction Data Model

| Field | Type | Constraint | Description | Category |
|---|---|---|---|---|
| `transaction_id` | String(64) | Primary Key, Indexed | **GLOBALLY UNIQUE** transaction identifier | Official Report (`transaction_id`) |
| `user_id` | String(36) | ForeignKey(`users.user_id`), Indexed, Not Null | Authenticated owner ID | Official Report (`user_id`) |
| `transaction_date` | DateTime | Indexed, Not Null | Date/time of transaction | **ENGINEERING ASSUMPTION** |
| `transaction_type` | String(20) | Not Null | Normalized: `CREDIT` or `DEBIT` | **ENGINEERING ASSUMPTION** |
| `amount` | Numeric(12, 2) | Not Null (`> 0.00`) | Fixed-precision monetary value (₹) | **ENGINEERING DECISION** |
| `description` | String(255) | Nullable | Transaction memo / narration | **ENGINEERING ASSUMPTION** |
| `balance_after_transaction` | Numeric(12, 2) | Nullable | Fixed-precision balance post-transaction | **ENGINEERING DECISION** |
| `source` | String(50) | Not Null | `CSV_UPLOAD` or `MOCK_ACCOUNT_AGGREGATOR` | **ENGINEERING ASSUMPTION** |
| `created_at` | DateTime | Not Null | DB insertion timestamp | **ENGINEERING ASSUMPTION** |

---

## 6. CSV Schema & Specification

### Minimum Engineering CSV Specification
```csv
transaction_id,transaction_date,transaction_type,amount,description,balance_after_transaction
TXN_1001,2026-09-01 10:30:00,CREDIT,15000.00,UPI Received from Vendor A,15000.00
TXN_1002,2026-09-02 14:15:00,DEBIT,2500.00,Shop Inventory Purchase,12500.00
```

* **Required Header Columns**: `transaction_id`, `transaction_date`, `transaction_type`, `amount`.
* **Optional Columns**: `description`, `balance_after_transaction`.
* **Max File Size**: 5 MB limit (prototype boundary protection).
* **Identity Protection**: Any `user_id` column inside the CSV is ignored; ownership is derived exclusively from JWT authentication.

---

## 7. Validation Rules & Data Integrity Corrections

1. **Unauthenticated Request**: Rejects with `HTTP 401 Unauthorized`.
2. **Invalid File Format**: Non-CSV extensions reject with `HTTP 400 Bad Request`.
3. **Missing Header Columns**: Rejects with `HTTP 400 Bad Request` listing missing column names.
4. **Empty File / Header Only**: Rejects with `HTTP 400 Bad Request`.
5. **Invalid Date Format**: Row rejected if date string cannot be parsed.
6. **Invalid Transaction Type**: Row rejected if transaction type is unrecognized.
7. **Invalid Amount**: Row rejected if amount is `<= 0.00` or non-numeric (`HTTP 422` for JSON schema, row rejection for CSV).
8. **GLOBAL `transaction_id` Uniqueness**: Rejects row if `transaction_id` already exists globally across the entire database or within current batch (system-wide Primary Key constraint).

---

## 8. Normalization Rules

* **CREDIT Normalization**:
  * Inputs: `CREDIT`, `credit`, `cr`, `CR`, `income`, `deposit` $\rightarrow$ Normalized to `"CREDIT"`.
* **DEBIT Normalization**:
  * Inputs: `DEBIT`, `debit`, `dr`, `DR`, `expense`, `withdrawal` $\rightarrow$ Normalized to `"DEBIT"`.
* **Monetary Precision Normalization**:
  * Amounts are converted into `Decimal` instances quantized to 2 decimal places (`Decimal("0.01")`).
* **Semantic Neutrality**: No semantic category inference (e.g. salary, rent, groceries) is performed in Phase 3. Such features belong to Phase 4.

---

## 9. API Endpoints

| Method | Endpoint | Protection | Summary |
|---|---|---|---|
| `POST` | `/api/v1/transactions/upload-csv` | Bearer Token | Ingest multipart CSV file |
| `POST` | `/api/v1/transactions/mock-account-aggregator` | Bearer Token | Ingest JSON transaction payload (Mock AA) |
| `GET` | `/api/v1/transactions` | Bearer Token | Retrieve authenticated user's transactions |
| `POST` | `/api/v1/auth/register` | Public | Register user account |
| `POST` | `/api/v1/auth/login` | Public | Authenticate user & receive JWT |
| `GET` | `/api/v1/auth/me` | Bearer Token | Retrieve user profile |
| `GET` | `/health` | Public | System health check (`phase: "3"`) |
| `GET` | `/` | Public | Root metadata endpoint |

---

## 10. Authentication & Ownership Model

* **JWT Authorization**: All transaction endpoints use FastAPI `Depends(get_current_user)` enforcing HTTP Bearer JWT tokens.
* **Strict Ownership Binding**: The internal ingestion function sets `Transaction.user_id = current_user.user_id`.
* **Cross-User Isolation**: `GET /api/v1/transactions` explicitly filters by `Transaction.user_id == current_user.user_id`. User A cannot query or view User B's records under any circumstance.

---

## 11. Mock Account Aggregator Design

* **Purpose**: Simulates the eventual RBI Account Aggregator consent data flow.
* **Implementation**: Endpoint `POST /api/v1/transactions/mock-account-aggregator` accepts structured JSON payload containing consent handles and transaction arrays, passing records through the exact same normalization, validation, and fixed-precision storage pipeline as CSV uploads.
* **Labeling**: Explicitly labeled as **MOCK/DEMO** in API descriptions and UI badges. No claim of live regulatory connectivity is made.

---

## 12. Files Created

* [`backend/models/transaction.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/models/transaction.py): SQLAlchemy `Transaction` ORM model (Numeric(12,2) precision).
* [`backend/schemas/transaction.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/schemas/transaction.py): Pydantic validation schemas.
* [`backend/services/transaction_ingestion.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/services/transaction_ingestion.py): Global uniqueness validation, Decimal normalization, and batch persistence service.
* [`backend/services/__init__.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/services/__init__.py): Services package initializer.
* [`backend/routes/transactions.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/routes/transactions.py): FastAPI transaction router.
* [`sample_transactions.csv`](file:///d:/aiaipd_5th_sem/CreditSetu/sample_transactions.csv): Synthetic sample CSV file.
* [`tests/test_phase3_transactions.py`](file:///d:/aiaipd_5th_sem/CreditSetu/tests/test_phase3_transactions.py): Phase 3 unit & integration test suite (18 tests).
* [`reports/PHASE_03_REPORT.md`](file:///d:/aiaipd_5th_sem/CreditSetu/reports/PHASE_03_REPORT.md): Phase 3 completion report.

---

## 13. Files Modified

* [`backend/models/transaction.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/models/transaction.py): Replaced `Float` with `Numeric(12, 2, asdecimal=True)`.
* [`backend/services/transaction_ingestion.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/services/transaction_ingestion.py): Enforced system-wide global `transaction_id` uniqueness check and `Decimal("0.01")` quantization.
* [`tests/test_phase3_transactions.py`](file:///d:/aiaipd_5th_sem/CreditSetu/tests/test_phase3_transactions.py): Added tests for global `transaction_id` rejection across users and `Decimal(12, 2)` monetary storage precision.
* [`backend/main.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/main.py): Mounted `transactions_router` under `/api/v1/transactions` (`version: "0.3.0"`).
* [`frontend/src/App.jsx`](file:///d:/aiaipd_5th_sem/CreditSetu/frontend/src/App.jsx): Added CSV upload form, Mock AA simulation button, ingestion summary badge, and stored transaction ledger table.
* [`frontend/src/App.css`](file:///d:/aiaipd_5th_sem/CreditSetu/frontend/src/App.css): Added CSS styles for ingestion UI components.

---

## 14. Database Changes

* **Table Definition**: `transactions`
  * Columns: `transaction_id` (PK, String 64), `user_id` (FK -> `users.user_id`), `transaction_date`, `transaction_type`, `amount` (`Numeric(12, 2)`), `description`, `balance_after_transaction` (`Numeric(12, 2)`), `source`, `created_at`.
* **Primary Key Enforcement**: `transaction_id` serves as global Primary Key.

---

## 15. Tests & Correction Verification

Executed test suite containing **40 total unit tests** (`pytest`):

### Phase 3 Ingestion & Data Integrity Tests (18 Tests)
1. `test_authenticated_csv_upload_succeeds`: **PASSED** (201 Created, returns summary).
2. `test_unauthenticated_csv_upload_fails`: **PASSED** (401 Unauthorized).
3. `test_valid_csv_rows_stored_in_db`: **PASSED** (Verifies DB record creation & type normalization).
4. `test_invalid_file_extension_rejected`: **PASSED** (400 Bad Request for non-.csv).
5. `test_missing_required_columns_rejected`: **PASSED** (400 Bad Request with missing column list).
6. `test_invalid_row_values_handled`: **PASSED** (Accepts valid rows, rejects bad amount/type/date).
7. `test_duplicate_transaction_id_handling`: **PASSED** (Skips duplicate `transaction_id`).
8. **`test_global_transaction_id_uniqueness_across_users`**: **PASSED** (Verifies duplicate `transaction_id` is rejected system-wide across different users).
9. **`test_decimal_monetary_precision_preservation`**: **PASSED** (Verifies `Numeric(12, 2)` / `Decimal` exact monetary precision storage).
10. `test_empty_csv_handled_safely`: **PASSED** (400 Bad Request for 0-byte file).
11. `test_uploaded_transactions_belong_to_authenticated_user`: **PASSED** (Binds DB record to JWT user).
12. `test_user_a_cannot_retrieve_user_b_transactions`: **PASSED** (Verifies strict user isolation).
13. `test_user_id_column_in_csv_cannot_override_jwt_identity`: **PASSED** (Spoofed user_id ignored).
14. `test_mock_aa_ingestion_succeeds`: **PASSED** (201 Created for Mock AA JSON payload).
15. `test_mock_aa_and_csv_use_same_normalization`: **PASSED** (Verifies shared normalizer).
16. `test_mock_aa_rejects_invalid_data`: **PASSED** (422 validation for negative amount).
17. `test_normalize_transaction_type_aliases`: **PASSED** (Verifies type normalizer function).
18. `test_parse_transaction_date_formats`: **PASSED** (Verifies date parser formats).

---

## 16. Phase 1 Regression Results

* Executed all 10 Phase 1 foundation backend tests (`tests/test_phase1_backend.py`).
* **Result**: **10 / 10 PASSED** (0 failures).

---

## 17. Phase 2 Regression Results

* Executed all 12 Phase 2 authentication and security tests (`tests/test_phase2_auth.py`).
* **Result**: **12 / 12 PASSED** (0 failures).

---

## 18. Security Considerations

* **User Ownership Immutability**: `user_id` inside CSV files is discarded; the authenticated JWT identity is enforced.
* **File Upload Protections**: File size capped at 5 MB; file extensions restricted to `.csv`.
* **Stateless Token Verification**: Reuses Phase 2 JWT Bearer verification on all transaction endpoints.

---

## 19. Engineering Assumptions & Decisions

1. **Global Uniqueness Rule**: `transaction_id` is enforced as globally unique across the entire database as the system Primary Key.
2. **Fixed-Precision Monetary Type**: Standardized on `Numeric(12, 2)` / `Decimal("0.01")` to eliminate floating-point rounding errors in financial balance storage.
3. **Binary Transaction Types**: Standardized on `CREDIT` and `DEBIT`. Semantic categorization is deferred to Phase 4.
4. **File Size Limit**: Set 5 MB maximum prototype CSV file size limit to prevent memory abuse.

---

## 20. Known Issues

* **Sequential CSV Parsing**: DictReader processes rows sequentially. Large bulk imports (> 100,000 rows) would benefit from chunked stream processing in production.

---

## 21. Current Limitations

* **SQLite Concurrency**: SQLite write lock applies during batch insert; suitable for academic prototype scale.

---

## 22. Run Instructions

### Running Backend API (Port 8000)
```powershell
cd d:\aiaipd_5th_sem\CreditSetu\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload --port 8000
```

### Running Complete Test Suite (All 40 Tests)
```powershell
cd d:\aiaipd_5th_sem\CreditSetu
backend\.venv\Scripts\python.exe -m pytest
```

### Building Frontend Production Bundle
```powershell
cd d:\aiaipd_5th_sem\CreditSetu\frontend
npm run build
```

---

## 23. Verification Evidence

1. **Pytest Suite Run Output**:
   ```
   collected 40 items
   tests\test_phase1_backend.py ..........                                  [ 25%]
   tests\test_phase2_auth.py ............                                   [ 55%]
   tests\test_phase3_transactions.py ..................                     [100%]
   ======================== 40 passed in 22.73s ========================
   ```

2. **Vite Production Build Output**:
   ```
   ✓ 17 modules transformed.
   dist/index.html                   0.61 kB
   dist/assets/index-DZme6c1v.css    8.70 kB
   dist/assets/index-BBDo_kVe.js   233.08 kB
   ✓ built in 259ms
   ```

3. **Live REST GET /health Output**:
   ```json
   {
     "status": "ok",
     "service": "CreditSetu backend",
     "phase": "3",
     "version": "0.3.0"
   }
   ```

---

## 24. Explicit List of Forbidden / Future Features NOT Implemented

* ❌ **Feature Engineering** *(Phase 4+)*
* ❌ **Income Stability Calculations** *(Phase 4+)*
* ❌ **Expense Risk Calculations** *(Phase 4+)*
* ❌ **Repayment Capacity Calculations** *(Phase 4+)*
* ❌ **Business Growth Calculations** *(Phase 4+)*
* ❌ **Transaction Graph & Degree Centrality** *(Phase 5+)*
* ❌ **XGBoost & Isolation Forest Models** *(Phase 6+)*
* ❌ **Credit Health Score Calculation (0–100)** *(Phase 7+)*
* ❌ **SHAP Waterfall Explainability** *(Phase 8+)*
* ❌ **Counterfactual Simulator** *(Phase 8+)*
* ❌ **User Financial Dashboard & Lender Portal** *(Phase 9+)*
* ❌ **CreditBot AI Assistant** *(Phase 9+)*
* ❌ **Real RBI Account Aggregator Integration** *(Not real; explicitly MOCK/DEMO)*

---

## 25. Phase Completion Status

**PHASE 3 CORRECTIONS COMPLETE — AWAITING USER REVIEW**

All Phase 3 requirements, global uniqueness rules, fixed-precision monetary storage, automated unit tests, and regression verifications are 100% complete and passing.

---

## 26. Next Phase Recommendation

**Phase 4 (Pending Approval)**: Feature Engineering Pipeline (Extracting financial behavioral metrics from stored transaction records).

*Strict Stop Rule Active: Halting execution. Awaiting explicit user review and approval before proceeding to Phase 4.*
