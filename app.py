import os
import secrets
from datetime import datetime
from functools import wraps

import bcrypt
import psycopg
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from db import connect_db

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ["FLASK_SECRET_KEY"],
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

INVALID_CREDENTIALS = "Incorrect email or password."
DATABASE_UNAVAILABLE = "Database connection unavailable. Please try again."
ARIZONA_NOW_SQL = "CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix'"
MAX_INTEGER = 2147483647


@app.template_global()
def csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


@app.before_request
def validate_csrf():
    if request.method == "POST":
        expected = session.get("_csrf_token")
        submitted = request.form.get("csrf_token", "")
        if not expected or not secrets.compare_digest(expected.encode(), submitted.encode()):
            abort(400, description="Invalid form token. Reload the page and try again.")


def login_required(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        if "student_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return protected_view


def session_form_values(study_session=None):
    if request.method == "POST":
        return {
            "course_id": request.form.get("course_id", ""),
            "location_id": request.form.get("location_id", ""),
            "topic": request.form.get("topic", ""),
            "description": request.form.get("description", ""),
            "start_time": request.form.get("start_time", ""),
            "end_time": request.form.get("end_time", ""),
            "max_participants": request.form.get("max_participants", ""),
        }
    if study_session is None:
        return {
            "course_id": "",
            "location_id": "",
            "topic": "",
            "description": "",
            "start_time": "",
            "end_time": "",
            "max_participants": "",
        }
    return {
        "course_id": str(study_session[1]),
        "location_id": str(study_session[2]),
        "topic": study_session[3],
        "description": study_session[4] or "",
        "start_time": study_session[5].strftime("%Y-%m-%dT%H:%M"),
        "end_time": study_session[6].strftime("%Y-%m-%dT%H:%M"),
        "max_participants": str(study_session[7]),
    }


def validate_session_form(connection, student_id, values, fixed_course_id=None, participant_count=1):
    topic = values["topic"].strip()
    description = values["description"].strip() or None
    errors = []

    try:
        location_id = int(values["location_id"])
    except (TypeError, ValueError):
        location_id = None
    if location_id is None or connection.execute(
        "SELECT 1 FROM public.locations WHERE location_id = %s", (location_id,)
    ).fetchone() is None:
        errors.append("Choose a valid location.")

    if fixed_course_id is None:
        try:
            course_id = int(values["course_id"])
        except (TypeError, ValueError):
            course_id = None
        if course_id is None or connection.execute(
            """
            SELECT 1 FROM public.enrollments
            WHERE student_id = %s AND course_id = %s
            """,
            (student_id, course_id),
        ).fetchone() is None:
            errors.append("Choose a course in which you are enrolled.")
    else:
        course_id = fixed_course_id

    if not topic:
        errors.append("Enter a topic.")

    try:
        start_time = datetime.fromisoformat(values["start_time"])
        end_time = datetime.fromisoformat(values["end_time"])
        if start_time.tzinfo is not None or end_time.tzinfo is not None:
            raise ValueError
    except (TypeError, ValueError):
        start_time = None
        end_time = None
        errors.append("Enter valid start and end times.")

    if start_time is not None and end_time is not None:
        (start_is_future,) = connection.execute(
            "SELECT %s > (clock_timestamp() AT TIME ZONE 'America/Phoenix')",
            (start_time,),
        ).fetchone()
        if not start_is_future:
            errors.append("The start time must be in the future.")
        if end_time <= start_time:
            errors.append("The end time must be after the start time.")

    try:
        max_participants = int(values["max_participants"])
    except (TypeError, ValueError):
        max_participants = None
    if max_participants is None or not 1 <= max_participants <= MAX_INTEGER:
        errors.append("Maximum participants must be a positive whole number.")
    elif max_participants < participant_count:
        errors.append(f"Maximum participants cannot be lower than the current participant count ({participant_count}).")

    return errors, {
        "course_id": course_id,
        "location_id": location_id,
        "topic": topic,
        "description": description,
        "start_time": start_time,
        "end_time": end_time,
        "max_participants": max_participants,
    }


def session_form_options(connection, student_id):
    courses = connection.execute(
        """
        SELECT c.course_id, c.course_code, c.course_title
        FROM public.courses AS c
        JOIN public.enrollments AS e ON e.course_id = c.course_id
        WHERE e.student_id = %s
        ORDER BY c.course_code
        """,
        (student_id,),
    ).fetchall()
    locations = connection.execute(
        "SELECT location_id, building, room FROM public.locations ORDER BY building, room"
    ).fetchall()
    return courses, locations


@app.get("/")
def home():
    return redirect(url_for("dashboard" if "student_id" in session else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if "student_id" in session:
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "").encode("utf-8")
    if not email or not 1 <= len(password) <= 72:
        return render_template("login.html", error=INVALID_CREDENTIALS, email=email), 401

    try:
        with connect_db() as connection:
            student = connection.execute(
                "SELECT student_id, password FROM public.students WHERE email = %s",
                (email,),
            ).fetchone()
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Student login database lookup failed.")
        return render_template("login.html", error=DATABASE_UNAVAILABLE, email=email), 503

    if student:
        student_id, password_hash = student
        try:
            valid_password = bcrypt.checkpw(password, password_hash.encode("utf-8"))
        except ValueError:
            valid_password = False
        if valid_password:
            session.clear()
            session["student_id"] = student_id
            return redirect(url_for("dashboard"))

    return render_template("login.html", error=INVALID_CREDENTIALS, email=email), 401


@app.get("/dashboard")
@login_required
def dashboard():
    student_id = session["student_id"]
    course_values = request.args.getlist("course")
    selected_course = None
    filter_error = None

    try:
        with connect_db() as connection:
            student = connection.execute(
                "SELECT name FROM public.students WHERE student_id = %s",
                (student_id,),
            ).fetchone()
            if student is None:
                session.clear()
                return redirect(url_for("login"))

            courses = connection.execute(
                """
                SELECT course_id, course_code, course_title
                FROM public.courses
                ORDER BY course_code
                """
            ).fetchall()
            course_ids = {str(course_id): course_id for course_id, _, _ in courses}
            if course_values and course_values != [""]:
                if len(course_values) == 1:
                    selected_course = course_ids.get(course_values[0])
                if selected_course is None:
                    filter_error = "Choose a valid course from the list. Showing all courses."

            enrolled_courses = connection.execute(
                """
                SELECT c.course_code, c.course_title
                FROM public.enrollments AS e
                JOIN public.courses AS c ON c.course_id = e.course_id
                WHERE e.student_id = %s
                ORDER BY c.course_code
                """,
                (student_id,),
            ).fetchall()
            sessions = connection.execute(
                f"""
                SELECT
                    ss.session_id,
                    c.course_code,
                    ss.topic,
                    organizer.name,
                    l.building,
                    l.room,
                    ss.start_time,
                    ss.end_time,
                    ss.max_participants,
                    COUNT(p.student_id) AS participant_count,
                    ss.status,
                    BOOL_OR(p.student_id = %s) AS has_joined,
                    ss.organizer_id = %s AS is_organizer,
                    EXISTS (
                        SELECT 1
                        FROM public.enrollments AS e
                        WHERE e.student_id = %s AND e.course_id = ss.course_id
                    ) AS is_enrolled,
                    ss.start_time <= {ARIZONA_NOW_SQL} AS has_started,
                    ss.course_id
                FROM public.study_sessions AS ss
                JOIN public.courses AS c ON c.course_id = ss.course_id
                JOIN public.students AS organizer ON organizer.student_id = ss.organizer_id
                JOIN public.locations AS l ON l.location_id = ss.location_id
                LEFT JOIN public.participations AS p ON p.session_id = ss.session_id
                GROUP BY ss.session_id, c.course_code, organizer.name, l.location_id
                HAVING %s::integer IS NULL OR ss.course_id = %s OR BOOL_OR(p.student_id = %s)
                ORDER BY ss.start_time, ss.session_id
                """,
                (student_id, student_id, student_id, selected_course, selected_course, student_id),
            ).fetchall()
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Dashboard lookup failed.")
        return render_template("dashboard.html", error=DATABASE_UNAVAILABLE), 503

    all_sessions = [
        row for row in sessions if selected_course is None or row[15] == selected_course
    ]
    return render_template(
        "dashboard.html",
        student_name=student[0],
        sessions=sessions,
        all_sessions=all_sessions,
        courses=courses,
        selected_course=selected_course,
        filter_error=filter_error,
        enrolled_courses=enrolled_courses,
    )


@app.route("/sessions/create", methods=["GET", "POST"])
@login_required
def create_session():
    student_id = session["student_id"]
    values = session_form_values()
    try:
        with connect_db(read_only=request.method == "GET") as connection:
            courses, locations = session_form_options(connection, student_id)
            if request.method == "GET":
                return render_template(
                    "session_form.html",
                    heading="Create study session",
                    submit_label="Create session",
                    values=values,
                    courses=courses,
                    locations=locations,
                )

            errors, cleaned = validate_session_form(connection, student_id, values)
            if errors:
                return render_template(
                    "session_form.html",
                    heading="Create study session",
                    submit_label="Create session",
                    values=values,
                    courses=courses,
                    locations=locations,
                    errors=errors,
                ), 400

            created = connection.execute(
                """
                INSERT INTO public.study_sessions (
                    course_id, organizer_id, location_id, topic, description,
                    start_time, end_time, max_participants, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'active')
                RETURNING session_id
                """,
                (
                    cleaned["course_id"], student_id, cleaned["location_id"], cleaned["topic"],
                    cleaned["description"], cleaned["start_time"], cleaned["end_time"],
                    cleaned["max_participants"],
                ),
            ).fetchone()
            connection.execute(
                """
                INSERT INTO public.participations (student_id, session_id, join_time)
                VALUES (%s, %s, CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix')
                """,
                (student_id, created[0]),
            )
        flash("Study session created.", "success")
        return redirect(url_for("dashboard"))
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Creating a study session failed.")
        return render_template(
            "session_form.html",
            heading="Create study session",
            submit_label="Create session",
            values=values,
            courses=[],
            locations=[],
            error=DATABASE_UNAVAILABLE,
        ), 503


@app.route("/sessions/<int:session_id>/edit", methods=["GET", "POST"])
@login_required
def edit_session(session_id):
    student_id = session["student_id"]
    try:
        with connect_db(read_only=request.method == "GET") as connection:
            query = """
                SELECT session_id, course_id, location_id, topic, description,
                       start_time, end_time, max_participants, status, organizer_id
                FROM public.study_sessions
                WHERE session_id = %s
            """
            if request.method == "POST":
                query += " FOR UPDATE"
            study_session = connection.execute(query, (session_id,)).fetchone()
            if study_session is None:
                abort(404, description="Study session not found.")
            if study_session[9] != student_id:
                abort(403, description="Only the organizer can edit this study session.")

            (has_started,) = connection.execute(
                "SELECT %s <= (clock_timestamp() AT TIME ZONE 'America/Phoenix')",
                (study_session[5],),
            ).fetchone()
            if study_session[8] != "active":
                abort(409, description="Cancelled study sessions cannot be edited.")
            if has_started:
                abort(409, description="Study sessions cannot be edited after they start.")

            courses, locations = session_form_options(connection, student_id)
            values = session_form_values(study_session)
            course = next(course for course in courses if course[0] == study_session[1])
            if request.method == "GET":
                return render_template(
                    "session_form.html",
                    heading="Edit study session",
                    submit_label="Save changes",
                    values=values,
                    courses=courses,
                    locations=locations,
                    fixed_course=course,
                    study_session=study_session,
                )

            (participant_count,) = connection.execute(
                "SELECT COUNT(*) FROM public.participations WHERE session_id = %s",
                (session_id,),
            ).fetchone()
            errors, cleaned = validate_session_form(
                connection, student_id, values, study_session[1], participant_count
            )
            if errors:
                return render_template(
                    "session_form.html",
                    heading="Edit study session",
                    submit_label="Save changes",
                    values=values,
                    courses=courses,
                    locations=locations,
                    fixed_course=course,
                    study_session=study_session,
                    errors=errors,
                ), 400

            connection.execute(
                """
                UPDATE public.study_sessions
                SET location_id = %s, topic = %s, description = %s,
                    start_time = %s, end_time = %s, max_participants = %s
                WHERE session_id = %s
                """,
                (
                    cleaned["location_id"], cleaned["topic"], cleaned["description"],
                    cleaned["start_time"], cleaned["end_time"], cleaned["max_participants"],
                    session_id,
                ),
            )
        flash("Study session updated.", "success")
        return redirect(url_for("dashboard"))
    except (psycopg.Error, RuntimeError, StopIteration):
        app.logger.warning("Editing study session %s failed.", session_id)
        return render_template("session_form.html", error=DATABASE_UNAVAILABLE), 503


@app.get("/sessions/<int:session_id>/cancel")
@login_required
def confirm_cancel_session(session_id):
    try:
        with connect_db() as connection:
            study_session = connection.execute(
                """
                SELECT ss.session_id, ss.topic, c.course_code, ss.start_time, ss.status, ss.organizer_id
                FROM public.study_sessions AS ss
                JOIN public.courses AS c ON c.course_id = ss.course_id
                WHERE ss.session_id = %s
                """,
                (session_id,),
            ).fetchone()
        if study_session is None:
            abort(404, description="Study session not found.")
        if study_session[5] != session["student_id"]:
            abort(403, description="Only the organizer can cancel this study session.")
        if study_session[4] == "cancelled":
            flash("This study session is already cancelled.", "error")
            return redirect(url_for("dashboard"))
        return render_template("cancel_session.html", study_session=study_session)
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Loading cancellation for study session %s failed.", session_id)
        return render_template("cancel_session.html", error=DATABASE_UNAVAILABLE), 503


@app.post("/sessions/<int:session_id>/cancel")
@login_required
def cancel_session(session_id):
    try:
        with connect_db(read_only=False) as connection:
            study_session = connection.execute(
                "SELECT organizer_id, status FROM public.study_sessions WHERE session_id = %s FOR UPDATE",
                (session_id,),
            ).fetchone()
            if study_session is None:
                abort(404, description="Study session not found.")
            if study_session[0] != session["student_id"]:
                abort(403, description="Only the organizer can cancel this study session.")
            if study_session[1] == "cancelled":
                flash("This study session is already cancelled.", "error")
            else:
                connection.execute(
                    "UPDATE public.study_sessions SET status = 'cancelled' WHERE session_id = %s",
                    (session_id,),
                )
                flash("Study session cancelled.", "success")
        return redirect(url_for("dashboard"))
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Cancelling study session %s failed.", session_id)
        flash(DATABASE_UNAVAILABLE, "error")
        return redirect(url_for("dashboard"))


@app.post("/sessions/<int:session_id>/join")
@login_required
def join_session(session_id):
    student_id = session["student_id"]
    try:
        with connect_db(read_only=False) as connection:
            study_session = connection.execute(
                """
                SELECT
                    ss.max_participants,
                    ss.status,
                    ss.start_time,
                    EXISTS (
                        SELECT 1 FROM public.enrollments AS e
                        WHERE e.student_id = %s AND e.course_id = ss.course_id
                    ) AS is_enrolled,
                    EXISTS (
                        SELECT 1 FROM public.participations AS p
                        WHERE p.student_id = %s AND p.session_id = ss.session_id
                    ) AS has_joined
                FROM public.study_sessions AS ss
                WHERE ss.session_id = %s
                FOR UPDATE
                """,
                (student_id, student_id, session_id),
            ).fetchone()

            if study_session is None:
                abort(404, description="Study session not found.")

            capacity, status, start_time, is_enrolled, has_joined = study_session
            # Check the wall clock after FOR UPDATE has finished waiting.
            (has_started,) = connection.execute(
                "SELECT %s <= (clock_timestamp() AT TIME ZONE 'America/Phoenix')",
                (start_time,),
            ).fetchone()
            if has_joined:
                flash("You have already joined this session.", "error")
            elif not is_enrolled:
                flash("You must be enrolled in this course to join its study session.", "error")
            elif status == "cancelled":
                flash("Cancelled sessions cannot be joined.", "error")
            elif has_started:
                flash("This session has already started and can no longer be joined.", "error")
            else:
                (participant_count,) = connection.execute(
                    "SELECT COUNT(*) FROM public.participations WHERE session_id = %s",
                    (session_id,),
                ).fetchone()
                if participant_count >= capacity:
                    flash("This study session is full.", "error")
                else:
                    connection.execute(
                        """
                        INSERT INTO public.participations (student_id, session_id, join_time)
                        VALUES (%s, %s, CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix')
                        """,
                        (student_id, session_id),
                    )
                    flash("You joined the study session.", "success")
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Joining study session %s failed.", session_id)
        flash(DATABASE_UNAVAILABLE, "error")

    return redirect(url_for("dashboard"))


@app.post("/sessions/<int:session_id>/leave")
@login_required
def leave_session(session_id):
    student_id = session["student_id"]
    try:
        with connect_db(read_only=False) as connection:
            study_session = connection.execute(
                "SELECT organizer_id FROM public.study_sessions WHERE session_id = %s FOR UPDATE",
                (session_id,),
            ).fetchone()
            if study_session is None:
                abort(404, description="Study session not found.")
            if study_session[0] == student_id:
                flash("The organizer cannot leave their own study session.", "error")
            else:
                removed = connection.execute(
                    """
                    DELETE FROM public.participations
                    WHERE student_id = %s AND session_id = %s
                    RETURNING student_id
                    """,
                    (student_id, session_id),
                ).fetchone()
                if removed is None:
                    flash("You have not joined this study session.", "error")
                else:
                    flash("You left the study session.", "success")
    except (psycopg.Error, RuntimeError):
        app.logger.warning("Leaving study session %s failed.", session_id)
        flash(DATABASE_UNAVAILABLE, "error")

    return redirect(url_for("dashboard"))


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.after_request
def disable_auth_page_caching(response):
    if request.endpoint in {
        "login", "dashboard", "logout", "join_session", "leave_session", "create_session",
        "edit_session", "confirm_cancel_session", "cancel_session",
    }:
        response.cache_control.no_store = True
    return response


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
