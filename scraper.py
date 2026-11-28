import os
import json
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"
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
            # Ieškome galingiausio aktyvaus teksto modelio
            for prioritetas in ["llama-3.3-70b", "llama-3.1-70b", "llama3-70b", "qwen", "llama-3.1-8b", "gemma", "mixtral"]:
                for m in modeliai:
                    if prioritetas in m.lower() and "whisper" not in m.lower() and "guard" not in m.lower():
                        print(f"Pasirinktas aktyvus Groq modelis: {m}")
                        return modeliai[0]
            if modeliai:
                return modeliai
    except Exception as e:
        print("Nepavyko gauti modelių sąrašo:", e)
    return "llama-3.1-8b-instant"

def gauti_naujausiu_lenteles_teksta():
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

    tekstas = "\n".join(cells)
    print(f"Nuskaityta lentelės langelių: {len(cells)}, teksto ilgis: {len(tekstas)}")
    return tekstas

def analizuoti_su_di(lenteles_tekstas):
    if not GROQ_API_KEY:
        print("ĮSPĖJIMAS: Nerastas GROQ_API_KEY!")
        return []

    modelis = gauti_aktyvu_groq_modeli()

    prompt = (
        "Tu esi Lietuvos teritorijų planavimo ir statybų duomenų analitikas. "
        "Iš pateiktos valstybinio registro (TPDRIS) paskutinio puslapio lentelės ištrauk 25 naujausius projektus (nuo naujausios datos į senesnę). "
        "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Kiekvienas elementas privalo turėti šiuos laukus:\n"
        "- 'code': dokumento numeris (pvz. 'K-VT-52-26-1883')\n"
        "- 'title': aiškus objekto pavadinimas lietuvių kalba (išplėsk trumpinius, pvz. 'žem.' -> 'žemės sklypo', 'detalioj...' -> 'detaliojo plano rengimas')\n"
        "- 'municipality': tiksli savivaldybė (pvz. 'Vilniaus m. sav.', 'Vilniaus r. sav.', 'Kauno m. sav.', 'Telšių r. sav.', 'Kaišiadorių r. sav.' ir pan.)\n"
        "- 'address': tikslus adresas, kaimas, gatvė ar mikrorajonas paieškai žemėlapyje\n"
        "- 'category': viena iš šių 4 kategorijų: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
        "- 'stage': planavimo etapas ir būsena (pvz. 'Parengiamasis etapas • Vykstantis')\n"
        "- 'date': data formatu YYYY-MM-DD\n"
        "- 'summary': 2 aiškūs, informatyvūs sakiniai gyventojui, kas šioje vietoje planuojama keisti ar statyti.\n\n"
        f"Lentelės duomenys:\n{lenteles_tekstas[:14000]}"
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
            return parsed.get("projects", [])
        else:
            print("Groq API klaida:", r.status_code, r.text[:300])
    except Exception as e:
        print("Klaida jungiantis prie Groq:", e)

    return []

def main():
    tekstas = gauti_naujausiu_lenteles_teksta()
    if not tekstas:
        print("Nepavyko nuskaityti lentelės.")
        return

    projects = analizuoti_su_di(tekstas)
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
