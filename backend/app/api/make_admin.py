"""Give or take the admin role (the user must have signed in once):

  python -m app.api.make_admin someone@example.com [--remove]
"""
import argparse

import psycopg

from app import config

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("email")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    role = "user" if a.remove else "admin"
    with psycopg.connect(config.DATABASE_URL) as conn:
        changed = conn.execute("UPDATE users SET role = %s WHERE email = %s", (role, a.email.strip().lower())).rowcount
    if not changed:
        raise SystemExit(f"{a.email}: no such user; sign in once first")
    print(f"{a.email}: role {role}")
