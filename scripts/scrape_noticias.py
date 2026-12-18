#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scraper de noticias del ICPM para la app JuzgadosMadrid.
Lee https://icpm.es/actualidad_noticias.asp, extrae las noticias
(titular, fecha, resumen y enlace) y las guarda en noticias.json.
Lo ejecuta automáticamente GitHub Actions (ver .github/workflows/noticias.yml).
"""
import json, re, sys, datetime
import urllib.request
from html.parser import HTMLParser

URL = "https://icpm.es/actualidad_noticias.asp"
OUT = "noticias.json"
UA  = "Mozilla/5.0 (compatible; JuzgadosMadrid-bot/1.0; +https://ravens21.github.io/Consulta-Juzgados-Madrid/)"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    for enc in ("utf-8", "iso-8859-1", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")

class ArticleParser(HTMLParser):
    """Extrae bloques <article>...</article> con su texto y el primer enlace a una noticia."""
    def __init__(self):
        super().__init__()
        self.depth = 0            # profundidad dentro de un <article>
        self.cur_text = []
        self.cur_href = None
        self.articles = []
    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.depth = 1; self.cur_text = []; self.cur_href = None; return
        if self.depth:
            self.depth += 1 if tag == "article" else 0
            if tag == "a" and self.cur_href is None:
                for k, v in attrs:
                    if k == "href" and v and "noticia" in v.lower():
                        self.cur_href = v
    def handle_endtag(self, tag):
        if tag == "article" and self.depth:
            self.articles.append((" ".join(self.cur_text), self.cur_href))
            self.depth = 0
    def handle_data(self, data):
        if self.depth:
            t = data.strip()
            if t:
                self.cur_text.append(t)

def abs_url(href):
    if not href:
        return URL
    if href.startswith("http"):
        return href
    return "https://icpm.es/" + href.lstrip("/")

def main():
    html = fetch(URL)
    p = ArticleParser(); p.feed(html)
    items, seen = [], set()
    for text, href in p.articles:
        if not href:            # solo artículos con enlace real a una noticia
            continue
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) < 15:
            continue
        m = re.search(r"(\d{1,2}/\d{1,2}/\d{4})", text)
        date = m.group(1) if m else ""
        # título = texto antes de la fecha; resumen = después
        if m:
            title = text[:m.start()].strip(" -·|")
            summary = text[m.end():].strip()[:220]
        else:
            title, summary = text[:120], ""
        url = abs_url(href)
        if not title or url in seen:
            continue
        seen.add(url)
        items.append({"t": title, "d": date, "u": url, "s": summary})

    if not items:
        print("ERROR: no se encontraron noticias; se conserva el noticias.json anterior.", file=sys.stderr)
        sys.exit(1)

    payload = {
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": URL,
        "count": len(items),
        "items": items,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(f"OK: {len(items)} noticias guardadas en {OUT}")

if __name__ == "__main__":
    main()
