"""
The Hacker News → LinkedIn Post Generator (via Ollama)
=======================================================
Faz scraping de https://thehackernews.com/ e usa um modelo local
via Ollama para gerar posts prontos para o LinkedIn.
 
DEPENDÊNCIAS:
    pip install playwright requests
    python -m playwright install chromium
 
OLLAMA (já instalado):
    Certifique-se que o Ollama está rodando:  ollama serve
    Baixe um modelo se ainda não tiver:       ollama pull llama3
 
USO:
    python thn_linkedin.py
 
CONFIGURAÇÕES (edite a seção abaixo ou use variáveis de ambiente):
    THN_MAX_ARTICLES  → quantas notícias buscar (padrão: 10)
    THN_TONE          → educativo | analitico | debate (padrão: educativo)
    OLLAMA_MODEL      → modelo a usar (padrão: llama3)
    OLLAMA_URL        → URL do Ollama (padrão: http://localhost:11434)
"""
 
import os
import csv
import sys
import re
import time
import json
import requests
from datetime import datetime
from pathlib import Path
 
# ──────────────────────────────────────────────
# CONFIGURAÇÃO — edite aqui se preferir
# ──────────────────────────────────────────────
MAX_ARTICLES  = int(os.getenv("THN_MAX_ARTICLES", "10"))
TONE          = os.getenv("THN_TONE", "educativo")      # educativo | analitico | debate
OLLAMA_MODEL  = os.getenv("OLLAMA_MODEL", "llama3:8b")     # ex: llama3, mistral, gemma3
OLLAMA_URL    = os.getenv("OLLAMA_URL", "http://localhost:11434")
OUTPUT_DIR    = Path("thn_posts_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
 
TONE_PROMPTS = {
    "educativo": (
        "Tom educativo e acessível. Explique o tema de forma simples, como se fosse para alguém "
        "fora da área de tecnologia. Use analogias do cotidiano, evite jargões sem explicação. "
        "Termine com um aprendizado prático claro."
    ),
    "analitico": (
        "Tom analítico e profissional. Contextualize a notícia, mostre impactos no mercado e "
        "na indústria de tecnologia. Seja conciso e direto. Termine com uma perspectiva sobre "
        "tendências futuras."
    ),
    "debate": (
        "Tom provocativo para gerar debate. Apresente dois lados da questão ou uma provocação "
        "inteligente. Convide explicitamente os leitores a comentar a opinião deles. "
        "Seja direto e opinativo."
    ),
}
 
# ──────────────────────────────────────────────
# VERIFICAR OLLAMA
# ──────────────────────────────────────────────
 
def check_ollama() -> bool:
    """Verifica se o Ollama está rodando e se o modelo existe."""
    try:
        res = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if res.status_code != 200:
            return False
        models = [m["name"] for m in res.json().get("models", [])]
        available = [m for m in models if OLLAMA_MODEL in m]
        if not available:
            print(f"\n⚠️  Modelo '{OLLAMA_MODEL}' não encontrado no Ollama.")
            print(f"   Modelos disponíveis: {', '.join(models) if models else 'nenhum'}")
            print(f"\n   Para baixar: ollama pull {OLLAMA_MODEL}")
            print(f"   Ou edite OLLAMA_MODEL no script para usar um modelo disponível.")
            return False
        print(f"✅ Ollama OK | Modelo: {available[0]}")
        return True
    except requests.exceptions.ConnectionError:
        print("\n❌ Ollama não está rodando.")
        print("   Inicie com: ollama serve")
        print("   (deixe o terminal aberto e rode este script em outro)")
        return False
 
 
# ──────────────────────────────────────────────
# SCRAPING
# ──────────────────────────────────────────────
 
def scrape_thn(max_articles: int) -> list[dict]:
    """Faz scraping do The Hacker News e retorna lista de artigos."""
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
 
    print(f"\n🔍 Abrindo The Hacker News (buscando {max_articles} artigos)...")
 
    articles = []
 
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path="/snap/bin/chromium")
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
 
        try:
            page.goto("https://thehackernews.com/", timeout=30_000, wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
 
            # Tenta múltiplos seletores (o site pode mudar o layout)
            CARD_SELECTORS = [
                ".body-post.clear",
                ".body-post",
                "article.cf",
                ".story-link",
            ]
            card_sel = None
            for sel in CARD_SELECTORS:
                if page.query_selector(sel):
                    card_sel = sel
                    break
 
            if not card_sel:
                print("❌ Não foi possível encontrar os cards de notícias.")
                print("   O layout do site pode ter mudado. Verifique os seletores.")
                browser.close()
                return []
 
            cards = page.query_selector_all(card_sel)[:max_articles]
            print(f"✅ {len(cards)} artigos encontrados\n")
 
            for i, card in enumerate(cards, 1):
                try:
                    title_el = (
                        card.query_selector(".home-title") or
                        card.query_selector("h2.home-title") or
                        card.query_selector("h2") or
                        card.query_selector(".title")
                    )
                    title = title_el.inner_text().strip() if title_el else ""
 
                    desc_el = (
                        card.query_selector(".home-desc") or
                        card.query_selector(".preview-description") or
                        card.query_selector("p")
                    )
                    description = desc_el.inner_text().strip() if desc_el else ""
 
                    link_el = (
                        card.query_selector("a.story-link") or
                        card.query_selector("a[href*='thehackernews']") or
                        card.query_selector("a")
                    )
                    link = link_el.get_attribute("href") if link_el else ""
 
                    tag_el = (
                        card.query_selector(".h-label") or
                        card.query_selector(".label") or
                        card.query_selector(".category")
                    )
                    tag = tag_el.inner_text().strip() if tag_el else ""
 
                    date_el = (
                        card.query_selector("span[itemprop='datePublished']") or
                        card.query_selector(".item-label span") or
                        card.query_selector("time")
                    )
                    date_str = date_el.inner_text().strip() if date_el else ""
 
                    if title:
                        articles.append({
                            "index":       i,
                            "title":       title,
                            "description": description[:500],
                            "link":        link,
                            "tag":         tag,
                            "date":        date_str,
                        })
                        print(f"  [{i}] {title[:80]}{'...' if len(title) > 80 else ''}")
 
                except Exception as e:
                    print(f"  ⚠️  Erro ao extrair artigo {i}: {e}")
                    continue
 
        except PWTimeout:
            print("❌ Timeout ao carregar o site. Verifique sua conexão.")
        except Exception as e:
            print(f"❌ Erro no scraping: {e}")
        finally:
            browser.close()
 
    return articles
 
 
# ──────────────────────────────────────────────
# GERAÇÃO DE POST VIA OLLAMA
# ──────────────────────────────────────────────
 
def generate_post(article: dict, tone: str) -> str:
    """Envia o artigo para o Ollama e retorna o post gerado.
    
    Tenta /api/chat primeiro (Ollama >= 0.2), com fallback para /api/generate.
    """
 
    tone_instruction = TONE_PROMPTS.get(tone, TONE_PROMPTS["analitico"])
 
    prompt = f"""Você é um especialista em tecnologia e segurança digital que escreve posts para LinkedIn em português brasileiro.
 
Notícia do The Hacker News:
Título: {article['title']}
{f"Categoria: {article['tag']}" if article['tag'] else ""}
{f"Resumo: {article['description']}" if article['description'] else ""}
{f"Link original: {article['link']}" if article['link'] else ""}
 
{tone_instruction}
 
Regras obrigatórias do post:

### 1. ESTILO (MAIOR PRIORIDADE - HARD RULE)
- Escrito como um threat intelligence brief adaptado para LinkedIn
- Tom técnico, neutro e objetivo (analista de segurança senior / DevSecOps)
- Linguagem direta, factual e impessoal
- Iniciar imediatamente com o contexto técnico do incidente (SEM introdução, SEM frases de abertura, SEM contextualização genérica)
- Proibido qualquer forma de linguagem educativa, explicativa ou narrativa

### 2. PROIBIÇÕES ABSOLUTAS
- Proibido primeira pessoa
- Proibido opinião pessoal implícita ou explícita
- Proibido dramatização ou sensacionalismo
- Proibido storytelling, analogias ou metáforas
- Proibido linguagem educativa (ex: "é importante lembrar", "vamos falar sobre", "reforça a importância", "destaca a necessidade")
- Proibido frases genéricas de segurança ("boas práticas", "fundamental", "muito importante")

### 3. PRECISÃO TÉCNICA
- Utilizar terminologia DevSecOps precisa (CI/CD, pipeline, supply chain, credenciais, exfiltração)
- Não exagerar impacto ou criar consequências não descritas no contexto
- Não inferir informações não presentes na fonte

### 4. ESTRUTURA OBRIGATÓRIA
- Contexto técnico do incidente
- Impacto técnico em ambientes DevOps / CI/CD
- Recomendações acionáveis e específicas

### 5. FORMATO
- Português brasileiro
- 180 a 300 palavras
- Máximo 3 emojis (somente no meio ou final, nunca na abertura)
- Sempre ter 4 a 6 hashtags relevantes no final do texto
- Texto contínuo com quebras de linha naturais
- SEM markdown, SEM listas em bullet format, SEM negrito

### 6. ENGAGEMENT FINAL
- Terminar com uma pergunta técnica ou provocação sobre segurança em DevSecOps

### 7. RESTRIÇÃO DE ABERTURA (CRÍTICA)
- A primeira frase deve conter diretamente o evento técnico (sem qualquer introdução ou frase contextual inicial)
 
Retorne SOMENTE o texto do post, sem explicações, sem aspas, sem introdução."""
 
    options = {"temperature": 0.35, "top_p": 0.8, "num_predict": 600}
 
    # ── Tenta /api/chat (Ollama moderno) ──────────────────────────────
    try:
        payload_chat = {
            "model":    OLLAMA_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream":   False,
            "options":  options,
        }
        res = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json=payload_chat,
            timeout=120,
        )
        if res.status_code == 200:
            return res.json()["message"]["content"].strip()
    except Exception:
        pass  # cai no fallback abaixo
 
    # ── Fallback: /api/generate (Ollama antigo) ───────────────────────
    payload_gen = {
        "model":   OLLAMA_MODEL,
        "prompt":  prompt,
        "stream":  False,
        "options": options,
    }
    res = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json=payload_gen,
        timeout=120,
    )
    res.raise_for_status()
    return res.json().get("response", "").strip()
 
 
# ──────────────────────────────────────────────
# SALVAR RESULTADOS
# ──────────────────────────────────────────────
 
def save_results(results: list[dict]):
    """Salva posts em .txt individuais e um CSV consolidado."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
 
    # CSV consolidado
    csv_path = OUTPUT_DIR / "posts_linkedin.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["index", "titulo", "tag", "data", "link", "post_linkedin", "chars"],
        )
        writer.writeheader()
        for r in results:
            writer.writerow({
                "index":         r["index"],
                "titulo":        r["title"],
                "tag":           r.get("tag", ""),
                "data":          r.get("date", ""),
                "link":          r.get("link", ""),
                "post_linkedin": r.get("post", ""),
                "chars":         len(r.get("post", "")),
            })
    print(f"\n💾 CSV salvo: {csv_path}")
 
    # .txt individuais
    for r in results:
        if not r.get("post"):
            continue
        slug = re.sub(r"[^\w\-]", "_", r["title"][:50]).strip("_").lower()
        slug = re.sub(r"_+", "_", slug)
        txt_path = OUTPUT_DIR / f"{r['index']:02d}_{slug}.txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"TÍTULO ORIGINAL : {r['title']}\n")
            f.write(f"FONTE           : {r.get('link', '')}\n")
            f.write(f"GERADO EM       : {datetime.now().strftime('%d/%m/%Y %H:%M')}\n")
            f.write(f"MODELO          : {OLLAMA_MODEL}\n")
            f.write("─" * 60 + "\n\n")
            f.write(r["post"])
            f.write("\n")
        print(f"  📄 {txt_path.name}")
 
 
# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────
 
def main():
    print("=" * 60)
    print("  The Hacker News → LinkedIn Post Generator")
    print("  (via Ollama — 100% local, sem API key)")
    print("=" * 60)
 
    if TONE not in TONE_PROMPTS:
        print(f"\n❌ Tom inválido: '{TONE}'. Use: educativo | analitico | debate")
        sys.exit(1)
 
    print(f"\n📋 Configuração:")
    print(f"   Artigos : {MAX_ARTICLES}")
    print(f"   Tom     : {TONE}")
    print(f"   Modelo  : {OLLAMA_MODEL}")
    print(f"   Saída   : {OUTPUT_DIR}\\")
 
    # 1. Verificar Ollama
    if not check_ollama():
        sys.exit(1)
 
    # 2. Scraping
    articles = scrape_thn(MAX_ARTICLES)
    if not articles:
        print("\n❌ Nenhum artigo coletado. Encerrando.")
        sys.exit(1)
 
    # 3. Gerar posts
    print(f"\n✍️  Gerando {len(articles)} posts com {OLLAMA_MODEL}...\n")
    results = []
    for article in articles:
        print(f"  [{article['index']}/{len(articles)}] {article['title'][:65]}...")
        try:
            post = generate_post(article, TONE)
            article["post"] = post
            preview = post.split("\n")[0][:90]
            print(f"         → {preview}...\n")
        except Exception as e:
            print(f"  ❌ Erro ao gerar post: {e}\n")
            article["post"] = ""
        results.append(article)
 
    # 4. Salvar
    print("💾 Salvando resultados...")
    save_results(results)
 
    ok = sum(1 for r in results if r.get("post"))
    print(f"\n{'=' * 60}")
    print(f"  ✅ Concluído! {ok}/{len(results)} posts gerados")
    print(f"  📁 Pasta: {OUTPUT_DIR.resolve()}")
    print(f"{'=' * 60}\n")
 
 
if __name__ == "__main__":
    main()