import hashlib
import hmac
import json
from uuid import UUID

from sqlalchemy import select

from app.core.config import settings
from app.models.commerce import Inventory, InventoryMovement
from app.models.identity import Role, User
from app.services.seed import seed_catalog

CUSTOMER = {
    "full_name": "Meera Iyer",
    "email": "meera@example.com",
    "phone": "+919876543211",
    "password": "SilkSaree2026",
    "confirm_password": "SilkSaree2026",
}


def csrf_headers(client) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("vael_csrf")}


def test_seeded_catalog_wishlist_cart_checkout_and_refund_flow(client, db) -> None:
    seed_catalog(db)

    categories = client.get("/api/v1/categories")
    assert categories.status_code == 200
    assert len(categories.json()) == 6

    collections = client.get("/api/v1/collections")
    assert collections.status_code == 200
    assert len(collections.json()) == 5

    featured = client.get("/api/v1/products/featured")
    assert featured.status_code == 200
    assert len(featured.json()["items"]) >= 1

    products = client.get("/api/v1/products?page_size=100")
    assert products.status_code == 200
    assert len(products.json()["items"]) == 38

    saree = client.get("/api/v1/products/paithani-saffron-magenta")
    assert saree.status_code == 200
    saree_data = saree.json()
    assert any(m["media_type"] == "video" for m in saree_data["images"])
    variant = saree_data["variants"][0]
    variant_id = variant["id"]

    # Guest adds item to cart
    cart_res = client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 1})
    assert cart_res.status_code == 200
    assert cart_res.json()["item_count"] == 1

    # Register customer and merge guest cart
    reg_res = client.post("/api/v1/auth/register", json=CUSTOMER)
    assert reg_res.status_code == 201
    merge_res = client.post("/api/v1/cart/merge", headers=csrf_headers(client), json={"items": []})
    assert merge_res.status_code == 200
    assert merge_res.json()["item_count"] == 1

    # DB Wishlist add & remove
    wl_add = client.post(
        "/api/v1/wishlist",
        headers=csrf_headers(client),
        json={"product_slug": "rose-coral-tissue-organza"},
    )
    assert wl_add.status_code == 200
    assert len(wl_add.json()["items"]) == 1
    wl_del = client.delete(
        "/api/v1/wishlist/rose-coral-tissue-organza",
        headers=csrf_headers(client),
    )
    assert wl_del.status_code == 200
    assert len(wl_del.json()["items"]) == 0

    # Coupon & PIN serviceability
    good_coupon = client.post(
        "/api/v1/coupons/validate", json={"code": "VAEL10", "subtotal": 32500}
    )
    assert good_coupon.status_code == 200
    assert float(good_coupon.json()["discount_amount"]) == 3250.0

    svc = client.post(
        "/api/v1/shipping/serviceability", json={"postal_code": "110003", "subtotal": 32500}
    )
    assert svc.status_code == 200
    assert svc.json()["serviceable"] is True

    # Idempotent checkout
    checkout_payload = {
        "shipping_address": {
            "full_name": "Meera Iyer",
            "phone": "+919876543211",
            "line1": "18 Lodhi Colony",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110003",
            "is_default": True,
        },
        "coupon_code": "VAEL10",
        "payment_method": "razorpay_test",
    }
    headers = {**csrf_headers(client), "Idempotency-Key": "test-order-key-1"}
    order_res = client.post("/api/v1/checkout", headers=headers, json=checkout_payload)
    assert order_res.status_code == 201
    order_number = order_res.json()["order_number"]

    # Duplicate idempotency key does not create second order
    dup_res = client.post("/api/v1/checkout", headers=headers, json=checkout_payload)
    assert dup_res.status_code == 201
    assert dup_res.json()["order_number"] == order_number

    # Create Razorpay gateway order & verify payment
    gw = client.post(
        "/api/v1/payments/razorpay/create-order",
        headers=csrf_headers(client),
        json={"order_number": order_number},
    )
    assert gw.status_code == 200
    assert gw.json()["razorpay_order_id"]

    inv_before = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(variant_id)))
    assert inv_before is not None
    assert inv_before.reserved_quantity == 1

    pay_res = client.post(
        f"/api/v1/orders/{order_number}/pay/verify",
        headers=csrf_headers(client),
        json={},
    )
    assert pay_res.status_code == 200
    assert pay_res.json()["payment_status"] == "paid"
    assert pay_res.json()["shipment"]["tracking_number"].startswith("VAELTRK")

    # Request refund
    refund_req = client.post(
        f"/api/v1/account/orders/{order_number}/refund-request",
        headers=csrf_headers(client),
        json={"reason": "Shade differs slightly from expectation"},
    )
    assert refund_req.status_code == 201
    assert refund_req.json()["status"] == "requested"

    # Verified purchase review
    review_res = client.post(
        "/api/v1/products/paithani-saffron-magenta/reviews",
        headers=csrf_headers(client),
        json={"rating": 5, "title": "Heirloom lustre", "body": "The zari border drapes beautifully."},
    )
    assert review_res.status_code == 201
    assert review_res.json()["is_verified_purchase"] is True


def test_admin_only_media_upload_update_delete_and_webhook_idempotency(client, db, tmp_path, monkeypatch) -> None:
    seed_catalog(db)
    monkeypatch.setattr(settings, "MEDIA_UPLOAD_DIR", str(tmp_path))

    # Ordinary customer cannot add, update, or delete media
    client.post("/api/v1/auth/register", json=CUSTOMER)
    product = client.get("/api/v1/products/rose-coral-tissue-organza").json()
    product_id = product["id"]

    cust_add = client.post(
        f"/api/v1/admin/products/{product_id}/media",
        headers=csrf_headers(client),
        json={"media_type": "video", "url": "/videos/organza-motion.mp4", "alt_text": "Unauth"},
    )
    assert cust_add.status_code == 403

    # Promote to admin
    user = db.scalar(select(User).where(User.email == CUSTOMER["email"]))
    admin_role = db.scalar(select(Role).where(Role.name == "admin"))
    assert user is not None and admin_role is not None
    user.roles.append(admin_role)
    db.commit()

    # Admin uploads a video file
    upload_res = client.post(
        f"/api/v1/admin/products/{product_id}/media/upload",
        headers=csrf_headers(client),
        files={"file": ("runway.mp4", b"\x00\x00\x00\x18ftypmp42", "video/mp4")},
        data={"alt_text": "Admin uploaded saree runway video", "position": "2"},
    )
    assert upload_res.status_code == 201
    media = upload_res.json()
    assert media["media_type"] == "video"
    assert media["url"].startswith("/uploads/")

    # Admin updates media
    patch_res = client.patch(
        f"/api/v1/admin/media/{media['id']}",
        headers=csrf_headers(client),
        json={"alt_text": "Updated saree video caption", "position": 3},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["alt_text"] == "Updated saree video caption"

    # Admin deletes media
    del_res = client.delete(f"/api/v1/admin/media/{media['id']}", headers=csrf_headers(client))
    assert del_res.status_code == 204

    # Admin updates price and adds/updates/deletes size variant
    price_res = client.put(
        f"/api/v1/admin/products/{product_id}",
        headers=csrf_headers(client),
        json={"selling_price": 18500, "original_price": 23900},
    )
    assert price_res.status_code == 200
    assert float(price_res.json()["selling_price"]) == 18500.0

    new_var = client.post(
        f"/api/v1/admin/products/{product_id}/variants",
        headers=csrf_headers(client),
        json={"sku": "VAEL-ROS-XL", "size": "Pre-Draped XL", "colour": "Rose Coral", "price_override": 20500, "quantity": 7},
    )
    assert new_var.status_code == 201
    new_var_id = new_var.json()["id"]

    upd_var = client.patch(
        f"/api/v1/admin/variants/{new_var_id}",
        headers=csrf_headers(client),
        json={"size": "Pre-Draped XL Custom", "price_override": 21200, "quantity": 12},
    )
    assert upd_var.status_code == 200
    assert upd_var.json()["size"] == "Pre-Draped XL Custom"
    assert upd_var.json()["available_quantity"] == 12

    del_var = client.delete(f"/api/v1/admin/variants/{new_var_id}", headers=csrf_headers(client))
    assert del_var.status_code == 204

    # Admin inventory update records movement
    variant_id = product["variants"][0]["id"]
    inv_res = client.patch(
        f"/api/v1/admin/inventory/{variant_id}",
        headers=csrf_headers(client),
        json={"quantity": 25, "reason": "restock"},
    )
    assert inv_res.status_code == 200
    movements = db.scalars(select(InventoryMovement)).all()
    assert len(movements) >= 1

    # Webhook signature & idempotency check
    monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "wh_test_secret")
    body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "ord_missing"}}}}).encode()
    sig = hmac.new(b"wh_test_secret", body, hashlib.sha256).hexdigest()

    wh1 = client.post(
        "/api/v1/payments/razorpay/webhook",
        content=body,
        headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": "evt_1001"},
    )
    assert wh1.status_code == 200
    assert wh1.json()["status"] == "processed"

    wh2 = client.post(
        "/api/v1/payments/razorpay/webhook",
        content=body,
        headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": "evt_1001"},
    )
    assert wh2.status_code == 200
    assert wh2.json()["status"] == "duplicate_ignored"

    # Audit logs recorded
    logs = client.get("/api/v1/admin/audit-logs")
    assert logs.status_code == 200
    assert len(logs.json()) >= 3


def test_checkout_preview_address_edit_razorpay_and_customer_order_history(client, db) -> None:
    seed_catalog(db)

    # Register customer
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meera Iyer",
            "email": "meera.iyer@example.com",
            "phone": "+919840099112",
            "password": "MeeraSilk2026!",
            "confirm_password": "MeeraSilk2026!",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["roles"] == ["customer"]

    # Add & edit delivery address (including line2 & landmark)
    add_addr = client.post(
        "/api/v1/account/addresses",
        headers=csrf_headers(client),
        json={
            "full_name": "Meera Iyer",
            "phone": "+919840099112",
            "line1": "18 Boat Club Road",
            "line2": "RA Puram",
            "landmark": "Near Adyar Park",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "postal_code": "600028",
            "is_default": True,
        },
    )
    assert add_addr.status_code == 201
    addr_id = add_addr.json()["id"]

    upd_addr = client.put(
        f"/api/v1/account/addresses/{addr_id}",
        headers=csrf_headers(client),
        json={
            "full_name": "Meera Iyer",
            "phone": "+919840099112",
            "line1": "24 Poes Garden",
            "line2": "Teynampet",
            "landmark": "Opposite Studio",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "postal_code": "600086",
            "is_default": True,
        },
    )
    assert upd_addr.status_code == 200
    assert upd_addr.json()["postal_code"] == "600086"

    # Add saree to bag & request backend checkout preview (subtotal, coupon, GST, shipping)
    saree = client.get("/api/v1/products/kanjeevaram-crimson-bridal").json()
    variant_id = saree["variants"][0]["id"]
    assert client.post(
        "/api/v1/cart/items",
        headers=csrf_headers(client),
        json={"variant_id": variant_id, "quantity": 1},
    ).status_code == 200

    preview = client.post(
        "/api/v1/checkout/preview",
        headers=csrf_headers(client),
        json={"coupon_code": "VAEL10"},
    )
    assert preview.status_code == 200
    pdata = preview.json()
    assert pdata["coupon_valid"] is True
    assert float(pdata["discount_total"]) > 0
    assert float(pdata["tax_total"]) > 0

    # Place order + create Razorpay gateway order + verify payment
    chk = client.post(
        "/api/v1/checkout",
        headers={**csrf_headers(client), "Idempotency-Key": "preview-rzp-test-1"},
        json={"address_id": addr_id, "coupon_code": "VAEL10", "payment_method": "razorpay_test"},
    )
    assert chk.status_code == 201
    ord_num = chk.json()["order_number"]

    rzp_create = client.post(
        "/api/v1/payments/razorpay/create-order",
        headers=csrf_headers(client),
        json={"order_number": ord_num},
    )
    assert rzp_create.status_code == 200
    rzp_id = rzp_create.json()["razorpay_order_id"]

    rzp_verify = client.post(
        f"/api/v1/payments/razorpay/verify?order_number={ord_num}",
        headers=csrf_headers(client),
        json={"provider_order_id": rzp_id, "provider_payment_id": "pay_meera_001"},
    )
    assert rzp_verify.status_code == 200
    assert rzp_verify.json()["status"] == "confirmed"
    assert rzp_verify.json()["payment_status"] == "paid"

    # Verify customer /account/orders includes shipping_address and item image
    my_orders = client.get("/api/v1/account/orders")
    assert my_orders.status_code == 200
    order_row = my_orders.json()[0]
    assert order_row["order_number"] == ord_num
    assert order_row["shipping_address"]["postal_code"] == "600086"
    assert order_row["items"][0]["image_url"]

