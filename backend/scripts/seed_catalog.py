from app.database.base import Base
from app.database.session import SessionLocal, engine, is_sqlite
from app.services.seed import seed_catalog


def main() -> None:
    if is_sqlite:
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_catalog(db)
    print("Seeded VAEL Saree Atelier catalog and coupons.")


if __name__ == "__main__":
    main()
