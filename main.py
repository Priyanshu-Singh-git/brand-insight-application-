import sqlite3
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, Query, HTTPException
import os
import openai
from pydantic import BaseModel, Field
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from dotenv import load_dotenv

load_dotenv()


app = FastAPI(title="Shopify Brand Insights API")
class BrandInsights(BaseModel):
    product_catalog: List[str]
    hero_products: List[str]
    privacy_policy: Optional[str]
    refund_policy: Optional[str]
    faqs: List[Dict[str, str]]
    social_handles: Dict[str, str]
    contact_details: Dict[str, str]
    brand_text: Optional[str]
    important_links: Dict[str, str]
    competitors: List[str]

DB_PATH = "brand_insights.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS brand_insights (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        website_url TEXT,
        product_catalog TEXT,
        hero_products TEXT,
        privacy_policy TEXT,
        refund_policy TEXT,
        faqs TEXT,
        social_handles TEXT,
        contact_details TEXT,
        brand_text TEXT,
        important_links TEXT,
        competitors TEXT
    )''')
    conn.commit()
    conn.close()

init_db()

async def fetch_url(url):
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.text
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise HTTPException(status_code=401, detail="Website not found")
            raise HTTPException(status_code=500, detail="Internal error")
        except Exception:
            raise HTTPException(status_code=500, detail="Internal error")

def extract_products(base_url):
    try:
        resp = httpx.get(urljoin(base_url, "/products.json"), timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            # Extract only relevant product info as text
            return [p.get("title", "") for p in data.get("products", [])]
    except Exception:
        pass
    return []

def extract_policy(base_url, policy_type):
    for path in [f"/{policy_type}", f"/policies/{policy_type}"]:
        try:
            resp = httpx.get(urljoin(base_url, path), timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                main = soup.find("main") or soup
                return main.get_text(" ", strip=True)
        except Exception:
            continue
    return None

def extract_faqs(soup):
    faqs = []
    for details in soup.find_all('details'):
        summary = details.find('summary')
        q = summary.get_text(" ", strip=True) if summary else None
        a = details.get_text(" ", strip=True) if details else None
        if q and a:
            faqs.append({"question": q, "answer": a})
    return faqs

def extract_social_handles(soup):
    handles = {}
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'instagram.com' in href:
            handles['instagram'] = href
        elif 'facebook.com' in href:
            handles['facebook'] = href
        elif 'tiktok.com' in href:
            handles['tiktok'] = href
    return handles

def extract_contact_details(soup):
    details = {}
    for a in soup.find_all('a', href=True):
        if a['href'].startswith('mailto:'):
            details['email'] = a['href'][7:]
        elif a['href'].startswith('tel:'):
            details['phone'] = a['href'][4:]
    return details

def extract_hero_products(soup):
    hero = []
    for prod in soup.find_all(['h2', 'h3', 'h4']):
        text = prod.get_text(" ", strip=True)
        if text and any(word in text.lower() for word in ['product', 'shop', 'buy']):
            hero.append(text)
    return hero

def extract_brand_text(soup):
    about = None
    for tag in soup.find_all(['section', 'div', 'p', 'span']):
        if tag.get_text() and 'about' in tag.get_text().lower():
            about = tag.get_text(" ", strip=True)
            break
    return about

def extract_important_links(soup):
    links = {}
    for a in soup.find_all('a', href=True):
        text = a.get_text(" ", strip=True).lower()
        if 'order' in text:
            links['order_tracking'] = a['href']
        elif 'contact' in text:
            links['contact_us'] = a['href']
        elif 'blog' in text:
            links['blog'] = a['href']
    return links

def find_competitors(website_url: str) -> List[str]:
    # Improved: Use a static list of Shopify stores and filter out the current domain
    domain = urlparse(website_url).netloc
    static_shops = [
        "allbirds.com", "gymshark.com", "kyliecosmetics.com", "fashionnova.com", "colourpop.com",
        "mvmtwatches.com", "hiutdenim.co.uk", "chubbies.com", "taylorstitch.com", "harryshoes.com"
    ]
    competitors = []
    for shop in static_shops:
        if shop not in domain:
            competitors.append(f"https://{shop}")
    return competitors[:5]

def persist_brand_insights(website_url, result: BrandInsights):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''INSERT INTO brand_insights (
        website_url, product_catalog, hero_products, privacy_policy, refund_policy, faqs, social_handles, contact_details, brand_text, important_links, competitors
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', (
        website_url,
        str(result.product_catalog),
        str(result.hero_products),
        result.privacy_policy,
        result.refund_policy,
        str(result.faqs),
        str(result.social_handles),
        str(result.contact_details),
        result.brand_text,
        str(result.important_links),
        str(result.competitors)
    ))
    conn.commit()
    conn.close()

def call_llm(prompt: str, model: str = "gpt-3.5-turbo", max_tokens: int = 256) -> str:
    """Call OpenAI LLM for summarization or improvement (openai>=1.0.0)."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "[LLM not configured: Set OPENAI_API_KEY env variable]"
    try:
        client = openai.OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=0.3
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"[LLM error: {e}]"

@app.get("/brand-insights", response_model=BrandInsights)
async def brand_insights(
    website_url: str = Query(..., description="Shopify store URL"),
    raw: bool = Query(True, description="Return raw extracted data if True, or LLM-improved data if False")
):
    html = await fetch_url(website_url)
    soup = BeautifulSoup(html, "html.parser")

    products = extract_products(website_url)
    hero_products = extract_hero_products(soup)
    privacy_policy = extract_policy(website_url, "privacy-policy")
    refund_policy = extract_policy(website_url, "refund-policy")
    faqs = extract_faqs(soup)
    social_handles = extract_social_handles(soup)
    contact_details = extract_contact_details(soup)
    brand_text = extract_brand_text(soup)
    important_links = extract_important_links(soup)
    competitors = find_competitors(website_url)

    if not raw:
        # LLM improvement for brand_text and faqs
        if brand_text:
            prompt = f"Summarize the following brand description in 2-3 sentences, focusing on what makes the brand unique.\n\n{brand_text}"
            brand_text = call_llm(prompt)
        if faqs:
            faqs_text = "\n".join([f"Q: {f['question']}\nA: {f['answer']}" for f in faqs])
            prompt = f"Summarize the following FAQs into concise Q&A pairs (max 3):\n\n{faqs_text}"
            llm_faqs = call_llm(prompt, max_tokens=300)
            # Try to parse LLM output into Q&A pairs
            import re
            pairs = re.findall(r"Q: (.*?)\nA: (.*?)(?=\nQ:|$)", llm_faqs, re.DOTALL)
            if pairs:
                faqs = [{"question": q.strip(), "answer": a.strip()} for q, a in pairs]

    result = BrandInsights(
        product_catalog=products,
        hero_products=hero_products,
        privacy_policy=privacy_policy,
        refund_policy=refund_policy,
        faqs=faqs,
        social_handles=social_handles,
        contact_details=contact_details,
        brand_text=brand_text,
        important_links=important_links,
        competitors=competitors
    )
    persist_brand_insights(website_url, result)
    return result
