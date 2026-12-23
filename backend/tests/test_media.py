from io import BytesIO
from secrets import token_urlsafe
from unittest.mock import Mock

import pytest
from PIL import Image
from app.core.config import settings
from app.core.security import create_access_token
from app.models import User
from app.services import admin_access, media

UPLOAD = "/api/admin/media"
PRODUCTS = "/api/admin/products"


def sample(fmt="PNG"):
    out = BytesIO()
    Image.new("RGB", (16, 12), "red").save(out, fmt)
    return out.getvalue()


@pytest.fixture
def local(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "media_storage", "local")
    monkeypatch.setattr(settings, "media_directory", str(tmp_path / "photos"))
    return tmp_path / "photos"


@pytest.fixture
def admin(db, client):
    password = token_urlsafe(24)
    email = "photos@example.com"
    admin_access.provision(db, email, password)
    response = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def post(client, headers, data, mime="image/png"):
    return client.post(
        UPLOAD,
        content=data,
        headers={
            **headers,
            "Content-Type": mime,
            "Content-Disposition": 'attachment; filename="../../escape.png"',
        },
    )


def test_upload_requires_grant(client, db, local):
    assert post(client, {}, sample()).status_code == 401
    with db.begin():
        db.add(
            User(
                id=91,
                email="viewer@example.com",
                full_name="Viewer",
                hashed_password="disabled",
            )
        )
    customer = {"Authorization": "Bearer " + create_access_token("91")}
    assert post(client, customer, sample()).status_code == 403
    assert not local.exists()


def test_media_lifecycle(client, admin, local):
    urls = []
    for mime, fmt in media.FORMATS.items():
        result = post(client, admin, sample(fmt), mime)
        assert result.status_code == 201, result.text
        url = result.json()["image_url"]
        urls.append(url)
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/webp"
        assert response.headers["x-content-type-options"] == "nosniff"
        with Image.open(BytesIO(response.content)) as photo:
            assert photo.format == "WEBP" and photo.size == (16, 12)
            photo.load()
    assert len(set(urls)) == 3
    assert not (local.parent / "escape.png").exists()
    assert client.get("/media/%2e%2e%2fescape.png").status_code == 404
    assert client.get("/media/" + "0" * 32 + ".webp").status_code == 404
    assert client.get(PRODUCTS, headers=admin).json() == []
    for slug in ("first", "second"):
        product = client.post(
            PRODUCTS,
            headers=admin,
            json={"name": slug, "slug": slug, "price_npr": 1, "image_url": url},
        ).json()
        assert product["image_url"] == url
    path = PRODUCTS + "/" + str(product["id"])
    assert (
        client.patch(
            path + "?expected_revision=1", headers=admin, json={"image_url": urls[0]}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            path + "?expected_revision=1", headers=admin, json={"image_url": None}
        ).status_code
        == 409
    )
    assert client.get(url).status_code == 200
    client.post("/api/auth/logout", headers=admin)
    assert post(client, admin, sample()).status_code == 401


def test_bad_uploads(client, admin, local, monkeypatch):
    for mime, content, expected in [
        ("image/svg+xml", b"<svg/>", 415),
        ("image/gif", sample("GIF"), 415),
        ("image/png", sample("JPEG"), 422),
        ("image/webp", b"<svg/>", 422),
        ("image/jpeg", sample("JPEG")[:-20], 422),
        ("image/png", sample()[:41], 422),
        ("image/png", b"x" * (media.MAX_BYTES + 1), 413),
    ]:
        assert post(client, admin, content, mime).status_code == expected
    monkeypatch.setattr(media, "MAX_PIXELS", 100)
    assert post(client, admin, sample()).status_code == 422
    assert not local.exists()


def test_storage_fails_closed(client, admin, local, monkeypatch):
    local.write_text("not a directory")
    result = post(client, admin, sample())
    assert result.status_code == 503 and str(local) not in result.text
    local.unlink()
    monkeypatch.setattr(settings, "app_env", "production")
    assert post(client, admin, sample()).status_code == 503
    monkeypatch.setattr(settings, "media_storage", "s3")
    monkeypatch.setattr(settings, "media_bucket", "")
    assert post(client, admin, sample()).status_code == 503
    assert not local.exists()
    assert client.get(PRODUCTS, headers=admin).json() == []


def test_s3_adapter(monkeypatch):
    client = Mock()
    adapter = media.S3Storage(client, "test-bucket")
    monkeypatch.setattr(media, "storage", lambda: adapter)
    name = media.store_image(sample(), "image/png").split("/")[-1]
    args = client.put_object.call_args.kwargs
    assert args["Key"] == "products/" + name and args["IfNoneMatch"] == "*"
    assert args["ContentType"] == "image/webp"
    client.get_object.return_value = {"Body": BytesIO(args["Body"])}
    assert media.read_image(name) == args["Body"]
    client.get_object.assert_called_once_with(Bucket="test-bucket", Key=args["Key"])
