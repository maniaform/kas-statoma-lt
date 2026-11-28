from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"

def testuoti_2026():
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

        # Spaudžiame mygtuką 'Paskutinis', kad nukeltų į naujausius 2026 m. įrašus
        print("Spaudžiamas mygtukas 'Paskutinis'...")
        page.get_by_text("Paskutinis", exact=True).first.dispatch_event("click")
        page.wait_for_timeout(5000)

        print("--- PASKUTINIO PUSLAPIO (2026 M.) ĮRAŠAI ---")
        print(page.inner_text("body")[:3000])

        # Pažiūrime, kaip atrodo pilnos vienos eilutės langeliai (vaadin-grid-cell-content)
        cells = [c.strip() for c in page.locator("vaadin-grid-cell-content").all_inner_texts() if c.strip()]
        print("--- PIRMI 30 LENTELĖS LANGELIŲ ---")
        for idx, c in enumerate(cells[:30]):
            print(f"{idx}: {c}")

        browser.close()

if __name__ == "__main__":
    testuoti_2026()
