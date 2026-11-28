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
        page.wait_for_timeout(5000)

        page.get_by_text("Paskutinis", exact=True).first.dispatch_event("click")
        page.wait_for_timeout(5000)

        # Ištraukiame visus matomus dokumentų numerius (pvz. S-VT-78-26-1829, K-VT-13-26-1852)
        cells = [c.strip() for c in page.locator("vaadin-grid-cell-content").all_inner_texts() if c.strip()]
        kodai = []
        for c in cells:
            if any(pref in c for pref in ["-VT-", "-PD-", "-BP-", "-SP-"]) and len(c) < 25 and c not in kodai:
                kodai.append(c)

        # Imame paskutinius 25 naujausius dokumentus (nuo pačios apačios į viršų)
        naujausi_kodai = list(reversed(kodai[-25:]))
        print(f"Rasta naujausių dokumentų kodų: {len(naujausi_kodai)}")

        for kodas in naujausi_kodai:
            try:
                cell_el = page.get_by_text(kodas, exact=True).first
                cell_el.scroll_into_view_if_needed()
                cell_el.dblclick()
                page.wait_for_timeout(2000)

                # Skaitome atsidariusios kortelės tekstą
                visas_tekstas = page.inner_text("body")
                # Atkerpame dalį po lentelės, kur atsidaro detalios kortelės laukai
                dalys = visas_tekstas.split("Spausdinti")
                korteles_tekstas = dalys[-1][:2500] if len(dalys) > 1 else visas_tekstas[-2500:]

                raw_items.append({
                    "code": kodas,
                    "raw_text": korteles_tekstas
                })
                print(f"Nuskaityta kortelė: {kodas}")
            except Exception as e:
                print(f"Nepavyko atidaryti {kodas}: {e}")

        browser.close()
    return raw_items

def analizuoti_su_di(raw_items):
    if not GROQ_API_KEY:
        print("ĮSPĖJIMAS: Nerastas GROQ_API_KEY!")
        return []

    rezultatai = []
    # Apdorojame po 5 įrašus vienoje užklausoje, kad neviršytume žetonų limito
    for i in range(0, len(raw_items), 5):
        grupe = raw_items[i:i+5]
        prompt = (
            "Tu esi Lietuvos teritorijų planavimo ir statybų duomenų analitikas. "
            "Iš pateiktų neapdorotų valstybinio registro (TPDRIS) kortelių tekstų ištrauk tikslią informaciją kiekvienam dokumentui. "
            "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Kiekvienas elementas privalo turėti šiuos tikslius laukus:\n"
            "- 'code': dokumento numeris (pvz. 'K-VT-13-26-1852')\n"
            "- 'title': trumpas, aiškus, pilnas objekto pavadinimas lietuvių kalba (be trumpinimų)\n"
            "- 'municipality': tiksli savivaldybė (pvz. 'Vilniaus m. sav.', 'Vilniaus r. sav.', 'Kauno m. sav.', 'Telšių r. sav.' ir pan.)\n"
            "- 'address': tikslus adresas, kaimas, gatvė ar mikrorajonas paieškai žemėlapyje\n"
            "- 'category': viena iš šių 4 kategorijų: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
            "- 'stage': planavimo etapas ir būsena (pvz. 'Parengiamasis etapas • Vykstantis')\n"
            "- 'date': data formatu YYYY-MM-DD\n"
            "- 'summary': 2 aiškūs, žmogiški sakiniai gyventojui, kas tiksliai šioje vietoje planuojama keisti ar statyti.\n\n"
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
                timeout=45
            )
            if r.ok:
                content = r.json()["choices"]["message"]["content"]
                parsed = json.loads(content)
                rezultatai.extend(parsed.get("projects", []))
                print(f"DI apdorojo grupę {i//5 + 1}")
            else:
                print("Groq API klaida:", r.status_code, r.text[:300])
        except Exception as e:
            print("Klaida jungiantis prie Groq:", e)
        time.sleep(2)

    return rezultatai

def main():
    raw_items = gauti_pilnus_irasus()
    if not raw_items:
        print("Nepavyko surinkti įrašų.")
        return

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
