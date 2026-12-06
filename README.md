# ASU Study-Group Finder

A CSE 412 web application for ASU students to find and organize course study groups. The app uses Flask, PostgreSQL, HTML, and CSS.

The app supports student login, a protected dashboard, logout, joining and leaving sessions, and organizer session creation, editing, and cancellation. Browsing and filtering sessions and viewing courses and availability are under development.

## 1. Install the required software

Use Git, Python 3.13, PostgreSQL 18, and pgAdmin 4. Start PostgreSQL before restoring the database or running Flask.

## 2. Clone the repository

Clone the repository from GitHub.

```sh
git clone https://github.com/mgulati3/ASU-Study-Group-Finder.git
cd ASU-Study-Group-Finder
```

## 3. Restore the database in pgAdmin

Get `asu_study_group_finder_phase03.backup` from the team’s private share. The backup contains the complete Phase 03 database and the demo accounts.

1. Connect pgAdmin to your local PostgreSQL 18 server.
2. Under **Databases**, create an empty database named `asu_study_group_finder_phase03`.
3. Right-click that database and choose **Restore**. Select **Custom or tar** and choose the backup file.
4. In the restore options, enable **No owner** and **No privileges** (shown as **Owner** and **Privileges** under **Do not save** in some versions). Run the restore.
5. Refresh **Schemas → public → Tables** and confirm that six tables are present.

## 4. Create a virtual environment and install dependencies

Run the commands for your platform from the repository root.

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

Open `.env`. Set `FLASK_SECRET_KEY` to the generated value and keep `PGDATABASE=asu_study_group_finder_phase03`. Use `PGHOST=127.0.0.1` for a TCP connection on either platform, or keep `PGHOST=/tmp` for a macOS installation that uses that socket directory. Set `PGPORT` to your server’s port and add `PGUSER` with your local PostgreSQL role. If your server requires a password, configure your local PostgreSQL password file or add `PGPASSWORD` to your ignored `.env`. Keep `.env` private.

## 5. Start Flask and sign in

**macOS**

```sh
.venv/bin/python app.py
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe app.py
```

Open [the login page](http://127.0.0.1:5000/login). After signing in, the app opens the [dashboard](http://127.0.0.1:5000/dashboard).

| Synthetic account | Email | Demo password |
|---|---|---|
| Avery Chen | `cse412.demo.student01@asu.edu` | `StudyDemo412!` |
| Sam Rivera | `cse412.demo.student05@asu.edu` | `StudyDemo412!` |

The shared Phase 03 backup already includes both demo accounts. If you need to reinitialize them on your local Phase 03 database, run `setup_demo_accounts.py` with the virtual environment’s Python and enter the demo password at both prompts.
