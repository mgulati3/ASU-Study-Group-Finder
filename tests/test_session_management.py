import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import psycopg

import app as application
from db import connect_db


class SessionManagementTests(unittest.TestCase):
    topic_prefix = "CODEX SESSION TEST"

    @classmethod
    def setUpClass(cls):
        application.app.config.update(TESTING=True)
        with connect_db() as connection:
            (database_name,) = connection.execute("SELECT current_database()").fetchone()
            if database_name != "asu_study_group_finder_phase03_test":
                raise RuntimeError("Session management tests require the separate Phase 03 test database.")
            cls.baseline_counts = tuple(
                connection.execute(f"SELECT COUNT(*) FROM public.{table}").fetchone()[0]
                for table in (
                    "students", "courses", "locations", "enrollments",
                    "study_sessions", "participations",
                )
            )
            cls.organizer_id, cls.course_id = connection.execute(
                """
                SELECT student_id, course_id FROM public.enrollments
                ORDER BY student_id, course_id LIMIT 1
                """
            ).fetchone()
            cls.location_id = connection.execute(
                "SELECT location_id FROM public.locations ORDER BY location_id LIMIT 1"
            ).fetchone()[0]
            cls.other_student_id = connection.execute(
                """
                SELECT student_id FROM public.enrollments
                WHERE course_id = %s AND student_id <> %s
                ORDER BY student_id LIMIT 1
                """,
                (cls.course_id, cls.organizer_id),
            ).fetchone()[0]
            cls.unenrolled_course_id = connection.execute(
                """
                SELECT course_id FROM public.courses
                WHERE course_id NOT IN (
                    SELECT course_id FROM public.enrollments WHERE student_id = %s
                )
                ORDER BY course_id LIMIT 1
                """,
                (cls.organizer_id,),
            ).fetchone()[0]

    def setUp(self):
        self.client = application.app.test_client()
        self.log_in_as(self.organizer_id)

    def tearDown(self):
        with connect_db(read_only=False) as connection:
            session_ids = connection.execute(
                "SELECT session_id FROM public.study_sessions WHERE topic LIKE %s",
                (self.topic_prefix + "%",),
            ).fetchall()
            for (session_id,) in session_ids:
                connection.execute(
                    "DELETE FROM public.participations WHERE session_id = %s", (session_id,)
                )
                connection.execute(
                    "DELETE FROM public.study_sessions WHERE session_id = %s", (session_id,)
                )

    @classmethod
    def tearDownClass(cls):
        with connect_db() as connection:
            counts = tuple(
                connection.execute(f"SELECT COUNT(*) FROM public.{table}").fetchone()[0]
                for table in (
                    "students", "courses", "locations", "enrollments",
                    "study_sessions", "participations",
                )
            )
        if counts != cls.baseline_counts:
            raise AssertionError(f"Database counts changed from {cls.baseline_counts} to {counts}")

    def log_in_as(self, student_id):
        with self.client.session_transaction() as flask_session:
            flask_session.clear()
            flask_session["student_id"] = student_id
            flask_session["_csrf_token"] = "test-token"

    def future_times(self):
        start = datetime.now(ZoneInfo("America/Phoenix")).replace(
            second=0, microsecond=0, tzinfo=None
        ) + timedelta(days=30)
        return start, start + timedelta(hours=1)

    def valid_form(self, topic=None):
        start, end = self.future_times()
        return {
            "csrf_token": "test-token",
            "course_id": str(self.course_id),
            "location_id": str(self.location_id),
            "topic": topic or self.topic_prefix,
            "description": "Temporary automated test data",
            "start_time": start.strftime("%Y-%m-%dT%H:%M"),
            "end_time": end.strftime("%Y-%m-%dT%H:%M"),
            "max_participants": "3",
        }

    def create_session(self, topic=None):
        form = self.valid_form(topic)
        response = self.client.post("/sessions/create", data=form)
        self.assertEqual(response.status_code, 302)
        with connect_db() as connection:
            return connection.execute(
                "SELECT session_id FROM public.study_sessions WHERE topic = %s",
                (form["topic"],),
            ).fetchone()[0]

    def test_login_protection_and_csrf(self):
        anonymous = application.app.test_client()
        self.assertEqual(anonymous.get("/sessions/create").status_code, 302)
        self.assertEqual(anonymous.get("/sessions/1/edit").status_code, 302)
        self.assertEqual(anonymous.get("/sessions/1/cancel").status_code, 302)
        self.assertEqual(self.client.post("/sessions/create", data={}).status_code, 400)
        bad_token = self.valid_form()
        bad_token["csrf_token"] = "wrong-token"
        self.assertEqual(self.client.post("/sessions/create", data=bad_token).status_code, 400)

    def test_create_edit_cancel_and_join_leave(self):
        topic = self.topic_prefix + " WORKFLOW"
        session_id = self.create_session(topic)
        with connect_db() as connection:
            created = connection.execute(
                """
                SELECT organizer_id, course_id, status FROM public.study_sessions
                WHERE session_id = %s
                """,
                (session_id,),
            ).fetchone()
            participants = connection.execute(
                "SELECT student_id FROM public.participations WHERE session_id = %s",
                (session_id,),
            ).fetchall()
        self.assertEqual(created, (self.organizer_id, self.course_id, "active"))
        self.assertEqual(participants, [(self.organizer_id,)])

        self.log_in_as(self.other_student_id)
        response = self.client.post(
            f"/sessions/{session_id}/join", data={"csrf_token": "test-token"}
        )
        self.assertEqual(response.status_code, 302)
        response = self.client.post(
            f"/sessions/{session_id}/leave", data={"csrf_token": "test-token"}
        )
        self.assertEqual(response.status_code, 302)

        self.log_in_as(self.organizer_id)
        edited_form = self.valid_form(self.topic_prefix + " UPDATED")
        edited_form.pop("course_id")
        edited_form["max_participants"] = "4"
        response = self.client.post(f"/sessions/{session_id}/edit", data=edited_form)
        self.assertEqual(response.status_code, 302)
        with connect_db() as connection:
            edited = connection.execute(
                "SELECT topic, max_participants, organizer_id, course_id FROM public.study_sessions WHERE session_id = %s",
                (session_id,),
            ).fetchone()
        self.assertEqual(edited, (self.topic_prefix + " UPDATED", 4, self.organizer_id, self.course_id))

        response = self.client.post(
            f"/sessions/{session_id}/cancel", data={"csrf_token": "test-token"}
        )
        self.assertEqual(response.status_code, 302)
        self.log_in_as(self.other_student_id)
        response = self.client.post(
            f"/sessions/{session_id}/join", data={"csrf_token": "test-token"},
            follow_redirects=True,
        )
        self.assertIn(b"Cancelled sessions cannot be joined", response.data)
        with connect_db() as connection:
            status = connection.execute(
                "SELECT status FROM public.study_sessions WHERE session_id = %s", (session_id,)
            ).fetchone()[0]
            count = connection.execute(
                "SELECT COUNT(*) FROM public.participations WHERE session_id = %s", (session_id,)
            ).fetchone()[0]
        self.assertEqual(status, "cancelled")
        self.assertEqual(count, 1)

    def test_authorization_missing_sessions_and_repeated_cancel(self):
        session_id = self.create_session(self.topic_prefix + " AUTH")
        self.log_in_as(self.other_student_id)
        self.assertEqual(self.client.get(f"/sessions/{session_id}/edit").status_code, 403)
        self.assertEqual(self.client.get(f"/sessions/{session_id}/cancel").status_code, 403)
        self.assertEqual(
            self.client.post(
                f"/sessions/{session_id}/cancel", data={"csrf_token": "test-token"}
            ).status_code,
            403,
        )
        self.log_in_as(self.organizer_id)
        self.assertEqual(self.client.get("/sessions/999999/edit").status_code, 404)
        self.assertEqual(self.client.get("/sessions/999999/cancel").status_code, 404)
        self.assertEqual(
            self.client.post("/sessions/999999/cancel", data={"csrf_token": "test-token"}).status_code,
            404,
        )
        self.client.post(f"/sessions/{session_id}/cancel", data={"csrf_token": "test-token"})
        response = self.client.post(
            f"/sessions/{session_id}/cancel",
            data={"csrf_token": "test-token"},
            follow_redirects=True,
        )
        self.assertIn(b"already cancelled", response.data)

    def test_create_validation(self):
        invalid = self.valid_form(self.topic_prefix + " INVALID")
        invalid.update({
            "course_id": "999999",
            "location_id": "999999",
            "topic": "   ",
            "start_time": "bad",
            "end_time": "bad",
            "max_participants": "0",
        })
        response = self.client.post("/sessions/create", data=invalid)
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose a course in which you are enrolled", response.data)
        self.assertIn(b"Choose a valid location", response.data)
        self.assertIn(b"Enter a topic", response.data)
        self.assertIn(b"Enter valid start and end times", response.data)
        self.assertIn(b"positive whole number", response.data)

        unenrolled = self.valid_form(self.topic_prefix + " UNENROLLED")
        unenrolled["course_id"] = str(self.unenrolled_course_id)
        self.assertEqual(self.client.post("/sessions/create", data=unenrolled).status_code, 400)

        past = self.valid_form(self.topic_prefix + " PAST")
        past["start_time"] = "2020-01-01T10:00"
        past["end_time"] = "2020-01-01T09:00"
        response = self.client.post("/sessions/create", data=past)
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"start time must be in the future", response.data)
        self.assertIn(b"end time must be after", response.data)

    def test_edit_capacity_and_database_failure(self):
        session_id = self.create_session(self.topic_prefix + " CAPACITY")
        with connect_db(read_only=False) as connection:
            connection.execute(
                """
                INSERT INTO public.participations (student_id, session_id, join_time)
                VALUES (%s, %s, CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix')
                """,
                (self.other_student_id, session_id),
            )
        edit_form = self.valid_form(self.topic_prefix + " CAPACITY")
        edit_form.pop("course_id")
        edit_form["max_participants"] = "1"
        response = self.client.post(f"/sessions/{session_id}/edit", data=edit_form)
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"current participant count (2)", response.data)

        with patch.object(application, "connect_db", side_effect=RuntimeError("test failure")):
            response = self.client.get("/sessions/create")
        self.assertEqual(response.status_code, 503)
        self.assertIn(application.DATABASE_UNAVAILABLE.encode(), response.data)

    def test_create_rolls_back_if_participation_insert_fails(self):
        topic = self.topic_prefix + " ROLLBACK"

        class FailingParticipationConnection:
            def __enter__(self):
                self.context = connect_db(read_only=False)
                self.connection = self.context.__enter__()
                return self

            def __exit__(self, exception_type, exception, traceback):
                return self.context.__exit__(exception_type, exception, traceback)

            def execute(self, query, parameters=None):
                if "INSERT INTO public.participations" in query:
                    raise psycopg.OperationalError("forced test failure")
                return self.connection.execute(query, parameters)

        with patch.object(application, "connect_db", return_value=FailingParticipationConnection()):
            response = self.client.post("/sessions/create", data=self.valid_form(topic))
        self.assertEqual(response.status_code, 503)
        with connect_db() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM public.study_sessions WHERE topic = %s", (topic,)
            ).fetchone()[0]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
