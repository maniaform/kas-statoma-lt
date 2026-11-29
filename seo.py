import os
import re
import glob
import json
from urllib.parse import quote
from datetime import datetime

BASE_URL = "https://kas-statoma-lt-mu.vercel.app/"

KATEGORIJOS_TVARKA = [
    ("Daugiabučiai ir kvartalai", "daugiabuciai-ir-kvartalai.html"),
    ("Komerciniai ir pramoniniai", "komerciniai-ir-pramoniniai.html"),
    ("Keliai ir infrastruktūra", "keliai-ir-infrastruktura.html"),
    ("Sklypų planavimas", "sklypu-planavimas.html"),
]

def normalizuoti_kategorija(raw_cat):
    c = (raw_cat or "").lower()
    if any(w in c for w in ["daugiabu", "kvartal", "gyvenam", "nam", "sodyb"]):
        return "Daugiabučiai ir kvartalai"
    if any(w in c for w in ["komerc", "pramon", "sandėl", "sandel", "gamyb", "prekyb", "administrac"]):
        return "Komerciniai ir pramoniniai"
    if any(w in c for w in ["keli", "infrastrukt", "gatv", "sankryž", "sankryz", "vandentiek", "tinkl", "komunikac"]):
        return "Keliai ir infrastruktūra"
    return "Sklypų planavimas"

def slugify(text):
    lt_map = str.maketrans("ąčęėįšųūžĄČĘĖĮŠŲŪŽ", "aceeisuuzACEEISUUZ")
    text = text.translate(lt_map).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "kita"

def sukurti_puslapi(failas, antraste, meta_desc, santrauka, sarasas, updated_at):
    korteles = []
    for p in sarasas:
        map_q = quote(f"{p.get('address', '')}, {p.get('municipality', '')}, Lietuva")
        map_url = f"https://google.com{map_q}"
        tpdris_url = "https://planuojustatau.lt"
        kat_pav = normalizuoti_kategorija(p.get("category"))

        korteles.append(f"""
        <article class="project-card">
            <div>
                <div class="card-top">
                    <span class="cat-badge">{kat_pav}</span>
                    <span class="code-badge">{p.get('code', '')}</span>
                </div>
                <h2 class="project-title">{p.get('title', '')}</h2>
                <div class="project-loc">📍 {p.get('municipality', '')} • {p.get('address', '')}</div>
                <p class="project-summary">{p.get('summary', '')}</p>
            </div>
            <div class="card-footer">
                <div class="meta-row">
                    <span>📋 {p.get('stage', '')}</span>
                    <span>📅 {p.get('date', '')}</span>
                </div>
                <div class="action-links">
                    <a href="{map_url}" target="_blank" rel="noopener" class="btn-link btn-map">🗺️ Vieta žemėlapyje</a>
                    <a href="{tpdris_url}" target="_blank" rel="noopener" class="btn-link">📄 TPDRIS registras ↗</a>
                </div>
            </div>
        </article>
        """)

    html = f"""<!DOCTYPE html>
<html lang="lt">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{antraste} | Kas statoma Lietuvoje?</title>
    <meta name="description" content="{meta_desc}">
    <link rel="stylesheet" href="../style.css">
</head>
<body>
    <header class="header">
        <div class="container header-inner">
            <a href="../index.html" class="logo" style="text-decoration:none; color:white;">🏗️ Kas <span>statoma</span> Lietuvoje?</a>
            <div class="update-badge">Atnaujinta: {updated_at}</div>
        </div>
    </header>
    <main class="container">
        <section class="hero-box">
            <a href="../index.html" style="color:#f59e0b; text-decoration:none; font-size:0.85rem; font-weight:700;">← Grįžti į visos Lietuvos paiešką</a>
            <h1 class="hero-title" style="margin-top:10px;">{antraste}</h1>
            <p class="hero-sub" style="margin-bottom:0;">{santrauka}</p>
        </section>
        <div class="projects-grid">
            {"".join(korteles)}
        </div>
    </main>
    <footer class="footer">
        <div class="container">
            <p>Duomenų šaltinis: Valstybinis teritorijų planavimo dokumentų registras (TPDRIS).</p>
        </div>
    </footer>
</body>
</html>"""

    with open(failas, "w", encoding="utf-8") as f:
        f.write(html)

def generuoti_seo():
    if not os.path.exists("projects.json"):
        print("Nerastas projects.json")
        return

    with open("projects.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    projects = data.get("projects", [])
    updated_at = data.get("updated_at", datetime.now().strftime("%Y-%m-%d"))
    today_iso = datetime.now().strftime("%Y-%m-%d")

    os.makedirs("savivaldybes", exist_ok=True)
    os.makedirs("paskirtis", exist_ok=True)

    # Išvalome senus netikslius failus iš aplanko 'paskirtis'
    for senas_failas in glob.glob("paskirtis/*.html"):
        os.remove(senas_failas)

    pagal_sav = {}
    pagal_kat = {kat: [] for kat, _ in KATEGORIJOS_TVARKA}

    for p in projects:
        m = p.get("municipality") or "Kita savivaldybė"
        k = normalizuoti_kategorija(p.get("category"))
        p["category"] = k
        pagal_sav.setdefault(m, []).append(p)
        pagal_kat[k].append(p)

    # Išsaugome suvienodintas kategorijas atgal į projects.json, kad veiktų ir pagrindinio puslapio filtrai
    data["projects"] = projects
    with open("projects.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    sitemap_urls = [f"{BASE_URL}/"]
    sav_nuorodos = []
    kat_nuorodos = []

    # 1. Generuojame savivaldybių puslapius
    for sav, sarasas in sorted(pagal_sav.items()):
        slug = slugify(sav)
        failas = f"savivaldybes/{slug}.html"
        sitemap_urls.append(f"{BASE_URL}/{failas}")
        sav_nuorodos.append(
            f'<a href="{failas}" style="padding:6px 12px; background:white; border:1px solid #cbd5e1; border-radius:8px; text-decoration:none; color:#0f172a;">{sav} ({len(sarasas)})</a>'
        )

        kategorijos = list({x.get("category", "Sklypų planavimas") for x in sarasas})
        pirmas = next(iter(sarasas), {})
        naujausia_data = pirmas.get("date", today_iso)
        santrauka = (
            f"Šiame puslapyje pateikiami naujausi valstybinio registro (TPDRIS) teritorijų planavimo ir statybų projektai vietovėje <strong>{sav}</strong>. "
            f"Šiuo metu užfiksuota <strong>{len(sarasas)}</strong> akt. projektų (naujausias: {naujausia_data}), apimančių sritis: {', '.join(kategorijos)}."
        )
        sukurti_puslapi(
            failas,
            f"Kas statoma: {sav}",
            f"Naujausi planuojamų statybų ir teritorijų planavimo projektai: {sav}. Atnaujinta {updated_at}.",
            santrauka,
            sarasas,
            updated_at
        )

    # 2. Generuojame tik 4 tvarkingus paskirties puslapius
    for kat, failo_pav in KATEGORIJOS_TVARKA:
        sarasas = pagal_kat.get(kat, [])
        failas = f"paskirtis/{failo_pav}"
        sitemap_urls.append(f"{BASE_URL}/{failas}")
        kat_nuorodos.append(
            f'<a href="{failas}" style="padding:6px 12px; background:white; border:1px solid #cbd5e1; border-radius:8px; text-decoration:none; color:#0f172a;">{kat} ({len(sarasas)})</a>'
        )

        savivaldybes_sarasas = list({x.get("municipality", "") for x in sarasas if x.get("municipality")})
        pirmas = next(iter(sarasas), {})
        naujausia_data = pirmas.get("date", today_iso)
        santrauka = (
            f"Visos Lietuvos projektų suvestinė pagal paskirtį: <strong>{kat}</strong>. "
            f"Duomenų bazėje šiuo metu yra <strong>{len(sarasas)}</strong> registruotų objektų (naujausias: {naujausia_data})"
            + (f" šiose savivaldybėse: {', '.join(savivaldybes_sarasas[:8])}." if savivaldybes_sarasas else ".")
        )
        sukurti_puslapi(
            failas,
            f"{kat} — planuojami projektai Lietuvoje",
            f"Visi naujausi projektai kategorijoje {kat} visose Lietuvos savivaldybėse. Atnaujinta {updated_at}.",
            santrauka,
            sarasas,
            updated_at
        )

    # 3. Atnaujiname nuorodas pagrindiniame index.html
    if os.path.exists("index.html"):
        with open("index.html", "r", encoding="utf-8") as f:
            idx_html = f.read()

        blokas_sav = f"<!-- SEO_SAV_START -->\n{chr(10).join(sav_nuorodos)}\n<!-- SEO_SAV_END -->"
        blokas_kat = f"<!-- SEO_KAT_START -->\n{chr(10).join(kat_nuorodos)}\n<!-- SEO_KAT_END -->"

        if "<!-- SEO_SAV_START -->" in idx_html:
            idx_html = re.sub(r"<!-- SEO_SAV_START -->.*?<!-- SEO_SAV_END -->", blokas_sav, idx_html, flags=re.DOTALL)
        if "<!-- SEO_KAT_START -->" in idx_html:
            idx_html = re.sub(r"<!-- SEO_KAT_START -->.*?<!-- SEO_KAT_END -->", blokas_kat, idx_html, flags=re.DOTALL)

        with open("index.html", "w", encoding="utf-8") as f:
            f.write(idx_html)

    # 4. Generuojame bendrą sitemap.xml ir robots.txt
    xml_items = "\n".join([f"  <url><loc>{u}</loc><lastmod>{today_iso}</lastmod></url>" for u in sitemap_urls])
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://sitemaps.org">\n{xml_items}\n</urlset>')

    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")

    print(f"Sugeneruoti {len(pagal_sav)} savivaldybių ir {len(KATEGORIJOS_TVARKA)} paskirties puslapiai!")

if __name__ == "__main__":
    generuoti_seo()

if __name__ == "__main__":
    generuoti_seo()
