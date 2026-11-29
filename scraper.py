import os
import json
import time
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

TPDRIS_URL = "".join(["https://", "tpdris.", "planuojustatau.", "lt", "/tpdris-ext/?form=TPDocumentFlowForm"])
INFOSTATYBA_URL = "".join(["https://", "www.", "planuojustatau.", "lt", "/eptp/"])
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_BASE = "".join(["https://", "api.", "groq.", "com", "/openai/v1"])

def gauti_aktyvu_groq_modeli():
    try:
        r = requests.get(
            f"{GROQ_BASE}/models",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            timeout=15
        )
        if r.ok:
            visi = [m["id"] for m in r.json().get("data", [])]
            for pageidaujamas in ["allam-2-7b", "llama-3.1-8b", "gemma2-9b", "openai/gpt-oss-20b"]:
                for m in visi:
                    if pageidaujamas in m.lower():
                        print(f"Pasirinktas aktyvus Groq modelis: {m}")
                        return m
    except Exception as e:
        print("Nepavyko gauti modelių sąrašo:", e)
    return "allam-2-7b"

def gauti_duomenis_is_saltiniu():
    print("Paleidžiama naršyklė abiems šaltiniams...")
    tpdris_cells = []
    infostatyba_tekstas = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            locale="lt-LT",
            viewport={"width": 1920, "height": 1080}
        )
        page = context.new_page()

        try:
            page.goto(TPDRIS_URL, wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(3000)
            page.get_by_text("Viešinamų TPD paieška", exact=False).first.dispatch_event("click")
            page.wait_for_timeout(4000)
            page.get_by_text("Paskutinis", exact=True).first.dispatch_event("click")
            page.wait_for_timeout(4000)
            tpdris_cells = [c.strip() for c in page.locator("vaadin-grid-cell-content").all_inner_texts() if c.strip()]
            print(f"TPDRIS langelių: {len(tpdris_cells)}")
        except Exception as e:
            print("TPDRIS nuskaitymo pastaba:", e)

        try:
            page.goto(INFOSTATYBA_URL, wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(3000)
            nuoroda = page.get_by_text("Su statyba susijusių dokumentų paieška", exact=False).first
            if nuoroda.count() > 0:
                nuoroda.dispatch_event("click")
                page.wait_for_timeout(5000)
                ieskoti_btn = page.get_by_text("Ieškoti", exact=True).first
                if ieskoti_btn.count() > 0:
                    ieskoti_btn.dispatch_event("click")
                    page.wait_for_timeout(5000)
            infostatyba_tekstas = page.inner_text("body")
            print(f"Infostatyba teksto ilgis: {len(infostatyba_tekstas)}")
        except Exception as e:
            print("Infostatyba nuskaitymo pastaba:", e)

        browser.close()

    return tpdris_cells, infostatyba_tekstas

def kviesti_groq(modelis, prompt):
    try:
        r = requests.post(
            f"{GROQ_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": modelis,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "response_format": {"type": "json_object"}
            },
            timeout=45
        )
        if r.ok:
            data = r.json()
            choices = data.get("choices") or []
            if choices:
                pirmas = next(iter(choices), {})
                content = pirmas.get("message", {}).get("content", "")
                start = content.find("{")
                end = content.rfind("}") + 1
                if start != -1 and end > start:
                    parsed = json.loads(content[start:end])
                    return parsed.get("projects", [])
        else:
            print("Groq API klaida:", r.status_code, r.text[:200])
    except Exception as e:
        print("Klaida jungiantis prie Groq:", e)
    return []
    
def analizuoti_su_di(tpdris_cells, infostatyba_tekstas):
    if not GROQ_API_KEY:
        print("ĮSPĖJIMAS: Nerastas GROQ_API_KEY!")
        return []

    modelis = gauti_aktyvu_groq_modeli()
    visi_projektai = []

    instrukcija = (
        "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Kiekvienas masyvo elementas PRIVALO būti JSON objektas su šiais laukais:\n"
        "- 'code': dokumento ar projekto numeris (jei nėra, sugeneruok trumpą kodą pvz. 'IS-2026-01')\n"
        "- 'title': aiškus objekto pavadinimas lietuvių kalba\n"
        "- 'municipality': savivaldybė (pvz. 'Vilniaus m. sav.', 'Kauno m. sav.')\n"
        "- 'address': tikslus adresas, gatvė ar kaimas\n"
        "- 'category': viena iš: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
        "- 'stage': etapas ir būsena (pvz. 'Viešinamas projektinis pasiūlymas')\n"
        "- 'date': data YYYY-MM-DD\n"
        "- 'summary': 1-2 trumpi sakiniai gyventojui, kas čia bus statoma ar planuojama.\n\n"
    )

    dalys = [tpdris_cells[1:110], tpdris_cells[110:220]]
    for idx, dalis in enumerate(dalys):
        if not dalis:
            continue
        tekstas = "\n".join(dalis)[:2200]
        gauti = kviesti_groq(modelis, f"Iš TPDRIS registro lentelės ištrauk projektus.\n{instrukcija}Duomenys:\n{tekstas}")
        tvarkingi = [x for x in gauti if isinstance(x, dict) and x.get("title")]
        for x in tvarkingi:
            x["source"] = "TPDRIS"
        visi_projektai.extend(tvarkingi)
        print(f"TPDRIS dalis {idx + 1}: ištraukta {len(tvarkingi)} projektų")
        time.sleep(22)

    if len(infostatyba_tekstas.strip()) > 300:
        gauti_is = kviesti_groq(modelis, f"Iš Infostatyba viešinamų projektinių pasiūlymų puslapio ištrauk naujausius statybų projektus.\n{instrukcija}Duomenys:\n{infostatyba_tekstas[:2500]}")
        tvarkingi_is = [x for x in gauti_is if isinstance(x, dict) and x.get("title")]
        for x in tvarkingi_is:
            x["source"] = "Infostatyba"
        visi_projektai.extend(tvarkingi_is)
        print(f"Infostatyba: ištraukta {len(tvarkingi_is)} projektinių pasiūlymų")

    return visi_projektai

def main():
    tpdris_cells, infostatyba_tekstas = gauti_duomenis_is_saltiniu()
    nauji_projects = analizuoti_su_di(tpdris_cells, infostatyba_tekstas)
    if not nauji_projects:
        print("DI negrąžino rezultatų.")
        return

    esami_pagal_koda = {}
    if os.path.exists("projects.json"):
        try:
            with open("projects.json", "r", encoding="utf-8") as f:
                seni_duomenys = json.load(f)
                for p in seni_duomenys.get("projects", []):
                    if p.get("code"):
                        esami_pagal_koda[p["code"]] = p
        except Exception as e:
            print("Nepavyko perskaityti seno projects.json:", e)

    for p in nauji_projects:
        if p.get("code"):
            esami_pagal_koda[p["code"]] = p

    visi_projektai = list(esami_pagal_koda.values())
    visi_projektai.sort(key=lambda x: x.get("date", ""), reverse=True)

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_count": len(visi_projektai),
        "projects": visi_projektai
    }

    with open("projects.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Sėkmingai išsaugota {len(visi_projektai)} projektų į projects.json!")

if __name__ == "__main__":
    main()
