"""Explicit, category-only initialization. Run with python -m app.seed_categories."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.product import Category

CANONICAL_CATEGORIES = (
    ("Pull-up Equipment", "pull-up-equipment"),
    ("Parallettes", "parallettes"),
    ("Dip Equipment", "dip-equipment"),
    ("Resistance Training", "resistance-training"),
    ("Gymnastics Equipment", "gymnastics-equipment"),
    ("Accessories", "accessories"),
)


class CategoryConflict(ValueError):
    pass


def initialize_categories(db: Session) -> int:
    """Use a fresh session and commit all missing pairs together."""
    with db.begin():
        if db.get_bind().dialect.name == "postgresql":
            # Serialize category writers during the check and insert, without blocking reads.
            db.execute(text("LOCK TABLE categories IN SHARE ROW EXCLUSIVE MODE"))
        existing = db.scalars(select(Category)).all()
        missing = []
        for name, slug in CANONICAL_CATEGORIES:
            for row in existing:
                if (row.name, row.slug) == (name, slug):
                    break
                if row.name == name or row.slug == slug:
                    raise CategoryConflict(
                        f"Category conflict at ID {row.id}: found {row.name!r} / {row.slug!r}, "
                        f"expected {name!r} / {slug!r}. Review the existing record and its "
                        "product assignments before retrying. No changes applied."
                    )
            else:
                missing.append(Category(name=name, slug=slug))
        db.add_all(missing)
    return len(missing)


def main():
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            raise SystemExit(
                "Set DATABASE_URL to the intended PostgreSQL database first."
            )
        try:
            created = initialize_categories(db)
        except CategoryConflict as error:
            raise SystemExit(str(error)) from None
    print(f"Canonical categories ready. Created {created}.")


if __name__ == "__main__":
    main()
