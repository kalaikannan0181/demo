"""Controlled staging load test script for VAEL using Locust (10, 50, 100 concurrent users)."""
from locust import HttpUser, between, task


class VaelShopper(HttpUser):
    wait_time = between(0.5, 2.0)

    @task(4)
    def browse_products(self) -> None:
        self.client.get("/api/v1/products?page=1&page_size=24", name="GET /products")

    @task(2)
    def browse_categories(self) -> None:
        self.client.get("/api/v1/categories", name="GET /categories")

    @task(2)
    def view_product_detail(self) -> None:
        self.client.get("/api/v1/products/paithani-saffron-magenta", name="GET /products/{slug}")

    @task(1)
    def health_ready(self) -> None:
        self.client.get("/api/v1/health/ready", name="GET /health/ready")
