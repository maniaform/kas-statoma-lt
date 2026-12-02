import os
import json
import requests

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API_URL = "".join(["https://", "api.", "telegram.", "org", "/bot", BOT_TOKEN])
SUBS_FILE = "subscribers.json"
SENT_FILE = "sent_projects.json"
PROJECTS_FILE = "projects.json"
SITE_URL = "".join(["https://", "kas-statoma-lt-mu.", "vercel.", "app"])

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def norm_lt(text):
    lt_map = str.maketrans("ąčęėįšųūžĄČĘĖĮŠŲŪŽ", "aceeisuuzACEEISUUZ")
    return " ".join(text.translate(lt_map).lower().replace("_", " ").replace(".", " ").split())

def send_msg(chat_id, text):
    klaviatura = {
        "keyboard": [
            [{"text": "🇱🇹 Visa Lietuva"}, {"text": "📍 Vilniaus m. sav."}],
            [{"text": "📍 Kauno m. sav."}, {"text": "📍 Klaipėdos m. sav."}],
            [{"text": "📍 Vilniaus r. sav."}, {"text": "🛑 Sustabdyti (/stop)"}]
        ],
        "resize_keyboard": True
    }
    try:
        r = requests.post(
            f"{API_URL}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": klaviatura
            },
            timeout=15
        )
        if not r.ok:
            print(f"Telegram API klaida siunčiant {chat_id}:", r.text)
    except Exception as e:
        print(f"Klaida siunčiant į {chat_id}:", e)

def main():
    if not BOT_TOKEN:
        print("Nerastas TELEGRAM_BOT_TOKEN. Praleidžiama.")
        return

    subs = load_json(SUBS_FILE, {})
    sent_codes = set(load_json(SENT_FILE, []))
    projects_data = load_json(PROJECTS_FILE, {})
    projects = projects_data.get("projects", [])

    # 1. Patikriname naujus vartotojus ir jų pasirinktas savivaldybes
    last_update_id = 0
    try:
        r = requests.get(f"{API_URL}/getUpdates", timeout=15)
        if r.ok:
            for upd in r.json().get("result", []):
                last_update_id = max(last_update_id, upd.get("update_id", 0))
                msg = upd.get("message", {})
                chat_id = str(msg.get("chat", {}).get("id", ""))
                text = (msg.get("text") or "").strip()

                if not chat_id:
                    continue

                if text in ["/stop", "🛑 Sustabdyti (/stop)"]:
                    if chat_id in subs:
                        del subs[chat_id]
                    send_msg(chat_id, "🛑 Prenumerata sustabdyta. Pranešimų apie statybas nebegausite.")
                    continue

                # Nustatome pasirinktą savivaldybę tiek iš /start nuorodos, tiek iš tiesioginio teksto/mygtuko
                pasirinkimas = None
                if text.startswith("/start"):
                    parts = text.split(maxsplit=1)
                    param = parts[-1].strip() if len(parts) > 1 else "ALL"
                    pasirinkimas = "ALL" if param == "ALL" else param.replace("_", " ")
                elif "visa lietuva" in norm_lt(text) or text.lower() == "all":
                    pasirinkimas = "ALL"
                elif len(text) >= 4 and not text.startswith("/"):
                    pasirinkimas = text.replace("📍", "").strip()

                if pasirinkimas:
                    subs[chat_id] = pasirinkimas
                    tikras_pav = pasirinkimas
                    if pasirinkimas != "ALL":
                        for p in projects:
                            m = p.get("municipality") or ""
                            if norm_lt(pasirinkimas) in norm_lt(m):
                                tikras_pav = m
                                subs[chat_id] = m
                                break

                    vieta_txt = "🇱🇹 Visa Lietuva" if tikras_pav == "ALL" else f"📍 {tikras_pav}"
                    send_msg(
                        chat_id,
                        f"✅ <b>Prenumerata atnaujinta!</b>\n\n"
                        f"<b>Aktyvi teritorija:</b> {vieta_txt}\n"
                        f"🔔 Informuosime, kai tik registruose atsiras naujų projektų šioje vietovėje.\n\n"
                        f"<i>Norėdami pakeisti rajoną bet kada, tiesiog įrašykite jo pavadinimą (pvz., „Šiaulių r.“) arba paspauskite mygtuką apačioje.</i>"
                    )

                    atitinkantys = [
                        p for p in projects
                        if tikras_pav == "ALL" or norm_lt(tikras_pav) in norm_lt(p.get("municipality") or "")
                    ][:3]
                    if atitinkantys:
                        send_msg(chat_id, f"📋 <b>Naujausi registruoti objektai ({vieta_txt}):</b>")
                        for p in atitinkantys:
                            p_msg = (
                                f"🏗️ <b>{p.get('municipality', '')}</b>\n"
                                f"<b>{p.get('title', '')}</b>\n"
                                f"📍 {p.get('address', '')}\n\n"
                                f"{p.get('summary', '')}\n\n"
                                f"🔗 <a href='{SITE_URL}'>Peržiūrėti portale</a>"
                            )
                            send_msg(chat_id, p_msg)

        if last_update_id > 0:
            requests.get(f"{API_URL}/getUpdates", params={"offset": last_update_id + 1}, timeout=10)
    except Exception as e:
        print("Klaida tikrinant Telegram žinutes:", e)

    save_json(SUBS_FILE, subs)

    # 2. Jei tai pirmas paleidimas, pažymime esamus projektus kaip matytus, kad neužtvindytume vartotojų
    if not sent_codes and projects:
        sent_codes = {p.get("code") for p in projects if p.get("code")}
        save_json(SENT_FILE, list(sent_codes))
        print(f"Pirmas paleidimas: užfiksuota {len(sent_codes)} esamų projektų.")
        return

    # 3. Išsiunčiame pranešimus apie naujus projektus
    nauji = [p for p in projects if p.get("code") and p.get("code") not in sent_codes]
    print(f"Rasta naujų projektų pranešimams: {len(nauji)}. Prenumeratorių: {len(subs)}")

    for p in nauji:
        code = p.get("code")
        muni = p.get("municipality", "Kita")
        title = p.get("title", "Naujas objektas")
        addr = p.get("address", "")
        summary = p.get("summary", "")

        zinute = (
            f"🏗️ <b>Naujas projektas: {muni}</b>\n\n"
            f"<b>{title}</b>\n"
            f"📍 {addr}\n\n"
            f"{summary}\n\n"
            f"🔗 <a href='{SITE_URL}'>Peržiūrėti portale</a>"
        )

        for chat_id, filter_muni in subs.items():
            if filter_muni == "ALL" or norm_lt(filter_muni) in norm_lt(muni):
                send_msg(chat_id, zinute)

        sent_codes.add(code)

    save_json(SENT_FILE, list(sent_codes))

if __name__ == "__main__":
    main()
