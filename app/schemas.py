from pydantic import BaseModel
from datetime import datetime

class NoticiaBase(BaseModel):
    titulo: str
    resumo: str
    categoria: str
    fonte: str
    link: str | None = None
    imagem: str | None = None  # 👈 NOVO CAMPO

class NoticiaCreate(NoticiaBase):
    pass

class NoticiaResponse(NoticiaBase):
    id: int
    criado_em: datetime

    class Config:
        from_attributes = True