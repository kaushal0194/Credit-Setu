"""
CreditSetu Backend – Phase 10
=============================
FastAPI backend server supporting Phase 1 foundation, Phase 2 authentication,
Phase 3 transaction ingestion, Phase 4 feature engineering, Phase 5 transaction graph engine,
Phase 6 machine learning model engine, Phase 7 credit health score engine,
Phase 8 SHAP explainability & counterfactual engine, Phase 9 Lender Dashboard & CreditBot,
and Phase 10 Final Integration, Testing, Security & Demo Readiness.
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from routes.auth import router as auth_router
from routes.transactions import router as transactions_router
from routes.features import router as features_router
from routes.graph_features import router as graph_features_router
from routes.ml_features import router as ml_features_router
from routes.score import router as score_router
from routes.explainability import router as explainability_router
from routes.lender import router as lender_router
from routes.creditbot import router as creditbot_router

# Load environment variables
load_dotenv()

# Initialize SQLite tables ONLY when explicitly running in sqlite mode (never in production)
if os.getenv("DATABASE_BACKEND", "firestore").strip().lower() == "sqlite":
    if os.getenv("ENVIRONMENT", "development").strip().lower() == "production":
        raise RuntimeError("SQLite backend is prohibited when ENVIRONMENT=production.")
    from db.database import Base, engine
    Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="CreditSetu API",
    description=(
        "AI-Powered Alternative Credit Scoring for the Credit-Invisible. "
        "Phase 10 – Final Integration, Testing, Security & Demo Readiness."
    ),
    version="1.0.0",
)

# CORS Configuration
_default_origins = "http://localhost:5173,http://127.0.0.1:5173"
_raw_origins = os.getenv("ALLOWED_ORIGINS", _default_origins)
_frontend_origin = os.getenv("FRONTEND_ORIGIN", "").strip()
_vercel_url = os.getenv("VERCEL_URL", "").strip()
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]
if _frontend_origin and _frontend_origin not in ALLOWED_ORIGINS:
    ALLOWED_ORIGINS.append(_frontend_origin)
if _vercel_url:
    _vercel_origin = _vercel_url if _vercel_url.startswith("http") else f"https://{_vercel_url}"
    if _vercel_origin not in ALLOWED_ORIGINS:
        ALLOWED_ORIGINS.append(_vercel_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount application routers
app.include_router(auth_router)
app.include_router(transactions_router)
app.include_router(features_router)
app.include_router(graph_features_router, prefix="/api/v1")
app.include_router(ml_features_router, prefix="/api/v1")
app.include_router(score_router)
app.include_router(explainability_router, prefix="/api/v1")
app.include_router(lender_router)
app.include_router(creditbot_router)


# ---------------------------------------------------------------------------
# Core Routes
# ---------------------------------------------------------------------------

@app.get("/", tags=["Info"])
def root():
    """Root endpoint returning basic project identification information."""
    return {
        "project": "CreditSetu",
        "description": "AI-Powered Alternative Credit Scoring for the Credit-Invisible",
        "phase": "Phase 10 – Final Integration, Testing, Security & Demo Readiness",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint used by frontend to verify connectivity."""
    return {
        "status": "ok",
        "service": "CreditSetu backend",
        "phase": "10",
        "version": "1.0.0",
    }



