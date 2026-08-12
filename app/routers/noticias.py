from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from app import models, schemas
from app.database import get_db
from app.services.scraper import coletar_todas_fontes

router = APIRouter()

@router.get("/noticias", response_model=List[schemas.NoticiaResponse])
def listar_noticias(
    categoria: Optional[str] = None,
    busca: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    query = db.query(models.Noticia)

    if categoria:
        query = query.filter(models.Noticia.categoria == categoria)

    if busca:
        query = query.filter(
            models.Noticia.titulo.contains(busca) |
            models.Noticia.resumo.contains(busca)
        )

    return query.order_by(models.Noticia.criado_em.desc()).limit(limit).all()

@router.get("/noticias/{id}", response_model=schemas.NoticiaResponse)
def buscar_noticia(id: int, db: Session = Depends(get_db)):
    noticia = db.query(models.Noticia).filter(models.Noticia.id == id).first()
    if not noticia:
        raise HTTPException(status_code=404, detail="Notícia não encontrada")
    return noticia

@router.post("/noticias/coletar")
async def coletar_noticias(db: Session = Depends(get_db)): # 👈 Adicione async aqui
    """Endpoint manual para coletar notícias das fontes RSS"""
    try:
        noticias = await coletar_todas_fontes() # 👈 Adicione await aqui!
        
        if not noticias:
            return {"mensagem": "Nenhuma notícia nova encontrada."}
        
        contador = 0
        for item in noticias:
            existe = db.query(models.Noticia).filter(
                models.Noticia.titulo == item["titulo"]
            ).first()
            
            if not existe:
                nova = models.Noticia(
                    titulo=item["titulo"],
                    resumo=item["resumo"],
                    categoria=item["categoria"],
                    fonte=item["fonte"],
                    link=item["link"],
                    imagem=item.get("imagem")
                )
                db.add(nova)
                contador += 1
        
        db.commit()
        return {"mensagem": f"{contador} notícias coletadas e salvas com sucesso!"}
    except Exception as e:
        return {"mensagem": f"Erro ao coletar notícias: {str(e)}"}