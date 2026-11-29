import os
import json
import time
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

URL = "".join(["https://", "tpdris.", "planuojustatau.", "lt", "/tpdris-ext/?form=TPDocumentFlowForm"])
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
            modeliai = [m["id"] for m in r.json().get("data", [])]
            # Pirmenybę teikiame greitiems modeliams su aukštu TPM limitu
            for prioritetas in ["llama-3.1-8b", "llama3-8b", "gemma2-9b", "qwen", "llama-3.3-70b"]:
                for m in modeliai:
                    if prioritetas in m.lower() and "whisper" not in m.lower() and "guard" not in m.lower() and "safeguard" not in m.lower():
                        print(f"Pasirinktas aktyvus Groq modelis: {m}")
                        return m
            if modeliai:
                return modeliai[0]
    except Exception as e:
        print("Nepavyko gauti modelių sąrašo:", e)
    return "llama-3.1-8b-instant"

def gauti_naujausiu_lenteles_langelius():
    print("Paleidžiama naršyklė...")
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

        cells = [c.strip() for c in page.locator("vaadin-grid-cell-content").all_inner_texts() if c.strip()]
        browser.close()

    print(f"Nuskaityta lentelės langelių: {len(cells)}")
    return cells

def analizuoti_su_di(cells):
    if not GROQ_API_KEY:
        print("ĮSPĖJIMAS: Nerastas GROQ_API_KEY!")
        return []

    modelis = gauti_aktyvu_groq_modeli()
    visi_projektai = []

    # Padalijame langelius į 2 dalis (po ~150 langelių), kad neviršytume 2000 TPM limito
    dalys = [cells[1:160], cells[160:]]

    for idx, dalis in enumerate(dalys):
        if not dalis:
            continue
        tekstas = "\n".join(dalis)
        prompt = (
            "Iš pateiktos Lietuvos teritorijų planavimo registro (TPDRIS) lentelės ištrauk naujausius projektus. "
            "Grąžink TIK JSON objektą su raktu 'projects' (masyvas). Laukai kiekvienam objektui:\n"
            "- 'code': dokumento numeris (pvz. 'K-VT-52-26-1883')\n"
            "- 'title': aiškus objekto pavadinimas lietuvių kalba\n"
            "- 'municipality': savivaldybė (pvz. 'Vilniaus m. sav.', 'Vilniaus r. sav.', 'Kauno m. sav.', 'Telšių r. sav.' ir pan.)\n"
            "- 'address': adresas, kaimas, gatvė ar mikrorajonas\n"
            "- 'category': viena iš: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
            "- 'stage': etapas ir būsena (pvz. 'Parengiamasis etapas • Vykstantis')\n"
            "- 'date': data YYYY-MM-DD\n"
            "- 'summary': 2 aiškūs sakiniai gyventojui, kas čia planuojama.\n\n"
            f"Duomenys:\n{tekstas[:3200]}"
        )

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
                content = r.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                gauti = parsed.get("projects", [])
                visi_projektai.extend(gauti)
                print(f"Dalis {idx + 1}: DI ištraukė {len(gauti)} projektų")
            else:
                print(f"Groq API klaida (dalis {idx + 1}):", r.status_code, r.text[:250])
        except Exception as e:
            print(f"Klaida jungiantis prie Groq (dalis {idx + 1}):", e)

        if idx == 0:
            time.sleep(15)

    # Surūšiuojame nuo naujausios datos į senesnę
    visi_projektai.sort(key=lambda x: x.get("date", ""), reverse=True)
    return visi_projektai

def main():
    cells = gauti_naujausiu_lenteles_langelius()
    if not cells:
        print("Nepavyko nuskaityti lentelės.")
        return

    nauji_projects = analizuoti_su_di(cells)
    if not nauji_projects:
        print("DI negrąžino rezultatų.")
        return

    # Nuskaitome jau esamą projects.json istoriją, kad neprarastume ankstesnių projektų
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

    # Atnaujiname arba pridedame naujus projektus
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
