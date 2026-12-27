"""Regression tests for administrator authentication and public routes."""

import os


def test_admin_api_rejects_requests_without_token(api):
    client, _ = api

    saved_authorization = client.headers.pop(
        "Authorization", None
    )

    try:
        response = client.get("/api/leads/")
    finally:
        if saved_authorization:
            client.headers["Authorization"] = saved_authorization

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Administrator authentication required."
    )


def test_admin_login_returns_token_that_unlocks_admin_api(api):
    client, _ = api

    login_response = client.post(
        "/api/auth/login",
        json={
            "username": os.environ["ADMIN_USERNAME"],
            "password": os.environ["ADMIN_PASSWORD"],
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    assert login_response.json()["token_type"] == "bearer"

    response = client.get(
        "/api/leads/",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200


def test_admin_login_rejects_wrong_password(api):
    client, _ = api

    response = client.post(
        "/api/auth/login",
        json={
            "username": os.environ["ADMIN_USERNAME"],
            "password": "definitely-wrong-password",
        },
    )

    assert response.status_code == 401


def test_student_application_support_routes_remain_public(api):
    client, _ = api

    saved_authorization = client.headers.pop(
        "Authorization", None
    )

    try:
        health = client.get("/health")
        taxonomy = client.get("/api/matching/taxonomy")
    finally:
        if saved_authorization:
            client.headers["Authorization"] = saved_authorization

    assert health.status_code == 200
    assert taxonomy.status_code == 200
