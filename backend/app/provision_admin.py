"""Trusted operator command. Never accept a password in command arguments."""

import argparse
import sys
import warnings
from getpass import GetPassWarning, getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.services.admin_access import provision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rotate",
        action="store_true",
        help="Replace an existing active admin password and revoke its session",
    )
    args = parser.parse_args()
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal")
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            raise SystemExit("Configure the intended PostgreSQL database first")
        try:
            email = (
                TypeAdapter(EmailStr).validate_python(input("Admin email: ")).lower()
            )
        except ValidationError:
            raise SystemExit("Invalid email") from None
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            try:
                password = getpass("New password: ")
                if password != getpass("Repeat password: "):
                    raise SystemExit("Passwords do not match")
            except GetPassWarning:
                raise SystemExit("A terminal with hidden input is required") from None
        try:
            provision(db, email, password, rotate=args.rotate)
        except ValueError as error:
            raise SystemExit(str(error)) from None
        except SQLAlchemyError:
            raise SystemExit(
                "Provisioning failed. Check database access and migrations."
            ) from None
    print("Administrator provisioned.")


if __name__ == "__main__":
    main()
