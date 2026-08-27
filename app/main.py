from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import noticias
from app.database import engine, Base
from app.config import Config

app = FastAPI(title="NewsAI API", version="1.1.0")

# Configuração de CORS
# IMPORTANTE: allow_credentials=True é incompatível com allow_origins=["*"]
# pelo padrão W3C CORS. Por isso usamos allow_credentials=False aqui.
origins = [o.strip() for o in Config.CORS_ORIGINS.split(",") if o.strip()]
if not origins:
    origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if "*" in origins else origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas da API
app.include_router(noticias.router, prefix="/api", tags=["noticias"])

@app.get("/")
def root():
    return {"message": "TechNews API online e operacional!", "status": "healthy"}

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    print("[STARTUP] Banco de dados inicializado com sucesso!")