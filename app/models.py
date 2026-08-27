from sqlalchemy import Column, Integer, String, Text, DateTime, func
from datetime import datetime
from app.database import Base

class Noticia(Base):
    __tablename__ = "noticias"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(500), nullable=False)
    resumo = Column(Text, nullable=True)
    categoria = Column(String(100), index=True, nullable=False, default="tecnologia")
    fonte = Column(String(200), nullable=False)
    link = Column(String(2048), unique=True, index=True, nullable=False)
    imagem = Column(String(2048), nullable=True)
    data_publicacao = Column(DateTime, nullable=True)
    criado_em = Column(DateTime, default=datetime.utcnow, server_default=func.now())