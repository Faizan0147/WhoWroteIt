"""Create an account of any role from the command line, e.g. the first Admin of a fresh install
(registration only creates Students, SR-02; afterwards admins manage accounts, SR-05).

    python -m scripts.create_user --role Admin --username admin --email admin@neduet.edu.pk
    docker compose exec api python -m scripts.create_user --role Instructor --username ... --email ...

The password is asked for twice and never echoed. For scripts, pipe it in with --password-stdin.
Run from Backend/.
"""
import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.security import hash_password
from app.database import SessionLocal
from app.models import User
from app.schemas.auth import RegisterRequest

ROLES = ("Admin", "Instructor", "Student")


def _password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Password: ")
    if first != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords do not match.")
    return first


def _validate(username: str, email: str, password: str) -> tuple[str, str]:
    """Same username, e-mail and password rules as registration. The institutional e-mail domain rule is
    not applied, so staff accounts may use any address."""
    try:
        RegisterRequest(username=username, email=email, password=password)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'value'}: {e['msg']}" for e in exc.errors())
        raise SystemExit(f"Invalid input: {problems}") from exc
    return username.strip(), email.strip().lower()


def create_user(username: str, email: str, password: str, role: str) -> int:
    username, email = _validate(username, email, password)
    with SessionLocal() as db:
        for column, value, label in ((User.username, username, "username"), (User.email, email, "e-mail")):
            if db.scalar(select(func.count()).select_from(User).where(func.lower(column) == value.lower())):
                raise SystemExit(f"That {label} is already registered.")
        user = User(username=username, email=email, password_hash=hash_password(password), role=role)
        db.add(user)
        db.commit()
        return user.user_id


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create a WhoWroteIt account of any role.")
    parser.add_argument("--role", required=True, choices=ROLES)
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password-stdin", action="store_true", help="read the password from standard input")
    args = parser.parse_args(argv)
    user_id = create_user(args.username, args.email, _password(args.password_stdin), args.role)
    print(f"Created {args.role} '{args.username.strip()}' (user_id {user_id}).")


if __name__ == "__main__":
    main()
