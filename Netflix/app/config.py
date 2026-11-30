from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/netflix_db"
    SECRET_KEY: str = "super-secret-internship-key-2026"
    CSV_PATH: str = "data/netflix.csv"

    class Config:
        env_file = ".env"


settings = Settings()