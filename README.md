# ASU Study-Group Finder

## Project Overview

ASU Study-Group Finder is our CSE 412 Phase 03 project. It helps students find study sessions for their courses and organize their own study groups.

## Team Members

- **Manan Gulati** — Flask and database setup, student login and logout, integration, and final UI updates.
- **Japjot Singh** — Joining and leaving sessions and viewing joined sessions.
- **Ramneek Kaur** — Creating, editing, and cancelling study sessions.
- **Anushvi Arora** — Browsing and filtering sessions, showing availability, and listing enrolled courses.

## Features

- Sign in and out of a student account.
- Browse sessions by course and see participant counts and open places.
- View enrolled courses and joined sessions.
- Create a session for an enrolled course. Organizers can edit or cancel their own sessions.
- Join eligible sessions with room left or leave sessions you joined.

## Technologies Used

Python 3.13, Flask, PostgreSQL 18, HTML, CSS, and Jinja. The app uses Psycopg to connect to PostgreSQL, bcrypt to verify passwords, and python-dotenv to load local settings.

## Database

The six tables are `students` for accounts, `courses` for the course catalog, `locations` for meeting places, `enrollments` for student-course links, `study_sessions` for session details, and `participations` for session membership.

## Setup Instructions

Install Git, Python 3.13, PostgreSQL 18, and pgAdmin 4. Start PostgreSQL, then clone the project.

```sh
git clone https://github.com/mgulati3/ASU-Study-Group-Finder.git
cd ASU-Study-Group-Finder
```

Get `asu_study_group_finder_phase03.backup` from the team’s private share. In pgAdmin, create an empty database named `asu_study_group_finder_phase03`. Right-click it and choose **Restore**, select **Custom or tar** and the backup file, then enable **No owner** and **No privileges** in the restore options. Refresh **Schemas → public → Tables** after the restore and check that all six tables are present.

**macOS**

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -c 'import secrets; print(secrets.token_hex(32))'
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

In `.env`, paste the generated value into `FLASK_SECRET_KEY` and keep `PGDATABASE=asu_study_group_finder_phase03`. Set `PGHOST=127.0.0.1` for TCP, or keep `PGHOST=/tmp` on macOS if PostgreSQL uses that socket directory. Set `PGPORT` and `PGUSER` for your local server. If it requires a password, use your PostgreSQL password file or add `PGPASSWORD` to your private `.env`.

## Running the Application

On macOS, run `.venv/bin/python app.py`. In Windows PowerShell, run `.\.venv\Scripts\python.exe app.py`. Open [the login page](http://127.0.0.1:5000/login).

## Demo Accounts

Both synthetic accounts are included in the backup. Their shared demo password is `StudyDemo412!`.

| Student | Email |
|---|---|
| Avery Chen | `cse412.demo.student01@asu.edu` |
| Sam Rivera | `cse412.demo.student05@asu.edu` |

## Testing

All 18 manual checks and all six automated integration tests passed.

For automated tests, create a separate empty database named `asu_study_group_finder_phase03_test` and restore the same backup into it. The tests write temporary records, so point them at this database. The suite checks the connected database name before it writes.

**macOS**

```sh
PGDATABASE=asu_study_group_finder_phase03_test .venv/bin/python -m unittest discover -s tests -v
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install tzdata
$env:PGDATABASE = "asu_study_group_finder_phase03_test"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:PGDATABASE
```

The Windows test command installs time zone data used by the test suite.

## Screenshots

[All screenshots](screenshots/) · [Avery’s dashboard](screenshots/03_avery_dashboard.png) · [Course filter](screenshots/05_course_filter.png) · [Session created](screenshots/09_session_created.png)
