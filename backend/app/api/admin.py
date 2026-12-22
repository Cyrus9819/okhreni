from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.api.deps import admin_user
from app.models.user import User
from app.models.product import Product
from app.schemas.product import ProductIn, ProductOut
router = APIRouter(prefix="/admin", tags=["administration"])
@router.post("/products", response_model=ProductOut, status_code=201)
def add_product(data: ProductIn, _: User = Depends(admin_user), db: Session = Depends(get_db)):
    if db.query(Product).filter_by(slug=data.slug).first(): raise HTTPException(409, "Slug already exists")
    product = Product(**data.model_dump()); db.add(product); db.commit(); db.refresh(product); return product
@router.put("/products/{product_id}", response_model=ProductOut)
def edit_product(product_id: int, data: ProductIn, _: User = Depends(admin_user), db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product: raise HTTPException(404, "Product not found")
    for key, value in data.model_dump().items(): setattr(product, key, value)
    db.commit(); db.refresh(product); return product
@router.delete("/products/{product_id}")
def archive_product(product_id: int, _: User = Depends(admin_user), db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product: raise HTTPException(404, "Product not found")
    product.is_active = False; db.commit(); return {"message": "Product archived"}
