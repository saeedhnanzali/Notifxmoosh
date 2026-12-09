import datetime
import json
import os
import sys
from zoneinfo import ZoneInfo

import jdatetime
import requests

MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
HOSTS = ["xhamsterlive.com", "stripchat.com"]
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json",
    "X-Requested-With": "XMLHttpRequest",
}
STATE_FILE = "state.json"


def fa(text):
    return str(text).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def now_text():
    n = datetime.datetime.now(ZoneInfo("Asia/Tehran"))
    j = jdatetime.datetime.fromgregorian(datetime=n)
    return fa(f"{j.day} {MONTHS[j.month - 1]} ساعت {n:%H:%M}")


def is_online(username):
    last = None
    for host in HOSTS:
        url = f"https://{host}/api/front/v2/models/username/{username}/cam"
        headers = dict(HEADERS, Referer=f"https://{host}/{username}")
        try:
            r = requests.get(url, headers=headers, timeout=20)
        except requests.RequestException:
            last = "network"
            continue
        if r.status_code == 200:
            user = r.json().get("user", {}).get("user", {})
            return bool(user.get("isLive"))
        last = r.status_code
    raise RuntimeError(f"source error: {last}")


def send(token, chat_id, text):
    r = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data={"chat_id": chat_id, "text": text},
        timeout=20,
    )
    if r.status_code != 200:
        raise RuntimeError(f"telegram error: {r.status_code}")


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def main():
    token = os.environ["BOT_TOKEN"]
    chat_id = os.environ["CHAT_ID"]
    models = []
    for line in os.environ["MODELS"].splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3 and parts[0]:
            models.append(parts)

    if os.environ.get("SEND_TEST") == "true":
        send(token, chat_id, "✅ ربات فعال است")

    state = load_state()
    failures = 0
    for username, name, code in models:
        try:
            current = is_online(username)
        except RuntimeError as e:
            print(f"[{code}] {e}")
            failures += 1
            continue
        previous = state.get(code)
        first_run_offline = previous is None and not current
        if current != previous and not first_run_offline:
            icon = "🟢" if current else "🔴"
            send(token, chat_id, f"{name} {fa(code)} | {now_text()} {icon}")
        state[code] = current

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)

    if models and failures == len(models):
        sys.exit(1)


if __name__ == "__main__":
    main()
