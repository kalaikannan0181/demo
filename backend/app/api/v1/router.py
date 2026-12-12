from fastapi import APIRouter

from app.api.v1.endpoints import (
    account,
    admin,
    admin_ops,
    auth,
    cart,
    catalog,
    health,
    orders,
    payments,
    reviews,
    wishlist,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(catalog.router)
api_router.include_router(reviews.router)
api_router.include_router(cart.router)
api_router.include_router(wishlist.router)
api_router.include_router(orders.router)
api_router.include_router(payments.router)
api_router.include_router(auth.router)
api_router.include_router(account.router)
api_router.include_router(admin.router)
api_router.include_router(admin_ops.router)
api_router.include_router(admin_ops.homepage_public_router)
