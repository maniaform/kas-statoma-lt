import os
import re
import json
from datetime import datetime

BASE_URL = "https://kas-statoma-lt-mu.vercel.app/"

def slugify(text):
    lt_map = str.maketrans("ąčęėįšųūžĄČĘĖĮŠŲŪŽ", "aceeisuuzACEEISUUZ")
    text = text.translate(lt_map).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "kita"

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
    pagal_sav = {}
    for p in projects:
        m = p.get("municipality") or "Kita savivaldybė"
        pagal_sav.setdefault(m, []).append(p)

    sitemap_urls = [f"{BASE_URL}/"]
    nuorodos_html = []

    for sav, sarasas in sorted(pagal_sav.items()):
        slug = slugify(sav)
        failas = f"savivaldybes/{slug}.html"
        sitemap_urls.append(f"{BASE_URL}/{failas}")
        nuorodos_html.append(
            f'<a href="{failas}" style="padding:6px 12px; background:white; border:1px solid #cbd5e1; border-radius:8px; text-decoration:none; color:#0f172a;">{sav} ({len(sarasas)})</a>'
        )

        # Unikali duomenų santrauka kiekvienam puslapiui (kad Google greičiau indeksuotų)
        kategorijos = list({x.get("category", "Planavimas") for x in sarasas})
        naujausia_data = sarasas[0].get("date", today_iso)
        santrauka_tekst = (
            f"Šiame puslapyje pateikiami naujausi valstybinio registro (TPDRIS) teritorijų planavimo ir statybų projektai vietovėje <strong>{sav}</strong>. "
            f"Šiuo metu duomenų bazėje užfiksuota <strong>{len(sarasas)}</strong> akt. projektų (naujausias įrašas: {naujausia_data}), "
            f"apimančių šias sritis: {', '.join(kategorijos)}."
        )

        korteles_html = "\n".join([
            f"""
            <article class="project-card">
                <div>
                    <div class="card-top">
                        <span class="cat-badge">{p.get('category', 'Planavimas')}</span>
                        <span class="code-badge">{p.get('code', '')}</span>
                    </div>
                    <h2 class="project-title">{p.get('title', '')}</h2>
                    <div class="project-loc">📍 {p.get('address', '')}</div>
                    <p class="project-summary">{p.get('summary', '')}</p>
                </div>
                <div class="card-footer">
                    <div class="meta-row">
                        <span>📋 {p.get('stage', '')}</span>
                        <span>📅 {p.get('date', '')}</span>
                    </div>
                </div>
            </article>
            """ for p in sarasas
        ])

        html = f"""<!DOCTYPE html>
<html lang="lt">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Kas statoma: {sav} | Planuojamos statybos ir projektai</title>
    <meta name="description" content="Naujausi planuojamų statybų, daugiabučių ir teritorijų planavimo projektai: {sav}. Atnaujinta {updated_at}.">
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
            <h1 class="hero-title" style="margin-top:10px;">Kas statoma ir planuojama: {sav}</h1>
            <p class="hero-sub" style="margin-bottom:0;">{santrauka_tekst}</p>
        </section>
        <div class="projects-grid">
            {korteles_html}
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

    # Įrašome nuorodas į pagrindinį index.html
    if os.path.exists("index.html"):
        with open("index.html", "r", encoding="utf-8") as f:
            idx_html = f.read()
        blokas = f"<!-- SEO_SAV_START -->\n{chr(10).join(nuorodos_html)}\n<!-- SEO_SAV_END -->"
        if "<!-- SEO_SAV_START -->" in idx_html:
            idx_html = re.sub(r"<!-- SEO_SAV_START -->.*?<!-- SEO_SAV_END -->", blokas, idx_html, flags=re.DOTALL)
            with open("index.html", "w", encoding="utf-8") as f:
                f.write(idx_html)

    # Generuojame sitemap.xml ir robots.txt
    xml_items = "\n".join([f"  <url><loc>{u}</loc><lastmod>{today_iso}</lastmod></url>" for u in sitemap_urls])
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://sitemaps.org">\n{xml_items}\n</urlset>')

    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")

    print(f"Sugeneruoti {len(pagal_sav)} savivaldybių SEO puslapiai ir sitemap.xml!")

if __name__ == "__main__":
    generuoti_seo()
