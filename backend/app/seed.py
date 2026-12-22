from app.db.session import SessionLocal
from app.models import User, Category, Product
from app.core.config import settings
from app.core.security import hash_password
def run():
    db = SessionLocal()
    try:
        admin = db.query(User).filter_by(email=settings.admin_email.lower()).first()
        if not admin:
            db.add(User(email=settings.admin_email.lower(), full_name="OKHRENI Admin", hashed_password=hash_password(settings.admin_password), role="admin"))
        category = db.query(Category).filter_by(slug="training-equipment").first()
        if not category:
            category = Category(name="Training Equipment", slug="training-equipment"); db.add(category); db.flush()
        samples = [
            ("Wooden Parallettes", "wooden-parallettes", "Stable wooden parallettes for push-ups, L-sits and balance training.", 3500, 12, "https://images.unsplash.com/photo-1599058917212-d750089bc07b?w=900"),
            ("Resistance Bands Set", "resistance-bands-set", "A versatile resistance band set for warm-ups and assisted progressions.", 1800, 25, "https://images.unsplash.com/photo-1598289431512-b97b0917affc?w=900"),
            ("Gymnastic Rings", "gymnastic-rings", "Adjustable rings for rows, dips and bodyweight strength training.", 4200, 8, "https://images.unsplash.com/photo-1598971639058-fab3c3109a00?w=900"),
            ("Pull-up Bar", "pull-up-bar", "Doorway pull-up bar for home training. Check fit before installation.", 2800, 10, "https://images.unsplash.com/photo-1599058917765-a780eda07a3e?w=900"),
        ]
        for name, slug, desc, price, stock, image in samples:
            if not db.query(Product).filter_by(slug=slug).first():
                db.add(Product(category_id=category.id, name=name, slug=slug, description=desc, price_npr=price, stock=stock, image_url=image))
        db.commit()
    finally: db.close()
if __name__ == "__main__": run()
