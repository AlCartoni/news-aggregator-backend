from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from app import models, schemas
from app.database import get_db
from app.services.scraper import coletar_todas_fontes, salvar_noticias_coletadas

router = APIRouter()

@router.get("/noticias", response_model=List[schemas.NoticiaResponse])
def listar_noticias(
    categoria: Optional[str] = None,
    busca: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Lista notícias com filtros de categoria, busca textual e paginação (skip/limit)."""
    query = db.query(models.Noticia)

    if categoria and categoria.lower() not in ["all", "todas"]:
        query = query.filter(models.Noticia.categoria.ilike(categoria))

    if busca:
        termo = f"%{busca}%"
        query = query.filter(
            models.Noticia.titulo.ilike(termo) |
            models.Noticia.resumo.ilike(termo)
        )

    return query.order_by(models.Noticia.criado_em.desc()).offset(skip).limit(limit).all()

@router.get("/noticias/{id}", response_model=schemas.NoticiaResponse)
def buscar_noticia(id: int, db: Session = Depends(get_db)):
    """Busca os detalhes de uma notícia específica pelo ID."""
    noticia = db.query(models.Noticia).filter(models.Noticia.id == id).first()
    if not noticia:
        raise HTTPException(status_code=404, detail="Notícia não encontrada")
    return noticia

@router.post("/noticias/coletar")
async def coletar_noticias(db: Session = Depends(get_db)):
    """Endpoint manual para coletar notícias das fontes RSS com inserção em lote veloz."""
    try:
        noticias = await coletar_todas_fontes()
        
        if not noticias:
            return {"mensagem": "Nenhuma notícia encontrada nas fontes RSS."}
        
        total_novas = salvar_noticias_coletadas(db, noticias)
        return {
            "mensagem": f"{total_novas} novas notícias coletadas e salvas com sucesso!" if total_novas > 0 else "Todas as notícias já estavam atualizadas no banco.",
            "novas": total_novas,
            "total_coletado": len(noticias)
        }
    except Exception as e:
        return {"mensagem": f"Erro ao coletar notícias: {str(e)}", "erro": True}