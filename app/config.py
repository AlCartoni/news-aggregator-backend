import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    raw_db_url = os.getenv("DATABASE_URL", "sqlite:///./news.db")
    # Compatibilidade com Railway / Heroku Postgres (que usam postgres://)
    if raw_db_url.startswith("postgres://"):
        raw_db_url = raw_db_url.replace("postgres://", "postgresql://", 1)
    
    DATABASE_URL = raw_db_url
    SECRET_KEY = os.getenv("SECRET_KEY", "supersecretkey")
    DEBUG = os.getenv("DEBUG", "True").lower() == "true"
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")