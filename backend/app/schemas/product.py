from pydantic import BaseModel, Field
class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    model_config = {"from_attributes": True}
class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(min_length=2, max_length=180)
    description: str = ""
    price_npr: int = Field(gt=0)
    stock: int = Field(ge=0)
    category_id: int | None = None
    image_url: str | None = None
    is_active: bool = True
class ProductOut(ProductIn):
    id: int
    model_config = {"from_attributes": True}
