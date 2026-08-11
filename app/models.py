from sqlalchemy import Column, Integer, String, Text, DateTime
from datetime import datetime
from app.database import Base # ou de onde você importa o Base

class Noticia(Base):
    __tablename__ = "noticias"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String)
    resumo = Column(Text)
    categoria = Column(String, index=True)
    fonte = Column(String)
    link = Column(String, unique=True, index=True) 
    imagem = Column(String, nullable=True)
    data_publicacao = Column(DateTime)
    criado_em = Column(DateTime, default=datetime.utcnow)