import pandas as pd
from sqlalchemy.orm import Session
from passlib.context import CryptContext

from app.config import settings
from app.database import engine, SessionLocal, Base
from app.models import NetflixShow, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def clean_and_prepare_dataframe(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    df["show_id"] = df["show_id"].astype(str).str.strip()
    df = df.drop_duplicates(subset=["show_id"]).copy()

    text_cols = [
        "type", "title", "director", "cast", "country",
        "date_added", "rating", "duration", "listed_in", "description"
    ]
    for col in text_cols:
        df[col] = df[col].fillna("Not Specified").astype(str).str.strip()

    df["release_year"] = pd.to_numeric(df["release_year"], errors="coerce").fillna(0).astype(int)
    return df


def seed_database():
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        demo_user = db.query(User).filter(User.username == "admin").first()
        if not demo_user:
            db.add(User(
                username="admin",
                hashed_password=pwd_context.hash("123456")
            ))
            db.commit()

        existing_count = db.query(NetflixShow).count()
        if existing_count > 0:
            print(f"[INFO] В базе уже есть {existing_count} записей.")
            return

        df = clean_and_prepare_dataframe(settings.CSV_PATH)
        print(f"[INFO] Загружаем {len(df)} записей из {settings.CSV_PATH}...")

        records = df[[
            "show_id", "type", "title", "director", "cast", "country",
            "date_added", "release_year", "rating", "duration", "listed_in", "description"
        ]].to_dict(orient="records")

        db.bulk_insert_mappings(NetflixShow, records)
        db.commit()
        print("[SUCCESS] Все записи Netflix успешно загружены в PostgreSQL!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()