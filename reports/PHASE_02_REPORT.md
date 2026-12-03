# Phase 2 Completion Report – Authentication & User System

**Project Name:** CreditSetu – AI-Powered Alternative Credit Scoring for the Credit-Invisible  
**Phase:** Phase 2 – Authentication + User System ONLY  
**Date:** September 28, 2026  
**Status:** COMPLETE & VERIFIED (Security Correction Applied)  

---

## 1. Phase Objective

The objective of Phase 2 was to construct the identity and access management layer for **CreditSetu**. This phase establishes registered users, role assignments, secure bcrypt password hashing, JWT stateless authentication, and unique `user_id` generation (`USR_...`) to serve as the foundation that future financial transaction data will be linked to.

---

## 2. Requirements Addressed

* **User Identity**: Supported concept of registered CreditSetu user with a unique `user_id`.
* **Authentication**: Implemented user registration, user login, secure password hashing, and token-based session management.
* **User Profile**: Protected `/api/v1/auth/me` endpoint returning profile data.
* **Role Management**: Supported explicit role differentiation between `END_USER` (vendors/gig workers) and `LENDER` (NBFC representatives).
* **Strict Security Correction**: Removed fallback default JWT signing keys; mandatory environment variable configuration (`JWT_SECRET_KEY`) enforced.
* **Scope Governance**: Zero sensitive financial or prior credit card/loan history requested at registration.

---

## 3. Technology & Architecture Decisions

* **Database Engine**: SQLite via SQLAlchemy ORM. SQLite was selected for persistent local storage in an academic prototype environment.
* **Password Security**: `passlib` with `bcrypt` (work factor 12) for non-reversible, salted password hashing.
* **Session Mechanism**: JWT (JSON Web Tokens) with HS256 signature scheme (`python-jose`), enabling stateless HTTP Bearer authorization.
* **Environment Configuration**: Enforced mandatory `JWT_SECRET_KEY` environment variable with template `.env.example` placeholder.
* **Input Validation**: Pydantic v2 schemas (`EmailStr`, string bounds, role enums).

---

## 4. User Model

| Field | Type | Constraint | Description |
|---|---|---|---|
| `user_id` | String(36) | Primary Key | Format: `USR_` + 12 hex characters (e.g., `USR_3772AA730E6B`) |
| `email` | String(255) | Unique, Indexed, Lowercase | User email address used as login username |
| `full_name` | String(255) | Not Null | User profile name |
| `hashed_password` | String(255) | Not Null | Salted bcrypt hash ($2b$) |
| `role` | String(50) | Not Null | Enum: `END_USER` or `LENDER` |
| `created_at` | DateTime | Not Null | ISO UTC timestamp |

---

## 5. Authentication Flow

```
[Client] ---> POST /api/v1/auth/register (Email, Full Name, Password, Role)
            ---> Hashes password via bcrypt -> Saves User DB Record -> Returns User Schema

[Client] ---> POST /api/v1/auth/login (Email, Password)
            ---> Verifies password hash -> Generates JWT Access Token -> Returns Token Payload

[Client] ---> GET /api/v1/auth/me (Header: Authorization: Bearer <JWT_TOKEN>)
            ---> Decodes JWT token -> Validates expiration & user_id -> Returns User Profile
```

---

## 6. Role System

* **`END_USER`**: Informal earners, street vendors, gig workers seeking alternative credit assessment.
* **`LENDER`**: Bank and NBFC underwriting officers reviewing credit applications.

---

## 7. Security Implementation & Phase 2 Security Correction

* **No Plaintext Passwords**: Raw passwords are never written to database logs or persistence files.
* **Bcrypt Hashing**: All passwords are processed using `passlib.context.CryptContext(schemes=["bcrypt"])`.
* **Strict Environment Key Enforcement**: Removed all hardcoded and default fallback JWT secret strings. `backend/core/security.py` verifies that `JWT_SECRET_KEY` is explicitly set in environment or `.env` file. If missing or empty, the module immediately raises a `RuntimeError("FATAL SECURITY CONFIGURATION ERROR: JWT_SECRET_KEY environment variable is required...")` and halts execution.
* **Environment Configuration Templates**: Provided `.env.example` with placeholder `JWT_SECRET_KEY=change_this_to_a_random_secret`.
* **Input Validation**: Pydantic models reject invalid email formats (`422 Unprocessable Entity`) and short passwords (< 6 characters).

---

## 8. APIs & Routes

| Method | Endpoint | Protection | Summary |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Register new user account |
| `POST` | `/api/v1/auth/login` | Public | Authenticate user & receive JWT token |
| `GET` | `/api/v1/auth/me` | Bearer Token | Retrieve authenticated user profile |
| `GET` | `/health` | Public | System health monitoring endpoint |
| `GET` | `/` | Public | Root API metadata endpoint |

---

## 9. Files Created

* [`backend/db/database.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/db/database.py): SQLAlchemy engine & session factory.
* [`backend/db/__init__.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/db/__init__.py): DB package initializer.
* [`backend/models/user.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/models/user.py): SQLAlchemy User model definition.
* [`backend/models/__init__.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/models/__init__.py): Models package initializer.
* [`backend/schemas/user.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/schemas/user.py): Pydantic request/response validation schemas.
* [`backend/schemas/__init__.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/schemas/__init__.py): Schemas package initializer.
* [`backend/core/security.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/core/security.py): Password hashing and JWT token utility module (Strict JWT_SECRET_KEY enforced).
* [`backend/core/__init__.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/core/__init__.py): Core package initializer.
* [`backend/routes/auth.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/routes/auth.py): Authentication API routes and dependency handlers.
* [`backend/routes/__init__.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/routes/__init__.py): Routes package initializer.
* [`backend/.env.example`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/.env.example): Backend environment template file.
* [`backend/.env`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/.env): Backend environment configuration file.
* [`tests/test_phase2_auth.py`](file:///d:/aiaipd_5th_sem/CreditSetu/tests/test_phase2_auth.py): Automated authentication test suite (12 unit tests including JWT_SECRET_KEY enforcement).
* [`reports/PHASE_02_REPORT.md`](file:///d:/aiaipd_5th_sem/CreditSetu/reports/PHASE_02_REPORT.md): Phase 2 completion report.

---

## 10. Files Modified

* [`backend/core/security.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/core/security.py): Removed default secret fallback and added `RuntimeError` guard if `JWT_SECRET_KEY` is missing.
* [`backend/requirements.txt`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/requirements.txt): Appended Phase 2 dependencies (`sqlalchemy`, `passlib[bcrypt]`, `python-jose[cryptography]`, `python-multipart`, `email-validator`, `bcrypt`).
* [`backend/main.py`](file:///d:/aiaipd_5th_sem/CreditSetu/backend/main.py): Mounted `auth_router` under `/api/v1/auth` and enabled DB auto-migration (`Base.metadata.create_all`).
* [`frontend/src/App.jsx`](file:///d:/aiaipd_5th_sem/CreditSetu/frontend/src/App.jsx): Added Phase 2 Login/Register tab forms, token management, and authenticated User Profile card.
* [`frontend/src/App.css`](file:///d:/aiaipd_5th_sem/CreditSetu/frontend/src/App.css): Added CSS styling for auth forms, profile display, role badges, and alert notifications.
* [`tests/test_phase1_backend.py`](file:///d:/aiaipd_5th_sem/CreditSetu/tests/test_phase1_backend.py): Updated health/root assertion strings for regression compatibility.

---

## 11. Database & Data Changes

* **New File Created**: `backend/creditsetu.db` (SQLite Database file created automatically on application start).
* **New Table Created**: `users` (containing columns `user_id`, `email`, `full_name`, `hashed_password`, `role`, `created_at`).

---

## 12. Tests

Ran test suite containing 12 Phase 2 unit tests in `tests/test_phase2_auth.py`:

1. `test_successful_registration`: **PASSED** (returns 201 Created with `user_id` starting `USR_`).
2. `test_duplicate_registration_fails`: **PASSED** (returns 400 Bad Request on duplicate email).
3. `test_invalid_registration_data`: **PASSED** (returns 422 for bad email / short password).
4. `test_successful_login`: **PASSED** (returns 200 OK with Bearer access token).
5. `test_incorrect_password_fails`: **PASSED** (returns 401 Unauthorized on password mismatch).
6. `test_unknown_user_login_fails`: **PASSED** (returns 401 Unauthorized for unregistered email).
7. `test_authentication_protected_endpoint`: **PASSED** (returns 200 OK for `/me` with valid Bearer token).
8. `test_invalid_or_missing_auth_token_fails`: **PASSED** (returns 401 Unauthorized for bad/missing token).
9. `test_user_id_uniqueness`: **PASSED** (verifies distinct generated user IDs across multiple registrations).
10. `test_role_handling`: **PASSED** (verifies `END_USER` and `LENDER` role assignments).
11. `test_password_storage_is_not_plaintext`: **PASSED** (inspects DB record to confirm bcrypt `$2b$` salt/hash).
12. `test_missing_jwt_secret_key_raises_runtime_error`: **PASSED** (verifies `RuntimeError` is raised if `JWT_SECRET_KEY` is not present).

---

## 13. Phase 1 Regression Tests

Ran all 10 Phase 1 foundation backend tests in `tests/test_phase1_backend.py`:
* **Result**: **10 / 10 PASSED** (0 failures). `/health` and `/` endpoints continue functioning properly.
* **Overall Test Suite Total**: **22 PASSED, 0 FAILED** in 4.93 seconds.

---

## 14. Requirement Mapping

| Requirement | Implementation Status | Notes |
|---|---|---|
| Registered User Concept | **IMPLEMENTED** | `User` DB model & unique `user_id` generator |
| User Registration | **IMPLEMENTED** | `POST /api/v1/auth/register` |
| User Login | **IMPLEMENTED** | `POST /api/v1/auth/login` |
| Secure Password Hashing | **IMPLEMENTED** | `passlib` bcrypt hashing ($2b$) |
| Session / Auth Mechanism | **IMPLEMENTED** | JWT HS256 Bearer Tokens |
| Mandatory JWT Environment Key | **IMPLEMENTED** | Explicit `JWT_SECRET_KEY` check (no fallback) |
| User Profile | **IMPLEMENTED** | Protected `GET /api/v1/auth/me` |
| Unique User ID | **IMPLEMENTED** | `USR_` + 12-char hex string |
| Role Support (`END_USER`, `LENDER`) | **IMPLEMENTED** | Supported in schemas, DB model, & JWT claims |
| Transaction Data Ingestion | **NOT IMPLEMENTED** | Reserved for later authorized phases |
| Account Aggregator / CSV Upload | **NOT IMPLEMENTED** | Reserved for later authorized phases |
| Feature Engineering / ML Models | **NOT IMPLEMENTED** | Reserved for later authorized phases |
| Credit Health Score (0–100) | **NOT IMPLEMENTED** | Reserved for later authorized phases |
| SHAP & Counterfactuals | **NOT IMPLEMENTED** | Reserved for later authorized phases |
| User & Lender Dashboards | **NOT IMPLEMENTED** | Reserved for later authorized phases |
| CreditBot Assistant | **NOT IMPLEMENTED** | Reserved for later authorized phases |

---

## 15. Engineering Assumptions

1. **SQLite Storage**: SQLite database file (`creditsetu.db`) is stored inside `backend/` for persistence across application restarts.
2. **Stateless JWT**: Bearer tokens expire after 24 hours (1440 minutes) by default, eliminating server-side session lookup overhead.

---

## 16. Known Issues

* **Token Revocation**: Logout is currently client-side (removing token from `localStorage`). Server-side token blacklisting is not implemented in Phase 2.

---

## 17. Current Limitations

* **Single Instance SQLite**: Designed for academic prototype scale; SQLite write locks limit multi-threaded concurrent write throughput compared to PostgreSQL.

---

## 18. Run Instructions

### Running Backend API (Port 8000)
```powershell
cd d:\aiaipd_5th_sem\CreditSetu\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload --port 8000
```

### Running Test Suite (All 22 Tests)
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

## 19. Verification Evidence

1. **Pytest Run Output**:
   ```
   collected 22 items
   tests\test_phase1_backend.py ..........                                  [ 45%]
   tests\test_phase2_auth.py ............                                   [100%]
   ======================== 22 passed in 4.93s ========================
   ```

2. **Vite Production Build Output**:
   ```
   ✓ 17 modules transformed.
   dist/index.html                   0.61 kB
   dist/assets/index-DJxBu9VW.css    6.97 kB
   dist/assets/index-DslBxIl9.js   227.23 kB
   ✓ built in 306ms
   ```

3. **Live REST Registration Test Response**:
   ```json
   {
     "user_id": "USR_3772AA730E6B",
     "email": "vendor_live@creditsetu.org",
     "full_name": "Ramesh Kumar Live",
     "role": "END_USER",
     "created_at": "2026-09-28T18:10:09.875677"
   }
   ```

4. **Live GET /health Verification**:
   ```json
   {
     "status": "ok",
     "service": "CreditSetu backend",
     "phase": "2",
     "version": "0.2.0"
   }
   ```

---

## 20. Phase Completion Status

**Phase 2 Security Correction is COMPLETE and VERIFIED.** All 10 security correction requirements have been satisfied.

---

## 21. Next Phase

**Phase 3 (Pending Approval)**: Bank Transaction Ingestion & Data Pipeline (CSV Uploader / Mock Account Aggregator Interface).

*Strict Stop Rule Active: Halting execution. Awaiting explicit user approval before proceeding to Phase 3.*
