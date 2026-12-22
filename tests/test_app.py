import os
import tempfile
from pathlib import Path

import pytest


# Set this before importing the application so its startup table creation cannot
# connect to the local development database or a production database.
_TEST_DIRECTORY = tempfile.TemporaryDirectory(prefix="cp3056-pytest-")
_TEST_DATABASE = Path(_TEST_DIRECTORY.name) / "test.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DATABASE}"

from app import Student, app, db


@pytest.fixture
def client():
    """Provide a fresh database schema and Flask test client for each test."""
    app.config.update(TESTING=True)
    with app.app_context():
        db.drop_all()
        db.create_all()

    yield app.test_client()

    with app.app_context():
        db.session.remove()
        db.drop_all()


def student_form(**overrides):
    """Return valid form data, with optional changes for a test case."""
    data = {
        "register_number": "000123",
        "student_name": "Asha Raman",
        "department": "Computer Science",
        "email": "asha@example.edu",
    }
    data.update(overrides)
    return data


def add_student(client, **overrides):
    return client.post(
        "/students",
        data=student_form(**overrides),
        follow_redirects=True,
    )


def test_homepage_loads(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Student Information Management" in response.data


def test_homepage_shows_empty_state(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"No student records yet" in response.data


def test_routes_reject_invalid_http_methods(client):
    assert client.post("/").status_code == 405
    assert client.get("/students").status_code == 405
    assert client.post("/search").status_code == 405


def test_add_student_saves_details_and_preserves_leading_zeroes(client):
    response = add_student(client)

    assert response.status_code == 200
    assert b"Student added successfully" in response.data
    assert b"000123" in response.data
    assert b"Asha Raman" in response.data
    assert b"Computer Science" in response.data
    assert b"asha@example.edu" in response.data

    with app.app_context():
        saved_student = Student.query.filter_by(register_number="000123").one()
        assert saved_student.student_name == "Asha Raman"
        assert saved_student.department == "Computer Science"
        assert saved_student.email == "asha@example.edu"


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("register_number", "Register number"),
        ("student_name", "Student name"),
        ("department", "Department"),
        ("email", "Email address"),
    ],
)
def test_add_student_rejects_missing_required_fields(client, field, message):
    response = add_student(client, **{field: "   "})

    assert response.status_code == 200
    assert f"Please provide: {message}".encode() in response.data
    with app.app_context():
        assert Student.query.count() == 0


def test_add_student_rejects_invalid_email(client):
    response = add_student(client, email="not-an-email")

    assert b"Enter a valid email address" in response.data
    with app.app_context():
        assert Student.query.count() == 0


def test_add_student_rejects_duplicate_register_number(client):
    add_student(client)
    response = add_student(client, student_name="Another Student")

    assert b"already registered" in response.data
    with app.app_context():
        assert Student.query.count() == 1


def test_homepage_displays_all_students(client):
    add_student(client)
    add_student(
        client,
        register_number="000124",
        student_name="Ravi Kumar",
        department="Information Technology",
        email="ravi@example.edu",
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"000123" in response.data
    assert b"Asha Raman" in response.data
    assert b"asha@example.edu" in response.data
    assert b"000124" in response.data
    assert b"Ravi Kumar" in response.data
    assert b"Information Technology" in response.data


def test_search_displays_matching_student(client):
    add_student(client)

    response = client.get("/search?register_number=000123")

    assert response.status_code == 200
    assert b"Matching student" in response.data
    assert b"000123" in response.data
    assert b"Asha Raman" in response.data
    assert b"asha@example.edu" in response.data


def test_search_displays_message_for_nonexistent_register_number(client):
    response = client.get("/search?register_number=UNKNOWN")

    assert response.status_code == 200
    assert b"No student was found with register number UNKNOWN" in response.data


def test_search_handles_empty_input(client):
    response = client.get("/search?register_number=")

    assert response.status_code == 200
    assert b"Enter a register number to search" in response.data


def test_delete_removes_existing_student(client):
    add_student(client)
    with app.app_context():
        student_id = Student.query.filter_by(register_number="000123").one().id

    response = client.post(
        f"/students/{student_id}/delete",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Student 000123 was deleted" in response.data
    assert b"No student records yet" in response.data
    with app.app_context():
        assert db.session.get(Student, student_id) is None


def test_delete_route_rejects_get(client):
    response = client.get("/students/1/delete")

    assert response.status_code == 405


def test_delete_returns_not_found_for_nonexistent_student(client):
    response = client.post("/students/999/delete")

    assert response.status_code == 404
