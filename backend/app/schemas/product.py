from datetime import datetime
from typing import Annotated, Literal
from unicodedata import category

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    model_config = ConfigDict(from_attributes=True)


class StoredProduct(BaseModel):
    """Database fields as stored, including recoverable legacy values."""

    id: int
    name: str
    slug: str
    description: str
    price_npr: int
    stock: int
    category_id: int | None
    image_url: str | None
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class AdminProduct(StoredProduct):
    publication_issues: list[str] = Field(default_factory=list)
    revision: int
    archived_at: datetime | str | None
    created_at: datetime | str


def visible_name(value: str) -> str:
    # Keep meaningful joiners and combining marks inside real text. A BOM is
    # never product content. Exclude blank fillers classified as letters/symbols.
    if (
        "\ufeff" in value
        or value != value.strip()
        or not any(
            category(c)[0] in "LNPS" and c not in "\u115f\u1160\u2800\u3164\uffa0"
            for c in value
        )
    ):
        raise ValueError("A visible product name is required")
    return value


Name = Annotated[
    str,
    StringConstraints(min_length=2, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$"),
    AfterValidator(visible_name),
]
Slug = Annotated[
    str,
    StringConstraints(
        min_length=2, max_length=180, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$"
    ),
]
PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Description = Annotated[str, StringConstraints(max_length=10000, pattern=r"^[^\x00]*$")]
Image = Annotated[
    str,
    StringConstraints(
        max_length=500,
        pattern=r"^/media/([a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.(jpg|jpeg|png|webp|avif)$",
    ),
]
Status = Literal["draft", "published", "archived"]


class ProductOut(StoredProduct):
    # Legacy associations and empty descriptions remain readable. Re-publication
    # requires the additional checks in the catalogue service.
    id: PositiveInt
    name: Name
    slug: Slug
    description: Description
    price_npr: PositiveInt
    stock: int = Field(ge=0, le=2147483647)
    category_id: PositiveInt | None
    image_url: Image | None


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Name
    slug: Slug
    price_npr: PositiveInt
    description: Description = ""
    category_id: PositiveInt | None = None
    image_url: Image | None = None


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Name | None = None
    slug: Slug | None = None
    price_npr: PositiveInt | None = None
    description: Description | None = None
    category_id: PositiveInt | None = None
    image_url: Image | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field")
        for field in self.model_fields_set - {"image_url", "category_id"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
