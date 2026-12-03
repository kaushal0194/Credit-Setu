"""
CreditSetu – Phase 1 Backend Tests (Regression Test Suite)
==========================================================
Tests the API foundation routes (/ and /health).
Updated to support Phase 2+ version progression.
"""

import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


class TestRootEndpoint:
    """Tests for the root / endpoint."""

    def test_root_returns_200(self):
        response = client.get("/")
        assert response.status_code == 200

    def test_root_contains_project_name(self):
        data = client.get("/").json()
        assert data["project"] == "CreditSetu"

    def test_root_contains_status(self):
        data = client.get("/").json()
        assert data["status"] == "running"

    def test_root_contains_phase(self):
        data = client.get("/").json()
        assert "Phase" in data["phase"]


class TestHealthEndpoint:
    """Tests for the GET /health endpoint."""

    def test_health_returns_200(self):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_status_is_ok(self):
        data = client.get("/health").json()
        assert data["status"] == "ok"

    def test_health_service_name(self):
        data = client.get("/health").json()
        assert data["service"] == "CreditSetu backend"

    def test_health_returns_json(self):
        response = client.get("/health")
        assert "application/json" in response.headers["content-type"]

    def test_health_contains_version(self):
        data = client.get("/health").json()
        assert "version" in data

    def test_health_contains_phase(self):
        data = client.get("/health").json()
        assert "phase" in data
