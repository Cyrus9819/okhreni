from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.product import Product, Category
from app.schemas.product import ProductOut, CategoryOut
router = APIRouter(tags=["catalog"])
@router.get("/products", response_model=list[ProductOut])
def products(q: str | None = None, category: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Product).filter(Product.is_active.is_(True))
    if q: query = query.filter(Product.name.ilike(f"%{q}%"))
    if category: query = query.join(Category).filter(Category.slug == category)
    return query.order_by(Product.created_at.desc()).all()
@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)): return db.query(Category).order_by(Category.name).all()
@router.get("/products/{product_id}", response_model=ProductOut)
def product_detail(product_id: int, db: Session = Depends(get_db)):
    from fastapi import HTTPException
    product = db.get(Product, product_id)
    if not product or not product.is_active: raise HTTPException(404, "Product not found")
    return product
