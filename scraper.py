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

def gauti_detalius_duomenis():
    print("Paleidžiama naršyklė abiems šaltiniams...")
    tpdris_korteles = []
    tpdris_sarasas = ""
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

            cells = [c.strip() for c in page.locator("vaadin-grid-cell-content").all_inner_texts() if c.strip()]
            tpdris_sarasas = "\n".join(cells)

            kodai = []
            for c in cells:
                if any(pref in c for pref in ["-VT-", "-PD-", "-BP-", "-SP-"]) and len(c) < 25 and c not in kodai:
                    kodai.append(c)

            naujausi = list(reversed(kodai[-12:]))
            print(f"Bandome atidaryti detalias korteles ({len(naujausi)} vnt.)...")

            for kodas in naujausi:
                try:
                    el = page.get_by_text(kodas, exact=True).first
                    el.dblclick(timeout=2500, force=True)
                    page.wait_for_timeout(1200)
                    visas = page.inner_text("body")
                    dalys = visas.split("Spausdinti")
                    korteles_txt = dalys[-1][:2000] if len(dalys) > 1 else visas[-2000:]
                    tpdris_korteles.append(f"KODAS: {kodas}\n{korteles_txt}")
                except Exception:
                    pass
            print(f"Sėkmingai atidaryta detalių kortelių: {len(tpdris_korteles)}")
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

    return tpdris_korteles, tpdris_sarasas, infostatyba_tekstas

def kviesti_groq(modelis, prompt):
    try:
        r = requests.post(
            f"{GROQ_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": modelis,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.15,
                "max_tokens": 1800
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
                if start != -1:
                    parsed, _ = json.JSONDecoder().raw_decode(content, start)
                    return parsed.get("projects", [])
        else:
            print("Groq API klaida:", r.status_code, r.text[:200])
    except Exception as e:
        print("Klaida jungiantis prie Groq:", e)
    return []

    visi_projektai = []

    instrukcija = (
        "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Kiekvienas elementas PRIVALO būti JSON objektas su šiais laukais:\n"
        "- 'code': dokumento ar projekto numeris\n"
        "- 'title': trumpas, aiškus objekto esmės pavadinimas lietuvių kalba BE kadastrinio numerio ir BE savivaldybės dubliavimo (gali būti išskirtinė detalė, pvz. 'prie Neries')\n"
        "- 'municipality': savivaldybė (pvz. 'Vilniaus m. sav.', 'Kauno m. sav.')\n"
        "- 'address': tikslus adresas, gatvė, kaimas ar mikrorajonas ir kadastrinis numeris (jei yra)\n"
        "- 'category': viena iš: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
        "- 'stage': etapas ir būsena\n"
        "- 'date': data YYYY-MM-DD\n"
        "- 'summary': išsamus 4–5 sakinių aprašymas gyventojui apie tai, kas tiksliai planuojama šioje vietoje, kokia objekto paskirtis, kokie pokyčiai numatomi kaimynystėje ir koks dabartinis projekto etapas.\n"
        "- 'details': išsami struktūrizuota santrauka iššokančiam langui (6–8 sakiniai: nurodyk tikslų dokumento kodą, planavimo tikslus, galimus institucijų reikalavimus ar derinimų eigą, svarbias datas bei ką tai reiškia vietos gyventojams).\n\n"
    )

    if tpdris_korteles:
        for i in range(0, min(len(tpdris_korteles), 9), 3):
            blokas = "\n---\n".join(tpdris_korteles[i:i+3])[:2600]
            gauti = kviesti_groq(modelis, f"Iš TPDRIS detalių kortelių suformuok išsamius aprašymus.\n{instrukcija}Duomenys:\n{blokas}")
            tvarkingi = [x for x in gauti if isinstance(x, dict) and x.get("title")]
            for x in tvarkingi:
                x["source"] = "TPDRIS"
            visi_projektai.extend(tvarkingi)
            print(f"TPDRIS detalios kortelės (grupė {i//3 + 1}): {len(tvarkingi)} vnt.")
            time.sleep(22)
    elif tpdris_sarasas:
        gauti = kviesti_groq(modelis, f"Iš TPDRIS lentelės suformuok išsamius projektų aprašymus.\n{instrukcija}Duomenys:\n{tpdris_sarasas[:2400]}")
        tvarkingi = [x for x in gauti if isinstance(x, dict) and x.get("title")]
        for x in tvarkingi:
            x["source"] = "TPDRIS"
        visi_projektai.extend(tvarkingi)
        time.sleep(22)

    if len(infostatyba_tekstas.strip()) > 300:
        gauti_is = kviesti_groq(modelis, f"Iš Infostatyba dokumentų paieškos puslapio ištrauk naujausius statybų projektus.\n{instrukcija}Duomenys:\n{infostatyba_tekstas[:2500]}")
        tvarkingi_is = [x for x in gauti_is if isinstance(x, dict) and x.get("title")]
        for x in tvarkingi_is:
            x["source"] = "Infostatyba"
        visi_projektai.extend(tvarkingi_is)
        print(f"Infostatyba: ištraukta {len(tvarkingi_is)} projektų")
        time.sleep(22)

    return visi_projektai

def analizuoti_su_di(tpdris_korteles, tpdris_sarasas, infostatyba_tekstas, modelis):
    if not GROQ_API_KEY:
        print("ĮSPĖJIMAS: Nerastas GROQ_API_KEY!")
        return []

    visi_projektai = []

    instrukcija = (
        "Grąžink TIK validų JSON objektą su raktu 'projects' (masyvas). Kiekvienas elementas PRIVALO būti JSON objektas su šiais laukais:\n"
        "- 'code': dokumento ar projekto numeris\n"
        "- 'title': trumpas, aiškus objekto esmės pavadinimas lietuvių kalba BE kadastrinio numerio ir BE savivaldybės dubliavimo\n"
        "- 'municipality': savivaldybė (pvz. 'Vilniaus m. sav.', 'Kauno m. sav.')\n"
        "- 'address': tikslus adresas, gatvė, kaimas ar mikrorajonas ir kadastrinis numeris (jei yra)\n"
        "- 'category': viena iš: 'Daugiabučiai ir kvartalai', 'Komerciniai ir pramoniniai', 'Keliai ir infrastruktūra', 'Sklypų planavimas'\n"
        "- 'stage': etapas ir būsena\n"
        "- 'date': data YYYY-MM-DD\n"
        "- 'summary': išsamus 4–5 sakinių aprašymas gyventojui apie tai, kas tiksliai planuojama šioje vietoje, kokia objekto paskirtis, kokie pokyčiai numatomi kaimynystėje ir koks dabartinis projekto etapas.\n"
        "- 'details': išsami struktūrizuota santrauka iššokančiam langui (6–8 sakiniai).\n\n"
    )

    if tpdris_korteles:
        for i in range(0, min(len(tpdris_korteles), 6), 2):
            blokas = "\n---\n".join(tpdris_korteles[i:i+2])[:2200]
            gauti = kviesti_groq(modelis, f"Iš TPDRIS detalių kortelių suformuok išsamius aprašymus.\n{instrukcija}Duomenys:\n{blokas}")
            tvarkingi = [x for x in gauti if isinstance(x, dict) and x.get("title")]
            for x in tvarkingi:
                x["source"] = "TPDRIS"
            visi_projektai.extend(tvarkingi)
            time.sleep(16)
    elif tpdris_sarasas:
        gauti = kviesti_groq(modelis, f"Iš TPDRIS lentelės suformuok išsamius projektų aprašymus.\n{instrukcija}Duomenys:\n{tpdris_sarasas[:2200]}")
        tvarkingi = [x for x in gauti if isinstance(x, dict) and x.get("title")]
        for x in tvarkingi:
            x["source"] = "TPDRIS"
        visi_projektai.extend(tvarkingi)
        time.sleep(16)

    if len(infostatyba_tekstas.strip()) > 300:
        gauti_is = kviesti_groq(modelis, f"Iš Infostatyba dokumentų paieškos puslapio ištrauk naujausius statybų projektus.\n{instrukcija}Duomenys:\n{infostatyba_tekstas[:2200]}")
        tvarkingi_is = [x for x in gauti_is if isinstance(x, dict) and x.get("title")]
        for x in tvarkingi_is:
            x["source"] = "Infostatyba"
        visi_projektai.extend(tvarkingi_is)
        print(f"Infostatyba: ištraukta {len(tvarkingi_is)} projektų")
        time.sleep(16)

    return visi_projektai

def praturtinti_esamus(visi_projektai, modelis):
    truksta = [p for p in visi_projektai if len((p.get("summary") or "").strip()) < 220 or len((p.get("details") or "").strip()) < 250]
    if not truksta:
        print("Visi projektai jau turi išsamius aprašymus!")
        return visi_projektai

    print(f"Rasta {len(truksta)} projektų su trumpais aprašymais. Praturtiname 12 vnt. (po 2)...")
    pagal_koda = {p["code"]: p for p in visi_projektai if p.get("code")}

    for i in range(0, min(len(truksta), 12), 2):
        grupe = truksta[i:i+2]
        prompt = (
            "Atnaujink šiuos 2 Lietuvos statybų/planavimo projektus. Grąžink TIK JSON objektą su raktu 'projects' (masyvas). "
            "Kiekvienam objektui grąžink:\n"
            "- 'code': tas pats dokumento kodas\n"
            "- 'title': trumpas, aiškus objekto esmės pavadinimas BE jokių kadastrinių numerių ir BE savivaldybės dubliavimo (gali būti išskirtinė detalė, pvz. 'prie Neries')\n"
            "- 'address': tikslus adresas ir kadastrinis numeris (jei yra)\n"
            "- 'summary': išsamus 4–5 sakinių aprašymas gyventojui, kas tiksliai planuojama, kokia objekto paskirtis ir kokie pokyčiai numatomi kaimynystėje\n"
            "- 'details': išsami 6–7 sakinių detalios kortelės santrauka su visomis žinomomis detalėmis, planavimo etapu ir procedūromis.\n\n"
            f"Projektai:\n{json.dumps(grupe, ensure_ascii=False)}"
        )
        atnaujinti = kviesti_groq(modelis, prompt)
        sekmingi = 0
        for item in atnaujinti:
            if isinstance(item, dict) and item.get("code") in pagal_koda:
                k = item["code"]
                if item.get("title"):
                    pagal_koda[k]["title"] = item["title"]
                if item.get("address"):
                    pagal_koda[k]["address"] = item["address"]
                if item.get("summary"):
                    pagal_koda[k]["summary"] = item["summary"]
                if item.get("details"):
                    pagal_koda[k]["details"] = item["details"]
                sekmingi += 1
        print(f"Grupė {i//2 + 1}: sėkmingai praturtinta {sekmingi} vnt.")
        time.sleep(16)

    return list(pagal_koda.values())

def main():
    modelis = gauti_aktyvu_groq_modeli()
    tpdris_korteles, tpdris_sarasas, infostatyba_tekstas = gauti_detalius_duomenis()
    nauji_projects = analizuoti_su_di(tpdris_korteles, tpdris_sarasas, infostatyba_tekstas, modelis)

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
    if not visi_projektai:
        print("Nepavyko surinkti jokių projektų.")
        return

    visi_projektai = praturtinti_esamus(visi_projektai, modelis)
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
    
