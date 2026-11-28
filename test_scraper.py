from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"

def nuskaityti_tpdris():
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
        page.wait_for_timeout(4000)

        print("Spaudžiama 'Viešinamų TPD paieška' per JS...")
        el = page.get_by_text("Viešinamų TPD paieška", exact=False).first
        el.dispatch_event("click")
        page.wait_for_timeout(6000)

        print("--- TEKSTAS PO PASPAUDIMO ---")
        print(page.inner_text("body")[:2000])

        # Ieškome visų matomų mygtukų puslapyje
        mygtukai = page.locator("vaadin-button, button").all_inner_texts()
        print("Matomi mygtukai:", mygtukai)

        for zodis in ["Ieškoti", "Filtruoti", "Rodyti"]:
            btn = page.get_by_text(zodis, exact=False)
            if btn.count() > 0:
                print(f"Spaudžiamas mygtukas '{zodis}'...")
                btn.first.dispatch_event("click")
                page.wait_for_timeout(6000)
                print("--- REZULTATŲ LENTELĖ ---")
                print(page.inner_text("body")[:3000])
                break

        browser.close()

if __name__ == "__main__":
    nuskaityti_tpdris()
