import os
import json
import time
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_URL = "https://" + "://groq.com" + "/openai/v1/chat/completions"

def gauti_pilnus_irasus():
    print("Paleidžiama naršyklė...")
    raw_items = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            locale="lt-LT",
            viewport={"width": 1920, "height": 1080}
        )
        page = context.new_page()
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)

        page.get_by_text("Viešinamų TPD paieška", exact=False).first.dispatch_event("click")
        page.wait_for_timeout(4000)

        page.get_by_text("Paskutinis", exact=True).first.dispatch_event("click")
        page.wait_for_timeout(4000)

        # Nuskaitome visas eilučių reikšmes tiesiai iš paskutinio puslapio lentelės
        visas_tekstas = page.inner_text("body")
        dalys = visas_tekstas.split("Spausdinti")
        lenteles_tekstas = dalys[-1] if len(dalys) > 1 else visas_tekstas

        # Ištraukiame naujausių dokumentų kodus
        cells = [c.strip() for c in page.locator("vaadin-grid-cell-content").all_inner_texts() if c.strip()]
        kodai = []
        for c in cells:
            if any(pref in c for pref in ["-VT-", "-PD-", "-BP-", "-SP-"]) and len(c) < 25 and c not in kodai:
                kodai.append(c)

        naujausi_kodai = list(reversed(kodai[-12:]))
        print(f"Rasta naujausių kodų: {len(naujausi_kodai)}")

        # Greitai atidarome tik paskutinius 12 įrašų su griežtu 3 sek. limitu
        for kodas in naujausi_kodai:
            try:
                cell_el = page.get_by_text(kodas, exact=True).first
                cell_el.dblclick(timeout=3000, force=True)
                page.wait_for_timeout(1500)
                tekstas_po = page.inner_text("body")
                kortele = tekstas_po.split("Spausdinti")[-1][:2200]
                raw_items.append({"code": kodas, "raw_text": kortele})
                print(f"Nuskaityta kortelė: {kodas}")
            except Exception as e:
                print(f"Praleista kortelė {kodas}: {str(e)[:80]}")

        # Jei kortelių atidaryti nepavyko, perduodame visą lentelės tekstą bent jau iš bendro sąrašo
        if not raw_items:
            raw_items.append({"code": "SARASAS", "raw_text": lenteles_tekstas[:6000]})

        browser.close()
    return raw_items

def analizuoti_su_di(raw_items):
    if not GROQ_API_KEY:
        print("ĮSPĖJIMAS: Nerastas GROQ_API_KEY!")
        return []

    rezultatai = []
    for i in range(0, len(raw_items), 4):
        grupe = raw_items[i:i+4]
        prompt = (
            "Tu esi Lietuvos teritorijų planavimo ir statybų duomenų analitikas. "
            "Iš pateiktų valstybinio registro (TPDRIS) tekstų ištrauk informaciją apie naujausius 2026 m. projektus. "
            "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Kiekvienas elementas privalo turėti šiuos laukus:\n"
            "- 'code': dokumento numeris (pvz. 'K-VT-13-26-1852')\n"
            "- 'title': aiškus objekto pavadinimas lietuvių kalba\n"
            "- 'municipality': savivaldybė (pvz. 'Vilniaus m. sav.', 'Vilniaus r. sav.', 'Kauno m. sav.', 'Telšių r. sav.' ir pan.)\n"
            "- 'address': tikslus adresas, kaimas, gatvė ar mikrorajonas paieškai žemėlapyje\n"
            "- 'category': viena iš šių 4 kategorijų: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
            "- 'stage': planavimo etapas ir būsena (pvz. 'Parengiamasis etapas • Vykstantis')\n"
            "- 'date': data formatu YYYY-MM-DD\n"
            "- 'summary': 2 aiškūs sakiniai gyventojui, kas šioje vietoje planuojama keisti ar statyti.\n\n"
            f"Duomenys:\n{json.dumps(grupe, ensure_ascii=False)}"
        )

        try:
            r = requests.post(
                GROQ_URL,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"}
                },
                timeout=30
            )
            if r.ok:
                content = r.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                rezultatai.extend(parsed.get("projects", []))
                print(f"DI apdorojo grupę {i//4 + 1}")
            else:
                print("Groq API klaida:", r.status_code, r.text[:200])
        except Exception as e:
            print("Klaida jungiantis prie Groq:", e)
        time.sleep(1)

    return rezultatai

def main():
    raw_items = gauti_pilnus_irasus()
    projects = analizuoti_su_di(raw_items)
    if not projects:
        print("DI negrąžino rezultatų.")
        return

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_count": len(projects),
        "projects": projects
    }

    with open("projects.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Sėkmingai išsaugota {len(projects)} projektų į projects.json!")

if __name__ == "__main__":
    main()
