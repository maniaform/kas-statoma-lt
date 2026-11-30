import os
import re
import glob
import json
from urllib.parse import quote
from datetime import datetime

BASE_URL = "".join(["https://", "kas-statoma-lt-mu.", "vercel.", "app"])

KATEGORIJOS_TVARKA = [
    ("Daugiabučiai ir kvartalai", "daugiabuciai-ir-kvartalai.html"),
    ("Komerciniai ir pramoniniai", "komerciniai-ir-pramoniniai.html"),
    ("Keliai ir infrastruktūra", "keliai-ir-infrastruktura.html"),
    ("Sklypų planavimas", "sklypu-planavimas.html"),
]

SAVIVALDYBES_MAP = [
    ("Vilniaus m. sav.", ["vilniaus m", "vilniuje", "pilait", "šnipišk", "antakaln", "žvėryn", "lazdyn", "justinišk", "pašilaič", "fabijonišk", "naujamiest", "senamiest", "perkūnkiem", "bajor", "jeruzal", "verk", "grigišk", "naujoji vilnia", "paner"]),
    ("Vilniaus r. sav.", ["vilniaus r", "vilniaus raj", "avižien", "rieš", "nemėž", "rudamin", "pagir", "skaidišk", "šatrinink", "nemenčin", "maišiagal", "zujūn", "suderv", "bezdoni", "kalvel", "lavorišk", "marijampolio", "medinink", "paberž", "rukaini", "sužioni"]),
    ("Kauno m. sav.", ["kauno m", "kaune", "šilain", "eigul", "dainav", "aleksot", "žaliakaln", "petrašiūn", "panemun", "vilijampol", "šanc", "fred", "romain", "sargėn", "vaišvydav"]),
    ("Kauno r. sav.", ["kauno r", "kauno raj", "kaunų r", "garliav", "akademij", "domeikav", "ramuč", "ringaud", "noreikišk", "karmėlav", "raudondvar", "kulautuv", "vilkij", "ežerėl", "babt", "čekišk", "lapi", "neveron", "samyl", "taurakiem", "užliedž", "vandžiogal", "zapyšk"]),
    ("Klaipėdos m. sav.", ["klaipėdos m", "klaipėdoje", "melrag", "girul", "smiltyn"]),
    ("Klaipėdos r. sav.", ["klaipėdos r", "klaipėdos raj", "gargžd", "priekul", "dovil", "sendvar", "kretingal", "veiviržėn", "endriejav", "judrėn", "daupar", "agluonėn", "vėžaič"]),
    ("Šiaulių m. sav.", ["šiaulių m", "šiauliuose", "šiaurės m", "šiaurės sav", "gubernij", "medely", "rekyv"]),
    ("Šiaulių r. sav.", ["šiaulių r", "šiaulių raj", "kuršėn", "kuž", "ginkūn", "kair", "bubi", "gruzdž", "meškuič", "raudėn", "šakyn"]),
    ("Panevėžio m. sav.", ["panevėžio m", "panevėžyje"]),
    ("Panevėžio r. sav.", ["panevėžio r", "panevėžio raj", "ramygal", "krekenav", "naujamiest", "velž", "paįstr", "smilg", "miežišk", "raguv", "vadokl"]),
    ("Alytaus m. sav.", ["alytaus m", "alytuje"]),
    ("Alytaus r. sav.", ["alytaus r", "alytaus raj", "daug", "simn", "butrimon", "alov", "krokialauk", "miroslav", "nemunait", "pivašiūn", "pun"]),
    ("Marijampolės sav.", ["marijampol"]),
    ("Palangos m. sav.", ["palang", "šventoji", "šventosios", "nemirset"]),
    ("Neringos sav.", ["nering", "nid", "juodkrant", "preil", "pervalk"]),
    ("Druskininkų sav.", ["druskinink", "viečiūn", "leipaling"]),
    ("Birštono sav.", ["biršton"]),
    ("Visagino sav.", ["visagin"]),
    ("Elektrėnų sav.", ["elektrėn", "vievi"]),
    ("Kalvarijos sav.", ["kalvarij"]),
    ("Kazlų Rūdos sav.", ["kazlų rūd"]),
    ("Pagėgių sav.", ["pagėg"]),
    ("Rietavo sav.", ["rietav"]),
    ("Akmenės r. sav.", ["akmen", "naujoji akmen", "vent", "papil"]),
    ("Anykščių r. sav.", ["anykšč", "kavarsk", "troškūn"]),
    ("Biržų r. sav.", ["birž", "vabalnink"]),
    ("Ignalinos r. sav.", ["ignalin", "dūkšt"]),
    ("Jonavos r. sav.", ["jonav", "rukl", "užusal"]),
    ("Joniškio r. sav.", ["jonišk", "žagar"]),
    ("Jurbarko r. sav.", ["jurbark", "smalinink"]),
    ("Kaišiadorių r. sav.", ["kaišiador", "rumšišk", "žiežmar", "palomen", "guron"]),
    ("Kėdainių r. sav.", ["kėdain", "dotnuv", "josvain", "krak"]),
    ("Kelmės r. sav.", ["kelm", "tytuvėn", "užvent"]),
    ("Kretingos r. sav.", ["kreting", "salant", "darbėn", "vydmant"]),
    ("Kupiškio r. sav.", ["kupišk", "subač"]),
    ("Lazdijų r. sav.", ["lazdij", "veisiej"]),
    ("Mažeikių r. sav.", ["mažeik", "sed", "viekšn"]),
    ("Molėtų r. sav.", ["molėt", "giedraič"]),
    ("Pakruojo r. sav.", ["pakruoj", "linkuv"]),
    ("Pasvalio r. sav.", ["pasval", "joniškėl"]),
    ("Plungės r. sav.", ["plung", "platel", "kul"]),
    ("Prienų r. sav.", ["prien", "jiezn", "balbierišk"]),
    ("Radviliškio r. sav.", ["radvilišk", "šeduv", "baisogal"]),
    ("Raseinių r. sav.", ["rasein", "ariogal"]),
    ("Rokiškio r. sav.", ["rokišk", "obeli", "pandėl"]),
    ("Skuodo r. sav.", ["skuod", "mosėd"]),
    ("Šakių r. sav.", ["šak", "kudirkos naumiest", "gelgaudišk"]),
    ("Šalčininkų r. sav.", ["šalčinink", "eišišk", "baltosios vok"]),
    ("Šilalės r. sav.", ["šilal", "kvėdar", "laukuv"]),
    ("Šilutės r. sav.", ["šilut", "rusn", "švėkšn"]),
    ("Širvintų r. sav.", ["širvint", "kernav"]),
    ("Švenčionių r. sav.", ["švenčion", "pabrad"]),
    ("Tauragės r. sav.", ["taurag", "skaudvil"]),
    ("Telšių r. sav.", ["telš", "varn", "luok", "baltinink"]),
    ("Trakų r. sav.", ["trak", "lentvar", "rūdišk", "aukštadvar"]),
    ("Ukmergės r. sav.", ["ukmerg"]),
    ("Utenos r. sav.", ["uten"]),
    ("Varėnos r. sav.", ["varėn", "merkin"]),
    ("Vilkaviškio r. sav.", ["vilkavišk", "kybart", "virbal"]),
    ("Zarasų r. sav.", ["zaras", "duset"]),
]

def normalizuoti_savivaldybe(p):
    tekstas = f"{p.get('municipality', '')} {p.get('address', '')} {p.get('title', '')}".lower()
    for oficialus_pav, raktazodziai in SAVIVALDYBES_MAP:
        for kw in raktazodziai:
            if kw in tekstas:
                return oficialus_pav
    return "Kitos Lietuvos savivaldybės"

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
    tpdris_url = "".join(["https://", "tpdris.", "planuojustatau.", "lt", "/tpdris-ext/?form=TPDocumentFlowForm"])
    for p in sarasas:
        raw_loc = str(p.get("address") or p.get("title") or "")
        clean_loc = re.sub(r"(\.\.\.|žemės sklyp[oųa]s?|detaliojo plano.*|projektiniai pasiūlymai.*)", " ", raw_loc, flags=re.IGNORECASE).strip()
        muni_clean = str(p.get("municipality") or "").replace("Kitos Lietuvos savivaldybės", "").replace("m. sav.", "").replace("r. sav.", "rajonas").strip()
        q_str = ", ".join([x for x in [clean_loc[:80], muni_clean, "Lietuva"] if x])
        map_url = "".join(["https://", "://google.com", "/maps/search/?api=1&query=", quote(q_str)])
        kat_pav = normalizuoti_kategorija(p.get("category"))

        korteles.append(f"""
        <article class="project-card">
            <div>
                <div class="source-tag">Šaltinis: {p.get('source', 'TPDRIS')}</div>
                <div class="card-top">
                    <span class="cat-badge">{kat_pav}</span>
                    <span class="code-badge">{p.get('code', '')}</span>
                </div>
                <h2 class="project-title">{p.get('title', '')}</h2>
                <div class="project-loc">📍 {str(p.get('municipality', '')).rstrip(',;. ')} • {str(p.get('address', '')).rstrip(',;. ')}</div>
                <p class="project-summary">{p.get('summary', '')}</p>
            </div>
            <div class="card-footer">
                <div class="meta-row">
                    <span>📋 {p.get('stage', '')}</span>
                    <span>📅 {p.get('date', '')}</span>
                </div>
                <div class="action-links">
                    <a href="{map_url}" target="_blank" rel="noopener noreferrer" class="btn-link btn-map">🗺️ Vieta žemėlapyje</a>
                    <a href="{tpdris_url}" target="_blank" rel="noopener noreferrer" class="btn-link">📄 Registras ↗</a>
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
            <a href="../index.html" class="logo" style="text-decoration:none; color:white;">🏗️ Kas <span class="green">statoma</span> <span class="orange">Lietuvoje?</span></a>
            <div class="update-badge">Atnaujinta: {updated_at}</div>
        </div>
    </header>
    <main class="container">
        <section class="hero-box">
            <a href="../index.html" style="color:#f97316; text-decoration:none; font-size:0.85rem; font-weight:700;">← Grįžti į visos Lietuvos paiešką</a>
            <h1 class="hero-title" style="margin-top:10px;">{antraste}</h1>
            <p class="hero-sub" style="margin-bottom:0;">{santrauka}</p>
        </section>
        <div class="projects-grid">
            {"".join(korteles)}
        </div>
    </main>
    <footer class="footer">
        <div class="container">
            <p>Duomenų šaltiniai: Valstybinis teritorijų planavimo dokumentų registras (TPDRIS) ir IS Infostatyba.</p>
            <p style="margin-top: 8px;">Taip pat sekite: <a href="https://benzinas-lt.vercel.app" target="_blank" rel="noopener">Kuro kainos Lietuvoje</a> • <a href="https://ev-kainos-lt.vercel.app" target="_blank" rel="noopener">EV įkrovimo kainos</a></p>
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

    for senas_failas in glob.glob("savivaldybes/*.html") + glob.glob("paskirtis/*.html"):
        os.remove(senas_failas)

    pagal_sav = {}
    pagal_kat = {kat: [] for kat, _ in KATEGORIJOS_TVARKA}

    for p in projects:
        m = normalizuoti_savivaldybe(p)
        k = normalizuoti_kategorija(p.get("category"))
        p["municipality"] = m
        p["category"] = k
        pagal_sav.setdefault(m, []).append(p)
        pagal_kat[k].append(p)

    data["projects"] = projects
    with open("projects.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    sitemap_urls = [f"{BASE_URL}/"]
    sav_nuorodos = []
    kat_nuorodos = []

    for sav, sarasas in sorted(pagal_sav.items()):
        slug = slugify(sav)
        failas = f"savivaldybes/{slug}.html"
        sitemap_urls.append(f"{BASE_URL}/{failas}")
        sav_nuorodos.append(f'<a href="{failas}">{sav} ({len(sarasas)})</a>')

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

    for kat, failo_pav in KATEGORIJOS_TVARKA:
        sarasas = pagal_kat.get(kat, [])
        failas = f"paskirtis/{failo_pav}"
        sitemap_urls.append(f"{BASE_URL}/{failas}")
        kat_nuorodos.append(f'<a href="{failas}">{kat} ({len(sarasas)})</a>')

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

    schema_url = "".join(["http://", "www.sitemaps.org", "/schemas/sitemap/0.9"])
    xml_items = "\n".join([f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{today_iso}</lastmod>\n  </url>" for u in sitemap_urls])
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="{schema_url}">\n{xml_items}\n</urlset>\n')

    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")

    print(f"Sugeneruoti {len(pagal_sav)} oficialių savivaldybių ir {len(KATEGORIJOS_TVARKA)} paskirties puslapiai!")

if __name__ == "__main__":
    generuoti_seo()
