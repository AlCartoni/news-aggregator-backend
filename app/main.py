from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import noticias
from app.database import engine, Base

app = FastAPI(title="NewsAI API", version="1.0.0")

# 🔥 CORS CORRETO - COM TODAS AS PORTAS E VERCEL
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # O asterisco libera geral!
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas
app.include_router(noticias.router, prefix="/api", tags=["noticias"])

@app.get("/")
def root():
    return {"message": "NewsAI API rodando!", "status": "online"}

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    print("✅ Banco de dados criado/verificado")