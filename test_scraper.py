import json
from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"

def nuskaityti_tpdris():
    print("Paleidžiama naršyklė su slapukais...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            locale="lt-LT"
        )
        page = context.new_page()
        print("Atidaromas puslapis:", URL)
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(5000)

        # Patikriname, ar nematome slapukų klaidos
        tekstas = page.inner_text("body")
        print("Puslapio pavadinimas:", page.title())
        print("Teksto ilgis:", len(tekstas))
        print("Pirmieji 800 simbolių:\n", tekstas[:800])

        # Bandome rasti ir paspausti paieškos mygtuką, jei duomenys dar neužkrauti
        try:
            mygtukas = page.get_by_text("Ieškoti", exact=False).first
            if mygtukas.is_visible():
                print("Spaudžiamas mygtukas 'Ieškoti'...")
                mygtukas.click()
                page.wait_for_timeout(5000)
                tekstas_po = page.inner_text("body")
                print("Tekstas po paieškos (pirmieji 1500 simbolių):\n", tekstas_po[:1500])
        except Exception as e:
            print("Mygtuko paspaudimo pastaba:", e)

        browser.close()

if __name__ == "__main__":
    nuskaityti_tpdris()
