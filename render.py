#!/usr/bin/env python3
"""Draw a 600x800 greyscale dashboard PNG for a Kindle 4 (weather + to-do or quote).

Usage: python render.py <output-dir>
Writes <output-dir>/dash.png and <output-dir>/index.html.
"""
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 600, 800
BLACK, DARK, MID, LIGHT, WHITE = 0, 68, 119, 204, 255
MARGIN = 24

FONT_CANDIDATES = {
    False: ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf"],
    True: ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf"],
}

WMO = {
    0: ("Clear sky", "clear"), 1: ("Mainly clear", "clear"), 2: ("Partly cloudy", "partly"),
    3: ("Overcast", "cloudy"), 45: ("Fog", "fog"), 48: ("Freezing fog", "fog"),
    51: ("Light drizzle", "drizzle"), 53: ("Drizzle", "drizzle"), 55: ("Heavy drizzle", "drizzle"),
    56: ("Freezing drizzle", "drizzle"), 57: ("Freezing drizzle", "drizzle"),
    61: ("Light rain", "rain"), 63: ("Rain", "rain"), 65: ("Heavy rain", "rain"),
    66: ("Freezing rain", "rain"), 67: ("Freezing rain", "rain"),
    71: ("Light snow", "snow"), 73: ("Snow", "snow"), 75: ("Heavy snow", "snow"), 77: ("Snow grains", "snow"),
    80: ("Rain showers", "rain"), 81: ("Rain showers", "rain"), 82: ("Heavy showers", "rain"),
    85: ("Snow showers", "snow"), 86: ("Heavy snow showers", "snow"),
    95: ("Thunderstorm", "thunder"), 96: ("Thunderstorm, hail", "thunder"), 99: ("Thunderstorm, hail", "thunder"),
}


def font(size, bold=False):
    for path in FONT_CANDIDATES[bold]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise SystemExit("No usable font found")


def read_lines(name):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [ln.strip() for ln in fh if ln.strip() and not ln.strip().startswith("#")]


def fetch_weather(cfg):
    params = {
        "latitude": cfg["latitude"],
        "longitude": cfg["longitude"],
        "timezone": cfg["timezone"],
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
        "forecast_days": 6,
        "wind_speed_unit": "kmh",
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)


# ---------- icons ----------

def _cloud(d, cx, cy, w, fill, grow):
    parts = [(cx - 0.25 * w, cy + 0.05 * w, 0.2 * w), (cx - 0.02 * w, cy - 0.1 * w, 0.27 * w),
             (cx + 0.26 * w, cy + 0.07 * w, 0.18 * w)]
    for x, y, r in parts:
        r += grow
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
    d.rectangle([cx - 0.25 * w, cy + 0.05 * w - grow, cx + 0.26 * w, cy + 0.25 * w + grow], fill=fill)


def cloud(d, cx, cy, w, shade=WHITE):
    lw = max(2, int(w / 22))
    _cloud(d, cx, cy, w, BLACK, lw)
    _cloud(d, cx, cy, w, shade, 0)


def sun(d, cx, cy, r):
    lw = max(2, int(r / 9))
    core = r * 0.48
    d.ellipse([cx - core, cy - core, cx + core, cy + core], outline=BLACK, width=lw)
    for i in range(8):
        a = math.pi / 4 * i
        d.line([cx + math.cos(a) * r * 0.66, cy + math.sin(a) * r * 0.66,
                cx + math.cos(a) * r * 0.95, cy + math.sin(a) * r * 0.95], fill=BLACK, width=lw)


def moon(d, cx, cy, r):
    r *= 0.7
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BLACK)
    o = r * 0.45
    d.ellipse([cx - r + o, cy - r - o * 0.4, cx + r + o, cy + r - o * 0.4], fill=WHITE)


def icon(d, kind, cx, cy, s, is_day=True):
    """Draw a weather icon centred on (cx, cy) inside roughly an s x s box."""
    lw = max(2, int(s / 22))
    if kind == "clear":
        (sun if is_day else moon)(d, cx, cy, s * 0.48)
        return
    if kind == "partly":
        (sun if is_day else moon)(d, cx - s * 0.17, cy - s * 0.16, s * 0.32)
        cloud(d, cx + s * 0.08, cy + s * 0.08, s * 0.72)
        return
    shade = LIGHT if kind in ("rain", "thunder") else WHITE
    cy_c = cy - s * 0.12 if kind not in ("cloudy",) else cy
    cloud(d, cx, cy_c, s * 0.9, shade)
    below = cy_c + s * 0.3
    if kind == "fog":
        for i in range(3):
            y = cy + s * (0.28 + i * 0.1)
            d.line([cx - s * 0.36 + i * s * 0.06, y, cx + s * 0.36 - i * s * 0.06, y], fill=BLACK, width=lw)
    elif kind in ("rain", "drizzle"):
        n = 4 if kind == "rain" else 3
        for i in range(n):
            x = cx - s * 0.27 + i * s * 0.54 / (n - 1)
            ln = s * (0.16 if kind == "rain" else 0.08)
            d.line([x, below, x - ln * 0.35, below + ln], fill=BLACK, width=lw)
    elif kind == "snow":
        for i in range(3):
            x = cx - s * 0.24 + i * s * 0.24
            y = below + s * 0.08 + (i % 2) * s * 0.06
            r = s * 0.06
            for a in (0, math.pi / 3, 2 * math.pi / 3):
                d.line([x - math.cos(a) * r, y - math.sin(a) * r, x + math.cos(a) * r, y + math.sin(a) * r],
                       fill=BLACK, width=max(1, lw - 1))
    elif kind == "thunder":
        x, y = cx, below - s * 0.04
        pts = [(x + s * 0.02, y), (x - s * 0.12, y + s * 0.16), (x - s * 0.01, y + s * 0.16),
               (x - s * 0.08, y + s * 0.32), (x + s * 0.12, y + s * 0.1), (x + s * 0.01, y + s * 0.1),
               (x + s * 0.08, y)]
        d.polygon(pts, fill=BLACK)


# ---------- text helpers ----------

def text_c(d, cx, y, s, f, fill=BLACK):
    d.text((cx - d.textlength(s, font=f) / 2, y), s, font=f, fill=fill)


def wrap(d, s, f, width):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if d.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def quote_for(now):
    """Pick the quote for the half-hour slot the Kindle will show this image in.

    The Kindle refreshes at :00 and :30; the image is drawn shortly before, so round to the
    nearest half hour. The list is shuffled once (fixed seed) so authors and languages mix.
    """
    quotes = read_lines("quotes.txt") or ["Have a good day. | "]
    random.Random(2026).shuffle(quotes)
    minutes = int((now - dt.datetime(2000, 1, 1)).total_seconds() // 60) + 15
    return quotes[(minutes // 30) % len(quotes)]


def deg(v):
    return f"{round(v)}°"


# ---------- layout ----------

def render(cfg, wx, now):
    img = Image.new("L", (W, H), WHITE)
    d = ImageDraw.Draw(img)

    # Header
    d.text((MARGIN, 16), cfg["place"], font=font(36, True), fill=BLACK)
    d.text((MARGIN, 62), now.strftime("%A %d %B").replace(" 0", " "), font=font(22), fill=DARK)
    upd = f"Updated {now:%H:%M}"
    f = font(18)
    d.text((W - MARGIN - d.textlength(upd, font=f), 30), upd, font=f, fill=MID)
    d.line([MARGIN, 100, W - MARGIN, 100], fill=BLACK, width=2)

    # Current conditions
    cur, daily = wx["current"], wx["daily"]
    desc, kind = WMO.get(cur["weather_code"], ("", "cloudy"))
    icon(d, kind, 125, 205, 170, bool(cur.get("is_day", 1)))
    d.text((240, 104), deg(cur["temperature_2m"]), font=font(104, True), fill=BLACK)
    d.text((244, 228), desc, font=font(26, True), fill=BLACK)
    rain_today = daily["precipitation_probability_max"][0]
    sunset = daily["sunset"][0][-5:]
    details = [
        f"High {deg(daily['temperature_2m_max'][0])}   Low {deg(daily['temperature_2m_min'][0])}"
        f"   Rain {rain_today or 0}%",
        f"Feels {deg(cur['apparent_temperature'])}   Wind {round(cur['wind_speed_10m'])} km/h   Sunset {sunset}",
    ]
    size = 20
    while size > 14 and max(d.textlength(s, font=font(size)) for s in details) > W - MARGIN - 244:
        size -= 1
    for n, s in enumerate(details):
        d.text((244, 262 + n * 28), s, font=font(size), fill=DARK)
    d.line([MARGIN, 330, W - MARGIN, 330], fill=MID, width=1)

    # Hourly: next 6 slots, every 2 hours
    hourly = wx["hourly"]
    times = [dt.datetime.fromisoformat(t) for t in hourly["time"]]
    start = next(i for i, t in enumerate(times) if t > now)
    col = (W - 2 * MARGIN) / 6
    for k in range(6):
        i = start + k * 2
        if i >= len(times):
            break
        cx = MARGIN + col * k + col / 2
        text_c(d, cx, 342, times[i].strftime("%H:%M"), font(19), DARK)
        _, hk = WMO.get(hourly["weather_code"][i], ("", "cloudy"))
        icon(d, hk, cx, 400, 56, bool(hourly["is_day"][i]))
        text_c(d, cx, 436, deg(hourly["temperature_2m"][i]), font(26, True))
        p = hourly["precipitation_probability"][i] or 0
        text_c(d, cx, 470, f"{p}%" if p >= 10 else "", font(18), MID)
    d.line([MARGIN, 505, W - MARGIN, 505], fill=MID, width=1)

    # Daily: next 4 days
    col = (W - 2 * MARGIN) / 4
    for k in range(4):
        i = k + 1
        cx = MARGIN + col * k + col / 2
        day = dt.date.fromisoformat(daily["time"][i])
        text_c(d, cx, 515, day.strftime("%a"), font(22, True))
        _, dk = WMO.get(daily["weather_code"][i], ("", "cloudy"))
        icon(d, dk, cx, 580, 66, True)
        text_c(d, cx, 620, f"{deg(daily['temperature_2m_max'][i])} / {deg(daily['temperature_2m_min'][i])}",
               font(22))
        p = daily["precipitation_probability_max"][i] or 0
        text_c(d, cx, 650, f"Rain {p}%" if p >= 10 else "Dry", font(18), MID)
    d.line([MARGIN, 684, W - MARGIN, 684], fill=BLACK, width=2)

    # Bottom: to-do list if any, else quote of the day
    todos = [t for t in read_lines("todo.txt") if not t.lower().startswith("x ")]
    if todos:
        d.text((MARGIN, 694), "TO DO", font=font(18, True), fill=DARK)
        f = font(22)
        shown = todos[:3]
        for n, item in enumerate(shown):
            y = 720 + n * 26
            d.rectangle([MARGIN, y + 5, MARGIN + 15, y + 20], outline=BLACK, width=2)
            line = wrap(d, item, f, W - 2 * MARGIN - 28)[0]
            d.text((MARGIN + 26, y), line, font=f, fill=BLACK)
        if len(todos) > 3:
            more = f"+{len(todos) - 3} more"
            fm = font(16)
            d.text((W - MARGIN - d.textlength(more, font=fm), 697), more, font=fm, fill=MID)
    else:
        q = quote_for(now)
        text, _, author = (part.strip() for part in q.partition("|"))
        size = 24
        while True:
            f = font(size)
            lines = wrap(d, f"“{text}”", f, W - 2 * MARGIN)
            if len(lines) * (size + 6) <= 72 or size <= 14:
                break
            size -= 2
        y = 698
        for ln in lines[:3]:
            text_c(d, W / 2, y, ln, f)
            y += size + 6
        if author:
            fa = font(17)
            text_c(d, W / 2, max(y + 2, 772), f"— {author}", fa, MID)
    return img


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "site"
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    wx = fetch_weather(cfg)
    offset = dt.timedelta(seconds=wx["utc_offset_seconds"])
    now = (dt.datetime.now(dt.timezone.utc) + offset).replace(tzinfo=None)
    img = render(cfg, wx, now)
    img.save(os.path.join(out, "dash.png"), optimize=True)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write('<!doctype html><meta charset="utf-8"><title>Kindle dashboard</title>'
                 '<body style="margin:2em;background:#ddd"><img src="dash.png" width="600" height="800" '
                 f'style="border:1px solid #888;background:#fff"><p>Rendered {now:%Y-%m-%d %H:%M}</p>')
    print(f"Wrote {out}/dash.png at {now:%Y-%m-%d %H:%M}")


if __name__ == "__main__":
    main()
