import argparse
import os

from sqlalchemy import make_url, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.loopback import loopback_engine
from app.models import Category, Product


def run(*, confirm_demo=False):
    if settings.app_env != "development" or not confirm_demo:
        raise SystemExit("Demo seed requires development mode and --confirm-demo")
    try:
        url = make_url(settings.database_url)
        if (
            url.database != "okhreni_demo"
            or url.username != "okhreni_demo"
            or not url.password
            or not url.password.strip()
        ):
            raise SystemExit("Use the dedicated demo database, role and credentials")
        if url.port is None:
            url = url.set(port=5432)
        engine = loopback_engine(url, os.environ)
    except (ValueError, SQLAlchemyError):
        raise SystemExit("Unsafe demo database configuration") from None
    try:
        with Session(engine) as db, db.begin():
            identity = db.execute(
                text(
                    "SELECT current_database(), current_user, host(inet_client_addr()), "
                    "host(inet_server_addr()), inet_server_port()"
                )
            ).one()
            if tuple(identity) != (
                "okhreni_demo",
                "okhreni_demo",
                "127.0.0.1",
                "127.0.0.1",
                url.port,
            ):
                raise SystemExit("Unexpected demo database identity")
            _insert_demo(db)
    except SQLAlchemyError:
        raise SystemExit("Demo database operation failed") from None
    finally:
        engine.dispose()


def _insert_demo(db):
    category = db.query(Category).filter_by(slug="training-equipment").first()
    if not category:
        category = Category(name="Training Equipment", slug="training-equipment")
        db.add(category)
        db.flush()
    samples = [
        (
            "Wooden Parallettes",
            "wooden-parallettes",
            "Stable wooden parallettes for push-ups, L-sits and balance training.",
            3500,
            12,
            "https://images.unsplash.com/photo-1599058917212-d750089bc07b?w=900",
        ),
        (
            "Resistance Bands Set",
            "resistance-bands-set",
            "A versatile resistance band set for warm-ups and assisted progressions.",
            1800,
            25,
            "https://images.unsplash.com/photo-1598289431512-b97b0917affc?w=900",
        ),
        (
            "Gymnastic Rings",
            "gymnastic-rings",
            "Adjustable rings for rows, dips and bodyweight strength training.",
            4200,
            8,
            "https://images.unsplash.com/photo-1598971639058-fab3c3109a00?w=900",
        ),
        (
            "Pull-up Bar",
            "pull-up-bar",
            "Doorway pull-up bar for home training. Check fit before installation.",
            2800,
            10,
            "https://images.unsplash.com/photo-1599058917765-a780eda07a3e?w=900",
        ),
    ]
    for name, slug, desc, price, stock, image in samples:
        if not db.query(Product).filter_by(slug=slug).first():
            db.add(
                Product(
                    category_id=category.id,
                    name=name,
                    slug=slug,
                    description=desc,
                    price_npr=price,
                    stock=stock,
                    image_url=image,
                )
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-demo", action="store_true")
    run(confirm_demo=parser.parse_args().confirm_demo)
