import re
import asyncio
import httpx
import feedparser
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from app.models import Noticia

# ============================================================
# FONTES RSS - APENAS BRASILEIRAS (TECH E GAMES)
# ============================================================
FONTES = [
    # 🎮 GAMES (BRASIL)
    {"nome": "IGN Brasil", "url": "https://br.ign.com/feed", "categoria": "games"},
    {"nome": "The Enemy", "url": "https://theenemy.com.br/feed", "categoria": "games"},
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
# FILTRO DE CATEGORIAS
# ============================================================
PALAVRAS_CHAVE = {
    "games": [
        "jogo", "jogos", "game", "games", "gamer", "playstation", "xbox", "nintendo",
        "switch", "pc gamer", "steam", "epic games", "lançamento", "console",
        "playstation 5", "ps5", "ps4", "xbox series", "gameplay", "rpg", "fps",
        "battle royale", "mmorpg", "moba", "indie", "gta", "zelda", "pokemon"
    ],
    "hardware": [
        "placa de vídeo", "gpu", "rtx", "gtx", "processador", "cpu", "ryzen",
        "intel", "core i", "amd", "memória ram", "ssd", "nvme", "placa-mãe",
        "fonte", "cooler", "water cooler", "gabinete", "monitor", "periférico",
        "mouse", "teclado", "headset", "ddr4", "ddr5"
    ],
    "software": [
        "app", "aplicativo", "software", "programa", "sistema operacional",
        "windows", "linux", "macos", "ios", "android", "atualização", "versão",
        "beta", "download", "instalação", "bug", "patch", "segurança", "antivírus",
        "navegador", "browser", "chrome", "firefox", "chatgpt", "api", "código"
    ],
    "inovacao": [
        "inovação", "startup", "inteligência artificial", "ia", "ai", "machine learning",
        "robótica", "drones", "carro elétrico", "energia renovável", "biotecnologia",
        "blockchain", "metaverso", "realidade virtual", "realidade aumentada",
        "internet das coisas", "iot", "computação quântica", "espacial", "nasa", "spacex"
    ]
}

def classificar_categoria(titulo: str, resumo: str, categoria_padrao: str = "tecnologia") -> str:
    """Classifica a categoria baseando-se em contagem de palavras-chave."""
    texto = f"{titulo} {resumo}".lower()
    contagem = {cat: 0 for cat in PALAVRAS_CHAVE}
    
    for categoria, palavras in PALAVRAS_CHAVE.items():
        for palavra in palavras:
            if re.search(r'\b' + re.escape(palavra) + r'\b', texto):
                contagem[categoria] += 1

    melhor_categoria = max(contagem, key=contagem.get)
    if contagem[melhor_categoria] > 0:
        return melhor_categoria
        
    return categoria_padrao if categoria_padrao in PALAVRAS_CHAVE else "tecnologia"

# ============================================================
# EXTRAÇÃO DE IMAGEM & LIMPEZA ROBUSTA COM BEAUTIFULSOUP
# ============================================================
async def extrair_imagem(entry, client: httpx.AsyncClient = None) -> Optional[str]:
    """Extrai URLs de imagem de forma robusta a partir dos metadados RSS e tags HTML."""
    try:
        # 1. Media Thumbnail
        if hasattr(entry, 'media_thumbnail') and entry.media_thumbnail:
            url = entry.media_thumbnail[0].get('url')
            if url: return url

        # 2. Media Content
        if hasattr(entry, 'media_content') and entry.media_content:
            for media in entry.media_content:
                url = media.get('url')
                if url: return url

        # 3. Enclosures
        if hasattr(entry, 'enclosures') and entry.enclosures:
            for enc in entry.enclosures:
                enc_type = getattr(enc, 'type', '') or ''
                if enc_type.startswith('image/'):
                    return enc.href or getattr(enc, 'url', None)

        # 4. Busca em tags HTML do resumo (summary / description) com BeautifulSoup
        raw_html = entry.get("summary") or entry.get("description") or ""
        if raw_html:
            soup = BeautifulSoup(raw_html, "html.parser")
            img = soup.find("img")
            if img and img.get("src"):
                return img["src"]

        # 5. Busca em entry.content
        if hasattr(entry, 'content') and entry.content:
            for item in entry.content:
                content_val = item.get('value', '')
                if content_val:
                    soup = BeautifulSoup(content_val, "html.parser")
                    img = soup.find("img")
                    if img and img.get("src"):
                        return img["src"]
                        
        # 6. Fallback: Busca Open Graph e Twitter Card diretamente da página (requisição assíncrona)
        if client and hasattr(entry, 'link') and entry.link:
            try:
                # Usa um timeout menor para não travar a coleta caso o site seja lento (evitando 502 Timeout no Railway)
                resp = await client.get(entry.link, timeout=1.5)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    # Tenta og:image
                    meta_img = soup.find("meta", property="og:image")
                    if meta_img and meta_img.get("content"):
                        return meta_img["content"]
                    # Tenta twitter:image
                    meta_twitter = soup.find("meta", attrs={"name": "twitter:image"})
                    if meta_twitter and meta_twitter.get("content"):
                        return meta_twitter["content"]
            except Exception:
                pass
    except Exception:
        pass

    return None

def limpar_html(texto: str) -> str:
    """Remove tags HTML, entidades e textos comuns de rodapé de feed usando BeautifulSoup."""
    if not texto:
        return "Sem resumo disponível."

    try:
        soup = BeautifulSoup(texto, "html.parser")
        for script_or_style in soup(["script", "style"]):
            script_or_style.decompose()

        texto_puro = soup.get_text(separator=" ")
        texto_puro = re.sub(r'\s+', ' ', texto_puro).strip()
        texto_puro = re.sub(r'(O post |Leia mais|Continue lendo|Ver mais|Leia a matéria completa|Confira na íntegra).*?$', '', texto_puro, flags=re.IGNORECASE).strip()
        return texto_puro or "Sem resumo disponível."
    except Exception:
        return re.sub(r'<[^>]+>', ' ', texto).strip() or "Sem resumo disponível."

def gerar_resumo(texto: str, max_caracteres: int = 280) -> str:
    """Limita e formata o resumo elegantemente sem cortar palavras ao meio."""
    if not texto or texto == "Sem resumo disponível.":
        return "Sem resumo disponível."
        
    if len(texto) > max_caracteres:
        corte = texto[:max_caracteres].rfind(' ')
        if corte > 0:
            return texto[:corte].rstrip(' ,;.') + "..."
        return texto[:max_caracteres] + "..."
    return texto

# ============================================================
# COLETA ASSÍNCRONA OTIMIZADA
# ============================================================
async def processar_noticia(entry, fonte: Dict, client: httpx.AsyncClient) -> Optional[Dict]:
    """Processa uma única notícia (título, resumo, imagem) de forma assíncrona."""
    titulo = getattr(entry, 'title', '').strip()
    link = getattr(entry, 'link', '').strip()
    if not titulo or not link:
        return None

    raw_summary = entry.get("summary") or entry.get("description") or ""
    texto_limpo = limpar_html(raw_summary)
    resumo = gerar_resumo(texto_limpo, 280)

    if not resumo or resumo == "Sem resumo disponível.":
        resumo = f"Confira a materia completa sobre: {titulo}."

    imagem = await extrair_imagem(entry, client)
    categoria = classificar_categoria(titulo, resumo, fonte.get("categoria", "tecnologia"))

    return {
        "titulo": titulo,
        "resumo": resumo,
        "link": link,
        "fonte": fonte["nome"],
        "categoria": categoria,
        "imagem": imagem,
        "data_publicacao": datetime.utcnow()
    }

async def coletar_rss(fonte: Dict, client: httpx.AsyncClient) -> List[Dict]:
    """Baixa e processa uma fonte RSS de forma assíncrona com timeout e headers seguros."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 TechNewsBot/1.0"
        }
        response = await client.get(fonte["url"], headers=headers, timeout=8.0)
        if response.status_code != 200:
            return []

        feed = feedparser.parse(response.text)
        
        # Processa as 8 primeiras notícias da fonte simultaneamente (em paralelo)
        tarefas_itens = [processar_noticia(entry, fonte, client) for entry in feed.entries[:8]]
        resultados_itens = await asyncio.gather(*tarefas_itens, return_exceptions=True)

        noticias = []
        for res in resultados_itens:
            if isinstance(res, dict) and res is not None:
                noticias.append(res)
                
        return noticias
    except Exception as e:
        print(f"[SCRAPER ERROR] Erro na fonte {fonte['nome']}: {str(e)}")
        return []

async def coletar_todas_fontes() -> List[Dict]:
    """Orquestra a coleta de todas as fontes RSS simultaneamente em paralelo."""
    todas = []
    print(f"[SCRAPER] Coletando noticias de {len(FONTES)} fontes simultaneamente...")

    limits = httpx.Limits(max_keepalive_connections=10, max_connections=20)
    async with httpx.AsyncClient(verify=False, follow_redirects=True, limits=limits) as client:
        tarefas = [coletar_rss(fonte, client) for fonte in FONTES]
        resultados = await asyncio.gather(*tarefas, return_exceptions=True)

        for res in resultados:
            if isinstance(res, list):
                todas.extend(res)

    print(f"[SCRAPER] Total de {len(todas)} noticias extraidas com sucesso.")
    return todas

# ============================================================
# SALVAR NO BANCO DE DADOS (INSERÇÃO EM LOTE EFICIENTE)
# ============================================================
def salvar_noticias_coletadas(db: Session, noticias_coletadas: List[Dict]) -> int:
    """Verifica duplicatas em lote e insere apenas notícias novas eficientemente."""
    if not noticias_coletadas:
        return 0

    try:
        # 1. Extrai todos os links únicos coletados
        links = [n["link"] for n in noticias_coletadas if n.get("link")]
        
        # 2. Busca todos os links já cadastrados no banco com uma única consulta SQL
        existentes = db.query(Noticia.link).filter(Noticia.link.in_(links)).all()
        links_existentes = {e[0] for e in existentes}

        # 3. Filtra apenas as notícias que ainda não existem
        novas_instancias = []
        links_vistos_neste_lote = set()

        for dados in noticias_coletadas:
            link = dados.get("link")
            if link and link not in links_existentes and link not in links_vistos_neste_lote:
                links_vistos_neste_lote.add(link)
                novas_instancias.append(Noticia(
                    titulo=dados.get("titulo"),
                    resumo=dados.get("resumo"),
                    categoria=dados.get("categoria"),
                    fonte=dados.get("fonte"),
                    link=link,
                    imagem=dados.get("imagem"),
                    data_publicacao=dados.get("data_publicacao", datetime.utcnow())
                ))

        # 4. Salva em lote
        if novas_instancias:
            db.bulk_save_objects(novas_instancias)
            db.commit()

        return len(novas_instancias)
    except Exception as e:
        db.rollback()
        print(f"[DB ERROR] Erro ao salvar noticias: {e}")
        return 0