from pydantic import BaseModel, HttpUrl
from datetime import datetime
from typing import Optional

class NoticiaBase(BaseModel):
    titulo: str
    resumo: Optional[str] = None
    categoria: str
    fonte: str
    link: Optional[str] = None
    imagem: Optional[str] = None

class NoticiaCreate(NoticiaBase):
    pass

class NoticiaResponse(NoticiaBase):
    id: int
    data_publicacao: Optional[datetime] = None
    criado_em: datetime

    class Config:
        from_attributes = True