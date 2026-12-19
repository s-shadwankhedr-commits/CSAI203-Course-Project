# Shared Expense & Budget Tracker

**CSAI 203 – Introduction to Software Engineering | Fall 2026**

## Team Members

| Name | ID |
|------|----|
| Pakinam Ahmed Khedr | 202505312 |
| Shadwan Ahmed Khedr | 202505347 |
| Lamar Adel | 202505209 |

## Description

A web application (Flask + SQLite, MVC) to track personal daily spending, split shared bills among roommates or
team members, set monthly category budgets with 80% / 100% alerts, and view spending analytics with CSV export.

Implemented features: FR-01 to FR-20 of the SRS (accounts and profile, personal expenses and categories, history
with filters, groups, equal/custom bill splitting, balances, settlements, budgets and alerts, analytics, CSV export).

## Project structure

```
app.py                     application factory (create_app) and entry point
src/
  models/                  Model: User, Category, Expense, Budget, Group, GroupMembership,
                           SharedExpense, ExpenseShare, Settlement
  controllers/             Controller: one Flask Blueprint per area (auth, user, expense, category,
                           budget, history, group, analytics)
  services/                business rules: split, balances, budget status, analytics
  views/                   View: Jinja2 templates        static/  CSS and JS
  utils/decorators.py      login_required
tests/unit/                42 pytest unit tests (FR-01..FR-20, NFR-02, NFR-04)
tests/performance/         NFR-01 load test       tests/nfr/   NFR-05 browser check + screenshots
tests/manual/              NFR-03 usability test sheet (to be filled by the team)
deployment/                deployment notes and demo-data seed script
docs/                      SRS, Design Document, Final Report, traceability matrix
Dockerfile, docker-compose.yml, .env.example, requirements*.txt, .github/workflows/ci.yml
```

## Run locally

Requires Python 3.13 (the version used for development and testing).

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                        # http://127.0.0.1:5000  (database file: instance/expenses.db)
```

Optional demo data (3 demo users, expenses, a budget and a group): `python deployment/seed_demo_data.py`
then log in as `demo.alice@example.com` / `demo12345`.

## Run with Docker

```bash
cp .env.example .env                 # then edit SECRET_KEY (see the comment inside the file)
docker compose up --build            # http://localhost:8000
# or without compose:
docker build -t expense-tracker .
docker run -p 8000:8000 -e SECRET_KEY=<long-random-string> -v expense_data:/data expense-tracker
```

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest                                          # 42 unit tests
python -m pytest --cov=src --cov=app --cov-report=term    # with coverage
python tests/performance/nfr01_load_test.py               # NFR-01 (about 30 s)
playwright install chromium && python tests/nfr/nfr05_browser_check.py   # NFR-05
```

GitHub Actions (`.github/workflows/ci.yml`) runs the unit tests and builds/starts the Docker image on every push
and pull request.

## Documents

All project documents are in the [docs](./docs/) folder: SRS, Design Document, Final Report and the
[traceability matrix](./docs/Traceability_Matrix.md). Deployment details: [deployment/DEPLOYMENT.md](./deployment/DEPLOYMENT.md).
