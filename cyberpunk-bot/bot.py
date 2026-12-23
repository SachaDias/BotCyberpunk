"""
Bot d'alerte Discord pour les tournois Cyberpunk TCG sur Melee.gg.

Principe :
  1. Ouvre la page de recherche Melee dans un Chromium invisible (Playwright),
     en simulant une position GPS (Melee utilise la géolocalisation du navigateur).
  2. Récupère tous les liens /Tournament/View/<id> affichés + le texte de leur carte.
  3. Compare avec seen.json (tournois déjà annoncés).
  4. Envoie les nouveaux sur un webhook Discord.

Variables d'environnement :
  DISCORD_WEBHOOK_URL  (obligatoire, à mettre dans les Secrets GitHub)
  LATITUDE / LONGITUDE (optionnel, défaut : Mulhouse)
  KEYWORDS             (optionnel, ex. "France,Mulhouse,Colmar,Basel" : ne garde
                        que les tournois dont la carte contient un de ces mots)
  DRY_RUN=1            (optionnel : n'envoie rien sur Discord, affiche seulement)
"""

import base64
import json
import os
import sys
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
SEEN_FILE = ROOT / "seen.json"
DEBUG_DIR = ROOT / "debug"

LATITUDE = float(os.getenv("LATITUDE") or "47.7508")   # Mulhouse
LONGITUDE = float(os.getenv("LONGITUDE") or "7.3359")
KEYWORDS = [k.strip().lower() for k in (os.getenv("KEYWORDS") or "").split(",") if k.strip()]
WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL", "")
DRY_RUN = os.getenv("DRY_RUN") == "1"

SEARCH_FILTERS = {
    "context": -1,
    "location": None,
    "date": None,
    "format": None,
    "search": "",
    "filters": [],
    "game": "CyberpunkTCG",
    "formats": [],
}
SEARCH_URL = "https://melee.gg/Search?q=" + base64.b64encode(
    json.dumps(SEARCH_FILTERS, separators=(",", ":")).encode()
).decode()

# Pour chaque lien de tournoi, remonte dans la page jusqu'au plus grand bloc
# qui ne contient QUE ce tournoi (= sa "carte"), et renvoie son texte.
EXTRACT_JS = r"""
() => {
  const out = {};
  for (const a of document.querySelectorAll('a[href*="/Tournament/View/"]')) {
    const m = a.href.match(/\/Tournament\/View\/(\d+)/);
    if (!m) continue;
    const id = m[1];
    let card = a;
    while (card.parentElement) {
      const p = card.parentElement;
      const ids = new Set([...p.querySelectorAll('a[href*="/Tournament/View/"]')]
        .map(x => (x.href.match(/\/Tournament\/View\/(\d+)/) || [])[1]));
      if (ids.size > 1 || p === document.body) break;
      card = p;
    }
    const text = (card.innerText || a.innerText || '').trim();
    if (!out[id] || text.length > out[id].text.length) {
      out[id] = { id, url: 'https://melee.gg/Tournament/View/' + id, text };
    }
  }
  return Object.values(out);
}
"""


def scrape():
    DEBUG_DIR.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            geolocation={"latitude": LATITUDE, "longitude": LONGITUDE},
            permissions=["geolocation"],
            locale="fr-FR",
            timezone_id="Europe/Paris",
            viewport={"width": 1400, "height": 2000},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = ctx.new_page()
        print("Ouverture :", SEARCH_URL)
        page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=60_000)

        # Les résultats arrivent par WebSocket : on attend qu'ils apparaissent.
        try:
            page.wait_for_selector('a[href*="/Tournament/View/"]', timeout=45_000)
        except Exception:
            print("Aucun lien de tournoi apparu après 45 s.")
        time.sleep(3)

        # Fait défiler pour charger d'éventuels résultats supplémentaires.
        for _ in range(5):
            page.mouse.wheel(0, 4000)
            time.sleep(1.5)

        events = page.evaluate(EXTRACT_JS)

        # Fichiers de debug (récupérables dans l'onglet Actions de GitHub).
        page.screenshot(path=str(DEBUG_DIR / "page.png"), full_page=True)
        (DEBUG_DIR / "page.html").write_text(page.content(), encoding="utf-8")
        (DEBUG_DIR / "events.json").write_text(
            json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        browser.close()
    return events


def keep(event):
    if not KEYWORDS:
        return True
    text = event["text"].lower()
    return any(k in text for k in KEYWORDS)


def to_embed(event):
    lines = [l.strip() for l in event["text"].splitlines() if l.strip()]
    title = lines[0][:250] if lines else f"Tournoi {event['id']}"
    desc = "\n".join(lines[1:8])[:1500] or "Voir le détail sur Melee."
    return {
        "title": title,
        "url": event["url"],
        "description": desc,
        "color": 0xFCEE0A,  # jaune Cyberpunk
    }


def send_discord(events, first_run):
    if not events:
        return
    header = (
        f"🤖 Bot activé : {len(events)} tournoi(s) Cyberpunk TCG trouvé(s) près de chez toi."
        if first_run
        else f"🆕 {len(events)} nouveau(x) tournoi(s) Cyberpunk TCG !"
    )
    # Discord : 10 embeds max par message.
    for i in range(0, len(events), 10):
        payload = {
            "username": "Night City Alerts",
            "content": header if i == 0 else None,
            "embeds": [to_embed(e) for e in events[i : i + 10]],
        }
        if DRY_RUN:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            continue
        r = requests.post(WEBHOOK, json=payload, timeout=30)
        if r.status_code == 429:
            time.sleep(float(r.json().get("retry_after", 2)))
            r = requests.post(WEBHOOK, json=payload, timeout=30)
        r.raise_for_status()
        time.sleep(1)


def main():
    if not WEBHOOK and not DRY_RUN:
        sys.exit("DISCORD_WEBHOOK_URL manquant (à ajouter dans les Secrets GitHub).")

    seen = json.loads(SEEN_FILE.read_text() or "{}") if SEEN_FILE.exists() else {}
    first_run = not seen

    events = [e for e in scrape() if keep(e)]
    print(f"{len(events)} tournoi(s) trouvé(s) sur la page.")

    if not events:
        print("Rien trouvé : regarde debug/page.png dans les artefacts du workflow.")
        return

    new = [e for e in events if e["id"] not in seen]
    print(f"{len(new)} nouveau(x).")

    send_discord(new, first_run)

    now = time.strftime("%Y-%m-%d %H:%M")
    for e in new:
        seen[e["id"]] = {"first_seen": now, "title": e["text"].splitlines()[0][:120] if e["text"] else ""}
    SEEN_FILE.write_text(json.dumps(seen, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
