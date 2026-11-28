from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"

def nuskaityti_tpdris():
    print("Paleidžiama naršyklė...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            locale="lt-LT",
            viewport={"width": 1366, "height": 768}
        )
        page = context.new_page()
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(4000)

        print("Spaudžiama 'Viešinamų TPD paieška'...")
        page.get_by_text("Viešinamų TPD paieška", exact=False).first.click()
        page.wait_for_timeout(5000)

        tekstas = page.inner_text("body")
        print("--- TEKSTAS PO PASPAUDIMO ---")
        print(tekstas[:2000])

        # Bandome paspausti paieškos mygtuką, jei toks atsirado
        for zodis in ["Ieškoti", "Filtruoti", "Rodyti"]:
            btn = page.get_by_text(zodis, exact=True)
            if btn.count() > 0:
                print(f"Spaudžiamas mygtukas '{zodis}'...")
                btn.first.click()
                page.wait_for_timeout(6000)
                print("--- REZULTATŲ LENTELĖ ---")
                print(page.inner_text("body")[:3000])
                break

        browser.close()

if __name__ == "__main__":
    nuskaityti_tpdris()
