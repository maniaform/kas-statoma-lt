from playwright.sync_api import sync_playwright

URL = "https://" + "tpdris.planuojustatau.lt" + "/tpdris-ext/?form=TPDocumentFlowForm"

def testuoti_naujausius():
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

        # Spaudžiame ant 'Planavimo pradžios data' 2 kartus, kad surūšiuotų nuo naujausių
        data_col = page.get_by_text("Planavimo pradžios data", exact=True).first
        data_col.dispatch_event("click")
        page.wait_for_timeout(3000)
        data_col.dispatch_event("click")
        page.wait_for_timeout(4000)

        print("--- SURŪŠIUOTA NUO NAUJAUSIŲ ---")
        print(page.inner_text("body")[:2000])

        # Bandome paspausti ant pirmosios eilutės kodo (pvz. K-VT-... arba S-VT-...)
        cells = page.locator("vaadin-grid-cell-content").all_inner_texts()
        kodu_sarasas = [c.strip() for c in cells if "-VT-" in c or "-PD-" in c or "-BP-" in c]
        print("Rasti dokumentų kodai:", kodu_sarasas[:5])

        if kodu_sarasas:
            pirmas_kodas = kodu_sarasas[0]
            print(f"Atidaromas dokumentas: {pirmas_kodas}")
            page.get_by_text(pirmas_kodas, exact=True).first.dblclick()
            page.wait_for_timeout(5000)
            print("--- PILNA DOKUMENTO KORTELĖ ---")
            print(page.inner_text("body")[:3000])

        browser.close()

if __name__ == "__main__":
    testuoti_naujausius()
