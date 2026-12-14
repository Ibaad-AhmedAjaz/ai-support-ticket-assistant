
import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.rag import initialize_vector_database
from app.security import rate_limiter
from app.session import SESSION_COOKIE_NAME


# Test fixtures

@pytest.fixture
def client(tmp_path, monkeypatch):

    test_database = tmp_path / "test_reviews.db"

    monkeypatch.setenv(
        "REVIEW_DB_PATH",
        str(test_database)
    )

    monkeypatch.setattr(
        "app.security.ANALYSIS_RATE_LIMIT", 5
    )

    monkeypatch.setattr(
        "app.security.DAILY_ANALYSIS_LIMIT", 100
    )

    monkeypatch.setattr(
        "app.security.REVIEW_RATE_LIMIT", 20
    )

    monkeypatch.setattr(
        "app.security.HISTORY_RATE_LIMIT", 30
    )

    monkeypatch.setattr(
        "app.middleware.MAX_REQUEST_SIZE", 65536
    )

    monkeypatch.setattr(
        "app.session.SESSION_COOKIE_SECURE", False
    )

    rate_limiter.reset()

    initialize_vector_database(testing=True)

    try:

        with TestClient(app) as test_client:
            yield test_client

    finally:

        rate_limiter.reset()


@pytest.fixture
def sample_ticket(client, monkeypatch):

    monkeypatch.setattr(
        "app.main.generate_answer",
        lambda ticket, context: "Test AI recommendation."
    )

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Employee benefit deduction is missing",
            "description": "The employee's benefit deduction is missing.",
            "priority": "High"
        }
    )

    assert response.status_code == 200

    return response.json()["ticket_id"]


# Original application tests

def test_home_endpoint(client):

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "AI-Powered Support Ticket Assistant" in response.text
    assert 'id="ticket-form"' in response.text
    assert 'id="review-form"' in response.text
    assert 'id="review-history"' in response.text
    assert "/static/style.css" in response.text
    assert "/static/script.js" in response.text


def test_api_home_endpoint(client):

    response = client.get("/api")

    assert response.status_code == 200

    assert response.json() == {
        "message": "AI Support Ticket Assistant is running!"
    }


def test_frontend_css(client):

    response = client.get("/static/style.css")

    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]
    assert ".app-header" in response.text
    assert ".primary-button" in response.text


def test_frontend_javascript(client):

    response = client.get("/static/script.js")

    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert "apiRequest" in response.text
    assert "/tickets/analyze" in response.text
    assert "loadReviewHistory" in response.text


def test_health_endpoint(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_analyze_ticket(client, monkeypatch):

    monkeypatch.setattr(
        "app.main.generate_answer",
        lambda ticket, context: "Test AI recommendation."
    )

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Employee benefit deduction is missing",
            "description": "The employee's benefit deduction is missing.",
            "priority": "High"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert "ticket_id" in result
    assert result["status"] == "pending_review"
    assert result["recommendation"] == "Test AI recommendation."
    assert len(result["retrieved_documents"]) > 0


def test_invalid_ticket_request(client):

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Employee benefit deduction is missing"
        }
    )

    assert response.status_code == 422


def test_approve_recommendation(client, sample_ticket):

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "approved",
            "reviewer_comment": "Recommendation verified."
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"


def test_reject_recommendation(client, sample_ticket):

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "rejected",
            "reviewer_comment": "Recommendation needs correction."
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


def test_edit_recommendation(client, sample_ticket):

    edited_text = "Updated recommendation after human review."

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "edited",
            "reviewer_comment": "Corrected the recommendation.",
            "edited_recommendation": edited_text
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "edited"

    reviews_response = client.get("/reviews")

    assert reviews_response.status_code == 200

    matching_review = next(
        review
        for review in reviews_response.json()["reviews"]
        if review["ticket_id"] == sample_ticket
    )

    assert matching_review["recommendation"] == edited_text
    assert matching_review["status"] == "edited"

    assert matching_review["reviewer_comment"] == (
        "Corrected the recommendation."
    )


def test_edit_without_recommendation(client, sample_ticket):

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "edited"
        }
    )

    assert response.status_code == 400


def test_review_nonexistent_ticket(client):

    response = client.post(
        "/reviews/nonexistent-ticket",
        json={
            "status": "approved"
        }
    )

    assert response.status_code == 404


def test_list_reviews_returns_named_fields(client, sample_ticket):

    response = client.get("/reviews")

    assert response.status_code == 200

    reviews = response.json()["reviews"]

    assert len(reviews) > 0

    review = next(
        item
        for item in reviews
        if item["ticket_id"] == sample_ticket
    )

    assert "recommendation" in review
    assert "status" in review
    assert "reviewer_comment" in review
    assert "updated_at" in review

    # Session credentials must not appear in API responses
    assert "session_id" not in review


def test_invalid_ticket_priority(client):

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Employee benefit deduction is missing",
            "description": "The employee's benefit deduction is missing.",
            "priority": "Super Urgent"
        }
    )

    assert response.status_code == 422


def test_empty_ticket_title(client):

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "   ",
            "description": "The employee's benefit deduction is missing.",
            "priority": "High"
        }
    )

    assert response.status_code == 422


def test_short_ticket_description(client):

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Missing deduction",
            "description": "Missing",
            "priority": "High"
        }
    )

    assert response.status_code == 422


def test_valid_ticket_with_default_priority(client, monkeypatch):

    monkeypatch.setattr(
        "app.main.generate_answer",
        lambda ticket, context: "Test AI recommendation."
    )

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Missing benefit deduction",
            "description": "The employee's benefit deduction is missing."
        }
    )

    assert response.status_code == 200


def test_ticket_analysis_hides_internal_errors(client, monkeypatch):

    def simulate_gemini_failure(ticket, context):

        raise RuntimeError(
            "Sensitive internal API error"
        )

    monkeypatch.setattr(
        "app.main.generate_answer",
        simulate_gemini_failure
    )

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Missing benefit deduction",
            "description": "The employee's benefit deduction is missing.",
            "priority": "High"
        }
    )

    assert response.status_code == 500

    assert response.json()["detail"] == (
        "Unable to analyze the ticket at this time. "
        "Please try again later."
    )

    assert "Sensitive internal API error" not in response.text


def test_reject_blank_reviewer_comment(client, sample_ticket):

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "approved",
            "reviewer_comment": "   "
        }
    )

    assert response.status_code == 422


def test_reject_blank_edited_recommendation(client, sample_ticket):

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "edited",
            "edited_recommendation": "          "
        }
    )

    assert response.status_code == 422


def test_reject_oversized_edited_recommendation(client, sample_ticket):

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "edited",
            "edited_recommendation": "A" * 5001
        }
    )

    assert response.status_code == 422


def test_unsupported_ticket_skips_gemini(client, monkeypatch):

    def unexpected_gemini_call(ticket, context):

        pytest.fail(
            "Gemini should not be called for unsupported tickets."
        )

    monkeypatch.setattr(
        "app.main.generate_answer",
        unexpected_gemini_call
    )

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Laptop not turning on",
            "description": "The laptop is not turning on after connecting the charger.",
            "priority": "High"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert "ticket_id" in result
    assert result["status"] == "pending_review"
    assert result["retrieved_documents"] == []

    assert (
        "The available knowledge base does not contain enough information"
        in result["recommendation"]
    )

    reviews_response = client.get("/reviews")

    assert reviews_response.status_code == 200

    saved_review = next(
        review
        for review in reviews_response.json()["reviews"]
        if review["ticket_id"] == result["ticket_id"]
    )

    assert saved_review["status"] == "pending"

    assert saved_review["recommendation"] == (
        result["recommendation"]
    )


# New security tests

def test_analysis_rate_limit(client, monkeypatch):

    monkeypatch.setattr(
        "app.security.ANALYSIS_RATE_LIMIT", 2
    )

    calls = []

    def mock_generate_answer(ticket, context):

        calls.append(ticket)

        return "Test AI recommendation."

    monkeypatch.setattr(
        "app.main.generate_answer",
        mock_generate_answer
    )

    ticket = {
        "title": "Missing payroll deduction",
        "description": "The employee's payroll deduction is missing.",
        "priority": "High"
    }

    for _ in range(2):

        response = client.post(
            "/tickets/analyze",
            json=ticket
        )

        assert response.status_code == 200

    response = client.post(
        "/tickets/analyze",
        json=ticket
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert len(calls) == 2


def test_global_analysis_limit(client, monkeypatch):

    monkeypatch.setattr(
        "app.security.ANALYSIS_RATE_LIMIT", 10
    )

    monkeypatch.setattr(
        "app.security.DAILY_ANALYSIS_LIMIT", 2
    )

    calls = []

    def mock_generate_answer(ticket, context):

        calls.append(ticket)

        return "Test AI recommendation."

    monkeypatch.setattr(
        "app.main.generate_answer",
        mock_generate_answer
    )

    ticket = {
        "title": "API request returning 401",
        "description": "The API request is returning an unauthorized error.",
        "priority": "High"
    }

    visitor_a = TestClient(
        app,
        client=("192.0.2.1", 50000)
    )

    visitor_b = TestClient(
        app,
        client=("192.0.2.2", 50000)
    )

    try:

        first_response = visitor_a.post(
            "/tickets/analyze",
            json=ticket
        )

        second_response = visitor_b.post(
            "/tickets/analyze",
            json=ticket
        )

        blocked_response = visitor_b.post(
            "/tickets/analyze",
            json=ticket
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 200
        assert blocked_response.status_code == 429
        assert len(calls) == 2

    finally:

        visitor_a.close()
        visitor_b.close()


def test_review_rate_limit(client, sample_ticket, monkeypatch):

    monkeypatch.setattr(
        "app.security.REVIEW_RATE_LIMIT", 2
    )

    for _ in range(2):

        response = client.post(
            f"/reviews/{sample_ticket}",
            json={
                "status": "approved"
            }
        )

        assert response.status_code == 200

    response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "rejected"
        }
    )

    assert response.status_code == 429

    reviews = client.get("/reviews").json()["reviews"]

    assert reviews[0]["status"] == "approved"


def test_history_rate_limit(client, monkeypatch):

    monkeypatch.setattr(
        "app.security.HISTORY_RATE_LIMIT", 2
    )

    for _ in range(2):

        response = client.get("/reviews")

        assert response.status_code == 200

    response = client.get("/reviews")

    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_oversized_request_body(client, monkeypatch):

    def unexpected_gemini_call(ticket, context):

        pytest.fail(
            "Oversized requests must not reach Gemini."
        )

    monkeypatch.setattr(
        "app.main.generate_answer",
        unexpected_gemini_call
    )

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Oversized request",
            "description": "A" * 70000,
            "priority": "High"
        }
    )

    assert response.status_code == 413

    assert response.json()["detail"] == (
        "Request body is too large."
    )


def test_oversized_streamed_request_body(client):

    def body_chunks():

        yield b"A" * 40000
        yield b"B" * 40000

    response = client.post(
        "/tickets/analyze",
        content=body_chunks(),
        headers={
            "Content-Type": "application/json"
        }
    )

    assert response.status_code == 413


def test_security_headers(client):

    response = client.get("/")

    assert response.status_code == 200

    assert response.headers["X-Content-Type-Options"] == (
        "nosniff"
    )

    assert response.headers["X-Frame-Options"] == (
        "DENY"
    )

    assert response.headers["Referrer-Policy"] == (
        "no-referrer"
    )

    assert response.headers["Permissions-Policy"] == (
        "camera=(), microphone=(), geolocation=()"
    )

    assert response.headers["Cache-Control"] == (
        "no-store"
    )


def test_security_headers_on_rejected_request(client):

    response = client.post(
        "/tickets/analyze",
        content=b"A" * 70000
    )

    assert response.status_code == 413

    assert response.headers["X-Content-Type-Options"] == (
        "nosniff"
    )

    assert response.headers["X-Frame-Options"] == (
        "DENY"
    )


def test_session_cookie_creation(client):

    response = client.get("/")

    assert response.status_code == 200

    session_id = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    assert session_id is not None
    assert len(session_id) == 43

    cookie_header = response.headers[
        "set-cookie"
    ].lower()

    assert "httponly" in cookie_header
    assert "samesite=lax" in cookie_header
    assert "max-age=604800" in cookie_header
    assert "path=/" in cookie_header


def test_session_cookie_persistence(client):

    client.get("/")

    original_session = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    assert original_session is not None

    for _ in range(3):

        response = client.get("/")

        assert response.status_code == 200

        assert client.cookies.get(
            SESSION_COOKIE_NAME
        ) == original_session

        assert "set-cookie" not in response.headers


def test_invalid_session_cookie_replaced(client):

    client.cookies.set(
        SESSION_COOKIE_NAME,
        "invalid-session"
    )

    response = client.get("/")

    assert response.status_code == 200

    assert "set-cookie" in response.headers

    new_session = response.cookies.get(
        SESSION_COOKIE_NAME
    )

    assert new_session is not None
    assert len(new_session) == 43
    assert new_session != "invalid-session"


def test_secure_cookie_configuration(client, monkeypatch):

    monkeypatch.setattr(
        "app.session.SESSION_COOKIE_SECURE", True
    )

    response = client.get("/")

    assert response.status_code == 200

    cookie_header = response.headers[
        "set-cookie"
    ].lower()

    assert "; secure" in cookie_header


def test_session_review_history_isolation(client, sample_ticket):

    original_session = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    owner_response = client.get("/reviews")

    assert owner_response.status_code == 200

    assert any(
        review["ticket_id"] == sample_ticket
        for review in owner_response.json()["reviews"]
    )

    other_visitor = TestClient(app)

    try:

        other_response = other_visitor.get("/reviews")

        assert other_response.status_code == 200

        assert other_response.json()["reviews"] == []

        assert other_visitor.cookies.get(
            SESSION_COOKIE_NAME
        ) != original_session

    finally:

        other_visitor.close()


def test_unauthorized_cross_session_review(client, sample_ticket):

    other_visitor = TestClient(app)

    try:

        other_visitor.get("/")

        response = other_visitor.post(
            f"/reviews/{sample_ticket}",
            json={
                "status": "rejected",
                "reviewer_comment": "Unauthorized modification."
            }
        )

        assert response.status_code == 404

    finally:

        other_visitor.close()

    owner_response = client.get("/reviews")

    assert owner_response.status_code == 200

    original_review = next(
        review
        for review in owner_response.json()["reviews"]
        if review["ticket_id"] == sample_ticket
    )

    assert original_review["status"] == "pending"
    assert original_review["reviewer_comment"] is None


def test_review_history_persists_after_refresh(client, sample_ticket):

    approval_response = client.post(
        f"/reviews/{sample_ticket}",
        json={
            "status": "approved",
            "reviewer_comment": "Session persistence verified."
        }
    )

    assert approval_response.status_code == 200

    client.get("/")

    response = client.get("/reviews")

    assert response.status_code == 200

    saved_review = next(
        review
        for review in response.json()["reviews"]
        if review["ticket_id"] == sample_ticket
    )

    assert saved_review["status"] == "approved"

    assert saved_review["reviewer_comment"] == (
        "Session persistence verified."
    )


def test_padded_short_title_rejected(client):

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "     A     ",
            "description": "The employee's payroll deduction is missing.",
            "priority": "High"
        }
    )

    assert response.status_code == 422


def test_padded_short_description_rejected(client):

    response = client.post(
        "/tickets/analyze",
        json={
            "title": "Missing payroll deduction",
            "description": "          Short          ",
            "priority": "High"
        }
    )

    assert response.status_code == 422
