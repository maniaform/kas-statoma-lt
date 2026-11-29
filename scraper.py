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
            visi = [m["id"] for m in r.json().get("data", [])]
            print("Prieinami Groq modeliai paskyroje:", visi)
            # Atfiltruojame tik pokalbių/teksto modelius (be garso whisper ir apsaugos guard modelių)
            teksto_modeliai = [
                m for m in visi
                if not any(x in m.lower() for x in ["whisper", "guard", "safeguard", "tts", "vision", "embed"])
            ]
            if teksto_modeliai:
                # Pirmenybę teikiame mažesniems/greitesniems modeliams (8b, 7b, 9b, 20b), kad neviršytume limitų
                for dydis in ["8b", "9b", "7b", "14b", "20b", "32b", "70b"]:
                    for m in teksto_modeliai:
                        if dydis in m.lower():
                            print(f"Pasirinktas aktyvus Groq modelis: {m}")
                            return m
                print(f"Pasirinktas pirmas aktyvus modelis: {teksto_modeliai[0]}")
                return teksto_modeliai[0]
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

    # Padalijame langelius į 3 mažas dalis (po ~105 langelius), kad neviršytume jokių OTPM/TPM limitų
    dalys = [cells[1:108], cells[108:215], cells[215:]]

    for idx, dalis in enumerate(dalys):
        if not dalis:
            continue
        tekstas = "\n".join(dalis)
        prompt = (
            "Iš pateiktos Lietuvos teritorijų planavimo registro (TPDRIS) lentelės ištrauk visus projektus. "
            "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Laukai kiekvienam objektui:\n"
            "- 'code': dokumento numeris (pvz. 'K-VT-52-26-1883')\n"
            "- 'title': aiškus objekto pavadinimas lietuvių kalba\n"
            "- 'municipality': savivaldybė (pvz. 'Vilniaus m. sav.', 'Vilniaus r. sav.', 'Kauno m. sav.', 'Telšių r. sav.' ir pan.)\n"
            "- 'address': adresas, kaimas, gatvė ar mikrorajonas\n"
            "- 'category': viena iš: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
            "- 'stage': etapas ir būsena (pvz. 'Parengiamasis etapas • Vykstantis')\n"
            "- 'date': data YYYY-MM-DD\n"
            "- 'summary': 1-2 trumpi sakiniai gyventojui, kas čia planuojama.\n\n"
            f"Duomenys:\n{tekstas[:2200]}"
        )

        try:
            r = requests.post(
                f"{GROQ_BASE}/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": modelis,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                },
                timeout=45
            )
            if r.ok:
                content = r.json()["choices"][0]["message"]["content"]
                start = content.find("{")
                end = content.rfind("}") + 1
                parsed = json.loads(content[start:end]) if start != -1 else {}
                gauti = parsed.get("projects", [])
                visi_projektai.extend(gauti)
                print(f"Dalis {idx + 1}: DI ištraukė {len(gauti)} projektų")
            else:
                print(f"Groq API klaida (dalis {idx + 1}):", r.status_code, r.text[:250])
        except Exception as e:
            print(f"Klaida jungiantis prie Groq (dalis {idx + 1}):", e)

        if idx < 2:
            time.sleep(30)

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
