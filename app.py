import os
import re
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or os.urandom(32)

# Use PostgreSQL when Render provides DATABASE_URL; otherwise store data in SQLite.
database_url = os.environ.get("DATABASE_URL")
if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql+psycopg://", 1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://", "postgresql+psycopg://", 1
        )
else:
    instance_directory = Path(app.instance_path)
    instance_directory.mkdir(parents=True, exist_ok=True)
    database_url = f"sqlite:///{instance_directory / 'students.db'}"

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class Student(db.Model):
    """A student record stored in the database."""

    id = db.Column(db.Integer, primary_key=True)
    register_number = db.Column(db.String(50), unique=True, nullable=False)
    student_name = db.Column(db.String(120), nullable=False)
    department = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False)


def valid_email(email):
    """Perform a simple format check; the form also uses the browser's email check."""
    return re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) is not None


@app.get("/")
def index():
    students = Student.query.order_by(Student.register_number).all()
    return render_template("index.html", students=students)


@app.post("/students")
def add_student():
    register_number = request.form.get("register_number", "").strip()
    student_name = request.form.get("student_name", "").strip()
    department = request.form.get("department", "").strip()
    email = request.form.get("email", "").strip()

    required_fields = {
        "Register number": register_number,
        "Student name": student_name,
        "Department": department,
        "Email address": email,
    }
    missing_fields = [label for label, value in required_fields.items() if not value]
    if missing_fields:
        flash(f"Please provide: {', '.join(missing_fields)}.", "error")
        return redirect(url_for("index"))

    if (
        len(register_number) > 50
        or len(student_name) > 120
        or len(department) > 120
        or len(email) > 254
    ):
        flash("One or more values exceed the allowed length.", "error")
        return redirect(url_for("index"))

    if not valid_email(email):
        flash("Enter a valid email address.", "error")
        return redirect(url_for("index"))

    if Student.query.filter_by(register_number=register_number).first():
        flash("That register number is already registered.", "error")
        return redirect(url_for("index"))

    student = Student(
        register_number=register_number,
        student_name=student_name,
        department=department,
        email=email,
    )
    db.session.add(student)

    try:
        db.session.commit()
    except IntegrityError:
        # The unique database constraint also protects against simultaneous requests.
        db.session.rollback()
        flash("That register number is already registered.", "error")
        return redirect(url_for("index"))

    flash("Student added successfully.", "success")
    return redirect(url_for("index"))


@app.get("/search")
def search_student():
    register_number = request.args.get("register_number", "").strip()
    student = None
    message = None

    if not register_number:
        message = "Enter a register number to search."
    else:
        student = Student.query.filter_by(register_number=register_number).first()
        if student is None:
            message = f"No student was found with register number {register_number}."

    students = Student.query.order_by(Student.register_number).all()
    return render_template(
        "index.html",
        students=students,
        search_performed=True,
        search_result=student,
        search_message=message,
        search_value=register_number,
    )


@app.post("/students/<int:student_id>/delete")
def delete_student(student_id):
    student = db.get_or_404(Student, student_id)
    db.session.delete(student)
    db.session.commit()
    flash(f"Student {student.register_number} was deleted.", "success")
    return redirect(url_for("index"))


# Create the table automatically for this small practical project.
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
