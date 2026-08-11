import feedparser
import re
import asyncio
import httpx
from datetime import datetime
from typing import List, Dict
from sqlalchemy.orm import Session

# Importe o modelo de Notícia (ajuste o caminho se necessário)
from app.models import Noticia 

# ============================================================
# FONTES RSS - APENAS BRASILEIRAS (TECH E GAMES)
# ============================================================
FONTES = [
    # 🎮 GAMES (BRASIL)
    {"nome": "IGN Brasil", "url": "https://br.ign.com/feed", "categoria": "games"},
    {"nome": "The Enemy", "url": "https://www.theenemy.com.br/feed", "categoria": "games"},
    {"nome": "GameVicio", "url": "https://www.gamevicio.com.br/feed/", "categoria": "games"},
    {"nome": "Nintendo Blast", "url": "https://nintendoblast.com.br/feed/", "categoria": "games"},
    
    # 💻 TECNOLOGIA (BRASIL)
    {"nome": "Olhar Digital", "url": "https://olhardigital.com.br/feed/", "categoria": "tecnologia"},
    {"nome": "Canaltech", "url": "https://canaltech.com.br/feed/", "categoria": "tecnologia"},
    {"nome": "TecMundo", "url": "https://www.tecmundo.com.br/feed", "categoria": "tecnologia"},
    {"nome": "Showmetech", "url": "https://www.showmetech.com.br/feed/", "categoria": "tecnologia"},
    
    # 🖥️ HARDWARE (BRASIL)
    {"nome": "Hardware Red", "url": "https://www.hardware.com.br/feed/", "categoria": "hardware"},
    {"nome": "Adrenaline", "url": "https://www.adrenaline.com.br/feed/", "categoria": "hardware"},
    {"nome": "Clube do Hardware", "url": "https://www.clubedohardware.com.br/forums/feed/", "categoria": "hardware"},
    
    # 📱 SOFTWARE (BRASIL)
    {"nome": "Brasil Software", "url": "https://brasilsoftware.com/feed/", "categoria": "software"},
    {"nome": "iMasters", "url": "https://imasters.com.br/feed", "categoria": "software"},
    
    # 🚀 INOVAÇÃO (BRASIL)
    {"nome": "Inovação Tecnológica", "url": "https://www.inovacaotecnologica.com.br/feed/", "categoria": "inovacao"},
    {"nome": "StartSe", "url": "https://startse.com/feed", "categoria": "inovacao"}
]

# ============================================================
# FILTRO INTELIGENTE DE CATEGORIA
# ============================================================

PALAVRAS_CHAVE = {
    "games": ["jogo", "jogos", "game", "games", "gamer", "playstation", "xbox", "nintendo", "switch", "pc gamer", "steam", "epic games", "lançamento", "console", "playstation 5", "ps5", "xbox series", "gameplay", "rpg", "fps", "battle royale", "mmorpg", "moba", "indie"],
    "hardware": ["placa de vídeo", "gpu", "rtx", "gtx", "processador", "cpu", "ryzen", "intel", "core i", "amd", "memória ram", "ssd", "nvme", "placa-mãe", "fonte", "cooler", "water cooler", "gabinete", "monitor", "periférico", "mouse", "teclado", "headset"],
    "software": ["app", "aplicativo", "software", "programa", "sistema operacional", "windows", "linux", "macos", "ios", "android", "atualização", "versão", "beta", "download", "instalação", "bug", "patch", "segurança", "antivírus", "navegador", "browser"],
    "inovacao": ["inovação", "startup", "inteligência artificial", "ia", "machine learning", "robótica", "drones", "carro elétrico", "energia renovável", "biotecnologia", "blockchain", "metaverso", "realidade virtual", "realidade aumentada", "internet das coisas", "iot"]
}

def classificar_categoria(titulo: str, resumo: str) -> str:
    texto = (titulo + " " + resumo).lower()
    contagem = {categoria: 0 for categoria in PALAVRAS_CHAVE}
    
    for categoria, palavras in PALAVRAS_CHAVE.items():
        for palavra in palavras:
            if palavra in texto:
                contagem[categoria] += 1
                
    for categoria, count in contagem.items():
        if count >= 2:
            return categoria
            
    if max(contagem.values()) > 0:
        return max(contagem, key=contagem.get)
        
    return "tecnologia"

# ============================================================
# EXTRAIR IMAGEM E LIMPEZA
# ============================================================

def extrair_imagem(entry) -> str | None:
    if hasattr(entry, 'media_thumbnail') and entry.media_thumbnail:
        return entry.media_thumbnail[0]['url']
    if hasattr(entry, 'enclosures') and entry.enclosures:
        for enc in entry.enclosures:
            if enc.type and enc.type.startswith('image/'):
                return enc.href
    if hasattr(entry, 'summary'):
        img_match = re.search(r'<img[^>]+src="([^">]+)"', entry.summary)
        if img_match:
            return img_match.group(1)
    if hasattr(entry, 'content'):
        for content in entry.content:
            if content.type and content.type.startswith('text/html'):
                img_match = re.search(r'<img[^>]+src="([^">]+)"', content.value)
                if img_match:
                    return img_match.group(1)
    return None

def limpar_html(texto: str) -> str:
    if not texto: return "Sem resumo disponível."
    texto = re.sub(r'<[^>]+>', ' ', texto)
    texto = re.sub(r'\s+', ' ', texto)
    texto = texto.strip()
    texto = re.sub(r'(O post |Leia mais|Continue lendo|Ver mais|Leia a matéria completa).*?$', '', texto)
    return texto

def gerar_resumo(texto: str, max_caracteres: int = 280) -> str:
    if not texto or texto == "Sem resumo disponível.": return "Sem resumo disponível."
    if len(texto) > max_caracteres:
        corte = texto[:max_caracteres].rfind(' ')
        if corte > 0: return texto[:corte] + "..."
        return texto[:max_caracteres] + "..."
    return texto

# ============================================================
# COLETA ASSÍNCRONA (OTIMIZADA)
# ============================================================

async def coletar_rss(fonte: Dict, client: httpx.AsyncClient) -> List[Dict]:
    """Baixa e processa uma fonte RSS de forma assíncrona para não travar a aplicação."""
    try:
        # Baixa o feed via HTTPX com timeout de 10 segundos
        response = await client.get(fonte["url"], timeout=10.0)
        response.raise_for_status()
        
        # O feedparser processa o texto retornado
        feed = feedparser.parse(response.text)
        noticias = []
        
        for entry in feed.entries[:8]:
            raw_summary = entry.get("summary") or entry.get("description") or ""
            texto_limpo = limpar_html(raw_summary)
            resumo = gerar_resumo(texto_limpo, 280)
            
            if not resumo or resumo == "Sem resumo disponível.":
                resumo = f"Notícia sobre {entry.title[:100]}..."
                
            imagem = extrair_imagem(entry)
            categoria_corrigida = classificar_categoria(entry.title, resumo)
            
            noticias.append({
                "titulo": entry.title,
                "resumo": resumo,
                "link": entry.link,
                "fonte": fonte["nome"],
                "categoria": categoria_corrigida,
                "imagem": imagem,
                "data_publicacao": datetime.now() # Salvando como objeto datetime para o banco
            })
        return noticias
    except Exception as e:
        print(f"❌ Erro ao coletar {fonte['nome']}: {e}")
        return []

async def coletar_todas_fontes() -> List[Dict]:
    """Orquestra a coleta de todas as fontes simultaneamente."""
    todas = []
    print(f"🎮 Coletando notícias de {len(FONTES)} fontes BR em paralelo...")
    
    # Abre uma sessão HTTP assíncrona única para todas as requisições
    async with httpx.AsyncClient(follow_redirects=True) as client:
        # Cria as tarefas para rodarem ao mesmo tempo
        tarefas = [coletar_rss(fonte, client) for fonte in FONTES]
        
        # Aguarda todas terminarem
        resultados = await asyncio.gather(*tarefas, return_exceptions=True)
        
        for res in resultados:
            if isinstance(res, list):
                todas.extend(res)
                
    print(f"✅ Total coletado na web: {len(todas)} notícias")
    return todas

# ============================================================
# SALVAR NO BANCO DE DADOS (COM PROTEÇÃO DE DUPLICATAS)
# ============================================================

def salvar_noticias_coletadas(db: Session, noticias_coletadas: list[dict]) -> int:
    """Verifica duplicatas e salva apenas as notícias novas."""
    quantidade_novas = 0

    for dados in noticias_coletadas:
        # Verifica se o link já existe no banco
        existente = db.query(Noticia).filter(Noticia.link == dados["link"]).first()

        if not existente:
            nova_noticia = Noticia(
                titulo=dados.get("titulo"),
                resumo=dados.get("resumo"),
                categoria=dados.get("categoria"),
                fonte=dados.get("fonte"),
                link=dados.get("link"),
                imagem=dados.get("imagem"),
                data_publicacao=dados.get("data_publicacao")
            )
            db.add(nova_noticia)
            quantidade_novas += 1

    # Faz um único commit no final (muito mais performático)
    if quantidade_novas > 0:
        db.commit()

    return quantidade_novas

# ============================================================
# TESTE MANUAL
# ============================================================
if __name__ == "__main__":
    print("=" * 50)
    print("🎮 TECH HUB BR - COLETOR DE NOTÍCIAS (ASYNC)")
    print("=" * 50)
    
    # Como agora é assíncrono, precisamos rodar com asyncio.run
    noticias = asyncio.run(coletar_todas_fontes())
    
    print("\n📋 ÚLTIMAS 5 NOTÍCIAS COLETADAS:")
    for i, n in enumerate(noticias[:5], 1):
        print(f"  {i}. [{n['categoria'].upper()}] {n['titulo'][:60]}...")
        print(f"     Fonte: {n['fonte']}")
        print(f"     Imagem: {'Sim' if n['imagem'] else 'Não'}")
        print()