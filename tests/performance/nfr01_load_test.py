"""NFR-01 performance check.

SRS test method: 100 requests for each screen with 100 concurrent users and
1,000 expense records per user. Success: at least 95% of requests finish within 2 s.

What this script does (nothing is simulated):
  1. creates a fresh SQLite database and seeds 100 users x 1,000 personal expenses,
     plus 20 groups (5 members, 30 shared bills each) and one budget per user;
  2. starts the real app under gunicorn (same command as the Dockerfile);
  3. logs in 100 users at the same time, then for each screen sends 100 requests
     at once (one per user, 100 threads) and measures the real response time.

Usage:  python tests/performance/nfr01_load_test.py [--workers 4] [--threads 2]
Needs:  pip install -r requirements-dev.txt
"""
import argparse
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal

import requests

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

USERS, EXPENSES_PER_USER, GROUP_SIZE, BILLS_PER_GROUP = 100, 1000, 5, 30
PASSWORD = "password123"
LIMIT_SECONDS, REQUIRED_RATIO = 2.0, 0.95


def seed(database_url):
    os.environ["DATABASE_URL"] = database_url
    from app import create_app
    from src.extensions import db
    from src.models.budget import Budget
    from src.models.category import Category
    from src.models.expense import Expense
    from src.models.expense_share import ExpenseShare
    from src.models.group import Group
    from src.models.group_membership import GroupMembership
    from src.models.shared_expense import SharedExpense
    from src.models.user import User

    random.seed(1)
    app = create_app()
    with app.app_context():
        category_ids = [c.category_id for c in Category.query.filter_by(isDefault=True).all()]
        users = []
        for number in range(USERS):
            user = User(full_name=f"Load User {number}", email=f"load{number}@example.com")
            user.set_password(PASSWORD)
            db.session.add(user)
            users.append(user)
        db.session.commit()
        ids = [u.user_id for u in users]

        today = date.today()
        rows = []
        for uid in ids:
            for n in range(EXPENSES_PER_USER):
                rows.append({
                    "user_id": uid, "category_id": random.choice(category_ids),
                    "description": f"expense {n}", "amount": Decimal(random.randint(5, 900)),
                    "expense_date": today - timedelta(days=random.randint(0, 180)),
                })
        db.session.bulk_insert_mappings(Expense, rows)
        for uid in ids:
            db.session.add(Budget(user_id=uid, category_id=category_ids[0],
                                  budget_amount=Decimal("5000"), month=today.month, year=today.year))
        db.session.commit()

        group_ids = []
        for start in range(0, USERS, GROUP_SIZE):
            members = ids[start:start + GROUP_SIZE]
            group = Group(group_name=f"Load group {start // GROUP_SIZE}", owner_id=members[0])
            db.session.add(group)
            db.session.flush()
            for uid in members:
                db.session.add(GroupMembership(group_id=group.group_id, user_id=uid, role="Member"))
            for n in range(BILLS_PER_GROUP):
                bill = SharedExpense(group_id=group.group_id, paid_by_user_id=random.choice(members),
                                     description=f"bill {n}", total_amount=Decimal("100.00"),
                                     expense_date=today, split_type="Equal")
                db.session.add(bill)
                db.session.flush()
                for uid in members:
                    db.session.add(ExpenseShare(shared_expense_id=bill.shared_expense_id, user_id=uid,
                                                share_amount=Decimal("20.00")))
            group_ids.append(group.group_id)
        db.session.commit()
        return {uid: group_ids[index // GROUP_SIZE] for index, uid in enumerate(ids)}


def wait_for(url, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if requests.get(url, timeout=2).status_code == 200:
                return
        except requests.RequestException:
            time.sleep(0.3)
    raise RuntimeError("server did not start")


def timed_get(session, url):
    start = time.perf_counter()
    response = session.get(url, timeout=60)
    return response.status_code, time.perf_counter() - start


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "performance", "nfr01_results.json"))
    args = parser.parse_args()

    workdir = tempfile.mkdtemp(prefix="nfr01_")
    database_url = f"sqlite:///{os.path.join(workdir, 'load.db')}"
    print("Seeding database (100 users x 1000 expenses)...", flush=True)
    group_of_user = seed(database_url)
    user_ids = sorted(group_of_user)

    env = dict(os.environ, DATABASE_URL=database_url, SECRET_KEY="load-test-secret")
    server = subprocess.Popen(
        [sys.executable, "-m", "gunicorn", "--preload", "-w", str(args.workers), "--threads", str(args.threads),
         "-b", f"127.0.0.1:{args.port}", "--log-level", "warning", "app:create_app()"],
        cwd=ROOT, env=env)
    base = f"http://127.0.0.1:{args.port}"
    try:
        wait_for(base + "/health")
        sessions = [requests.Session() for _ in range(USERS)]
        for session in sessions:
            # one new connection per request: gunicorn closes idle keep-alive
            # connections after 2 s, and re-using a closed one gives false errors
            session.headers["Connection"] = "close"

        def login(index):
            sessions[index].post(f"{base}/auth/login", data={
                "email": f"load{index}@example.com", "password": PASSWORD}, allow_redirects=False)
        with ThreadPoolExecutor(USERS) as pool:
            list(pool.map(login, range(USERS)))

        screens = {
            "Personal expenses (1,000 rows)": lambda i: "/expenses/",
            "Expense history": lambda i: "/history/",
            "Analytics dashboard": lambda i: "/analytics/",
            "Budgets": lambda i: "/budgets/",
            "Groups list": lambda i: "/groups/",
            "Group detail (balances)": lambda i: f"/groups/{group_of_user[user_ids[i]]}",
        }
        results = {}
        for name, path_for in screens.items():
            with ThreadPoolExecutor(USERS) as pool:
                outcomes = list(pool.map(lambda i: timed_get(sessions[i], base + path_for(i)), range(USERS)))
            times = sorted(t for _, t in outcomes)
            ok_status = sum(1 for status, _ in outcomes if status == 200)
            within = sum(1 for status, t in outcomes if status == 200 and t <= LIMIT_SECONDS)
            results[name] = {
                "requests": len(outcomes), "http_200": ok_status,
                "within_2s": within, "percent_within_2s": within / len(outcomes) * 100,
                "median_s": round(statistics.median(times), 3),
                "p95_s": round(times[int(len(times) * 0.95) - 1], 3),
                "max_s": round(times[-1], 3),
                "passed": within / len(outcomes) >= REQUIRED_RATIO,
            }
            print(f"{name:34s} 200s={ok_status:3d}/100  <=2s={within:3d}%  "
                  f"median={results[name]['median_s']}s p95={results[name]['p95_s']}s "
                  f"max={results[name]['max_s']}s  {'PASS' if results[name]['passed'] else 'FAIL'}", flush=True)

        report = {
            "environment": {"cpus": os.cpu_count(), "python": platform.python_version(),
                            "os": platform.platform(), "gunicorn_workers": args.workers,
                            "gunicorn_threads": args.threads,
                            "note": "client and server ran on the same machine"},
            "dataset": {"users": USERS, "expenses_per_user": EXPENSES_PER_USER},
            "results": results,
        }
        with open(args.out, "w") as handle:
            json.dump(report, handle, indent=2)
        print("Saved", args.out)
        return 0 if all(r["passed"] for r in results.values()) else 1
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    sys.exit(main())
