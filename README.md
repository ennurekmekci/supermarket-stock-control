# Supermarket Stock Control System

CSE305 Software Engineering — Agile team project.

## Team

- Seda Sarıcalı
- Ennur Ekmekçi
- Berra Naz Uğuz

## Current Status

The initial project setup is complete:
- Django project and inventory application.
- Custom Employee model with employee number, full name, role,
  and active status.
- SQLite database configuration and initial migration.
- Employee administration through Django admin.

Sprint 1 business features and application-level authorization
are still under development.

## Requirements

- Python 3.13
- Git
- Access to this private GitHub repository

Package versions are recorded in requirements.txt.

## First-Time Setup — Windows PowerShell

Accept the repository invitation before cloning.
Run these commands one at a time from the folder where you want
to keep the project:

```powershell
git clone https://github.com/ennurekmekci/supermarket-stock-control.git
cd supermarket-stock-control
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

When creating the local administrator, provide a username,
employee number, full name, and a strong password.

Open http://127.0.0.1:8000/admin/ and sign in with the account
you created.

A superuser account provides technical administration access.
The Employee role defaults to Staff; it does not automatically
become Manager.

## Running an Existing Local Installation

From the project folder:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

## Local Data

Each developer uses a separate local SQLite database.
Database contents and passwords are not shared through Git.

The .venv directory, db.sqlite3, and local environment files
are excluded by .gitignore. Migration files are tracked.

## Development Settings

The current settings are for local development, with DEBUG
enabled and a development-only fallback secret key.
These settings are not a production deployment configuration.