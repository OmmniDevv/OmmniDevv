#!/usr/bin/env python3
"""Build the profile README cards (SVG) from live public GitHub data.

Usage: GH_TOKEN=... python3 scripts/build_profile.py [out_dir]
Style: Solo Leveling system window body + SAO white menu tab, orange accent.
"""
import base64
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request
import xml.dom.minidom
from pathlib import Path

USER = "OmmniDevv"
QUESTS = ["kana-md", "kana-web", "Elaina-MD", "ReSuSFS"]
LINKS = [  # (file, label, handle, simple-icons slug or None)
    ("website", "Website", "omnidevv.biz.id", None),
    ("whatsapp", "WhatsApp", "+62 858-6907-4622", "whatsapp"),
    ("telegram", "Telegram", "@omnidevv", "telegram"),
    ("instagram", "Instagram", "@omnidevv", "instagram"),
]
RANKS = [(100, "E"), (250, "D"), (500, "C"), (1000, "B"), (2000, "A"), (4000, "S")]

NAVY0, NAVY1, BLUE, SOFT, WHITE, ORANGE, GREEN = (
    "#060d1a", "#0b1a30", "#3fa9ff", "#9cc9f5", "#eaf4ff", "#ff9f1c", "#7ee05a")
INK = "#0b1a30"  # text on the white SAO tab

ROOT = Path(__file__).resolve().parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
TOKEN = os.environ["GH_TOKEN"]


def fetch(url, data=None, auth=False):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER})
    if auth:
        req.add_header("Authorization", f"bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(), r.headers.get("Content-Type", "")


def graphql():
    repo = "name description url stargazerCount forkCount isArchived primaryLanguage{name}"
    aliases = " ".join(f'q{i}: repository(owner:"{USER}", name:"{n}"){{{repo}}}' for i, n in enumerate(QUESTS))
    query = f"""{{ user(login:"{USER}") {{
      avatarUrl(size:200)
      repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC) {{
        totalCount nodes {{ stargazerCount languages(first:10, orderBy:{{field:SIZE, direction:DESC}}) {{ edges {{ size node {{ name }} }} }} }} }}
      contributionsCollection {{ totalCommitContributions totalPullRequestContributions
        totalPullRequestReviewContributions
        contributionCalendar {{ totalContributions weeks {{ contributionDays {{ contributionCount date }} }} }} }} }}
      {aliases} }}"""
    body, _ = fetch("https://api.github.com/graphql", json.dumps({"query": query}).encode(), auth=True)
    res = json.loads(body)
    if "errors" in res:
        sys.exit(f"GraphQL error: {res['errors']}")
    return res["data"]


def streaks(days):
    counts = [d["contributionCount"] for d in sorted(days, key=lambda d: d["date"])]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    if counts and counts[-1] == 0:  # today is not over yet, count from yesterday
        counts = counts[:-1]
    current = 0
    for c in reversed(counts):
        if not c:
            break
        current += 1
    return current, longest


def rank(exp):
    floor = 0
    for cap, letter in RANKS:
        if exp < cap:
            return letter, floor, cap
        floor = cap
    return "S+", floor, floor


# ---------- SVG building blocks ----------
def esc(s):
    return html.escape(str(s), quote=False)


def font_css():
    faces = ""
    for weight, name in ((600, "semibold"), (700, "bold")):
        b64 = base64.b64encode((ROOT / "fonts" / f"rajdhani-{name}.woff").read_bytes()).decode()
        faces += f"@font-face{{font-family:R;font-weight:{weight};src:url(data:font/woff;base64,{b64}) format('woff')}}"
    return faces


FONTS = font_css()
CSS = """
text{font-family:R,'Segoe UI',Ubuntu,sans-serif;font-weight:600}
.b{font-weight:700}
.sweep{transform-box:fill-box;opacity:0;animation:sweep 1.3s .2s ease-out}
@keyframes sweep{0%{opacity:0;transform:translateY(-100%)}15%{opacity:1}100%{opacity:0;transform:translateY(100%)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def svg(w, h, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f"<title>{esc(title)}</title>"
            f'<defs><filter id="glow" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="6"/></filter>'
            f'<radialGradient id="light" cx=".5" cy=".45" r=".6"><stop offset="0" stop-color="{BLUE}" stop-opacity=".22"/>'
            f'<stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="sweepg" x1="0" y1="0" x2="0" y2="1"><stop offset=".4" stop-color="{BLUE}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{WHITE}" stop-opacity=".28"/><stop offset=".6" stop-color="{BLUE}" stop-opacity="0"/></linearGradient></defs>'
            f"<style>{FONTS}{CSS}</style>{body}</svg>")


def text(x, y, s, size=20, fill=WHITE, anchor="start", bold=False, extra=""):
    cls = ' class="b"' if bold else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{cls} {extra}>'
            f"{esc(s)}</text>")


def chip(x_right, y, label, color):
    w = len(label) * 9 + 24
    x = x_right - w
    return (f'<rect x="{x}" y="{y}" width="{w}" height="26" rx="4" fill="{color}"/>'
            + text(x + w / 2, y + 19, label, 16, INK, "middle", True, 'letter-spacing="1"'))


def window(x, y, w, h, title, body, tag=None, tag_color=BLUE, glyph=""):
    """Solo Leveling style frame with a SAO style white title tab."""
    c, L = WHITE, 18
    corners = "".join(
        f'<path d="M{cx} {cy + dy * L}V{cy}H{cx + dx * L}"/>'
        for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)))
    icon = (f'<circle cx="{x + 30}" cy="{y + 23}" r="11" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
            + (text(x + 30, y + 29, glyph, 17, ORANGE, "middle", True) if glyph
               else f'<circle cx="{x + 30}" cy="{y + 23}" r="4" fill="{ORANGE}"/>'))
    tagsvg = chip(x + w - 16, y + 10, tag, tag_color) if tag else ""
    head = text(x + 52, y + 31, title, 22, INK, "start", True, 'letter-spacing="3"')
    # content never depends on animation: the sweep only adds light, so a frozen frame still shows everything
    return (f'<g><clipPath id="wclip"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{BLUE}" stroke-width="6" opacity=".45" filter="url(#glow)"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{NAVY1}" fill-opacity=".94" stroke="{BLUE}" stroke-width="1.5"/>'
            f'<rect x="{x + 1}" y="{y + 1}" width="{w - 2}" height="44" fill="{WHITE}" fill-opacity=".95"/>'
            f"{icon}{head}{tagsvg}"
            f'<g stroke="{c}" stroke-width="3" fill="none">{corners}</g>'
            f'{body}<g clip-path="url(#wclip)"><rect class="sweep" x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#sweepg)"/></g></g>')


def bar(x, y, w, h, ratio, color):
    ratio = max(0.0, min(1.0, ratio))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{WHITE}" fill-opacity=".1"/>'
            f'<rect x="{x}" y="{y}" width="{max(w * ratio, 0.01):.1f}" height="{h}" fill="{color}"/>')


def wrap(s, width):
    lines, cur = [], ""
    for word in (s or "").split():
        if len(cur) + len(word) + 1 > width and cur:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


# ---------- cards ----------
def banner():
    body = (text(500, 118, "You have acquired the qualifications to be a Player.", 21, SOFT, "middle")
            + text(500, 192, "OmniDev", 72, WHITE, "middle", True, 'letter-spacing="2"')
            + text(500, 230, "Abdul Malik Rizky Nur Rahmat · Fullstack Engineer", 22, WHITE, "middle")
            + text(500, 264, "I use Arch, btw >_<", 21, ORANGE, "middle", True))
    return svg(1000, 320, "OmniDev: a new player has entered",
               f'<rect width="1000" height="320" fill="{NAVY0}"/><rect width="1000" height="320" fill="url(#light)"/>'
               + window(120, 34, 760, 252, "NOTIFICATION", body, glyph="!")
               + text(980, 310, "LINK START", 16, SOFT, "end", True, 'letter-spacing="4"'))


def status(d, avatar_b64, avatar_type):
    u = d["user"]
    cc = u["contributionsCollection"]
    days = [day for w in cc["contributionCalendar"]["weeks"] for day in w["contributionDays"]]
    active = sum(1 for day in days if day["contributionCount"])
    cur, longest = streaks(days)
    exp = cc["contributionCalendar"]["totalContributions"]
    letter, floor, cap = rank(exp)
    lv = u["repositories"]["totalCount"]
    stars = sum(r["stargazerCount"] for r in u["repositories"]["nodes"])
    today = dt.date.today().isoformat()

    hp = active / max(len(days), 1)
    hud = (text(40, 82, "OmniDev", 24, WHITE, bold=True)
           + '<clipPath id="hp"><polygon points="150,66 640,66 626,88 150,88"/></clipPath>'
           + f'<g clip-path="url(#hp)">{bar(150, 66, 490, 22, hp, GREEN)}</g>'
           + f'<polygon points="150,66 640,66 626,88 150,88" fill="none" stroke="{WHITE}" stroke-opacity=".5"/>'
           + text(660, 84, f"HP {active}/{len(days)}", 22, WHITE, bold=True)
           + text(960, 84, "active days, last 12 months", 16, SOFT, "end")
           + f'<line x1="30" y1="110" x2="970" y2="110" stroke="{BLUE}" stroke-opacity=".4"/>')

    left = (f'<clipPath id="av"><circle cx="110" cy="200" r="62"/></clipPath>'
            f'<image href="data:{avatar_type};base64,{avatar_b64}" x="48" y="138" width="124" height="124" clip-path="url(#av)"/>'
            f'<circle cx="110" cy="200" r="66" fill="none" stroke="{BLUE}" stroke-width="3"/>'
            + text(110, 304, "RANK", 18, SOFT, "middle", True, 'letter-spacing="3"')
            + text(110, 356, letter, 54, ORANGE, "middle", True)
            + text(110, 382, "from EXP", 15, SOFT, "middle"))

    rows = [("NAME", "Abdul Malik Rizky Nur Rahmat"), ("JOB", "Fullstack Engineer"),
            ("TITLE", "Bot Summoner"), ("OS", "Arch, btw >_<")]
    mid = "".join(text(220, 150 + i * 34, k, 18, SOFT, bold=True) + text(300, 150 + i * 34, v, 21, WHITE)
                  for i, (k, v) in enumerate(rows))
    exp_ratio = (exp - floor) / (cap - floor) if cap > floor else 1
    nxt = f"{exp:,} / {cap:,}" if cap > floor else f"{exp:,} (max rank)"
    mid += (text(220, 304, "EXP", 18, SOFT, bold=True) + bar(300, 291, 250, 12, exp_ratio, BLUE)
            + text(562, 304, nxt, 18, WHITE) + text(300, 324, f"contributions, last 12 months. next rank at {cap:,}"
                                                     if cap > floor else "contributions, last 12 months", 15, SOFT)
            + text(220, 360, "STREAK", 18, SOFT, bold=True) + bar(300, 347, 250, 12, cur / max(longest, 1), SOFT)
            + text(562, 360, f"{cur} / {longest} days", 18, WHITE)
            + text(300, 380, "current / longest", 15, SOFT))

    stats = [("STR", cc["totalCommitContributions"], "commits"),
             ("AGI", cc["totalPullRequestContributions"], "pull requests"),
             ("PER", cc["totalPullRequestReviewContributions"], "code reviews"),
             ("VIT", longest, "longest streak, days"),
             ("INT", stars, "stars earned")]
    right = f'<line x1="680" y1="128" x2="680" y2="386" stroke="{BLUE}" stroke-opacity=".3"/>'
    right += "".join(text(710, 156 + i * 50, k, 22, WHITE, bold=True) + text(770, 156 + i * 50, f"{v:,}", 26, BLUE, bold=True)
                     + text(960, 154 + i * 50, cap_, 16, SOFT, "end") for i, (k, v, cap_) in enumerate(stats))
    foot = text(500, 414, f"Source: public GitHub activity of @{USER}, updated {today}", 15, SOFT, "middle")
    return svg(1000, 440, f"Status window: Lv {lv}, rank {letter}, {exp} contributions in the last 12 months",
               window(10, 10, 980, 420, "STATUS", hud + left + mid + right + foot, f"LV. {lv}"))


ABBR = {"JavaScript": "JS", "TypeScript": "TS", "Shell": "SH", "Python": "PY", "Dockerfile": "DKR", "Dart": "DRT", "Blade": "BLD",
        "Kotlin": "KT", "Batchfile": "BAT", "PowerShell": "PS", "C++": "C++", "C#": "C#"}


def skills(d):
    totals = {}
    for r in d["user"]["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            totals[e["node"]["name"]] = totals.get(e["node"]["name"], 0) + e["size"]
    grand = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:6]
    body = ""
    for i, (name, size) in enumerate(top):
        x, y = 40 + (i % 2) * 480, 100 + (i // 2) * 66
        pct = size / grand
        body += (f'<circle cx="{x + 24}" cy="{y}" r="24" fill="{NAVY0}" stroke="{BLUE}" stroke-width="2"/>'
                 + text(x + 24, y + 6, ABBR.get(name, name[:3].upper()), 16, WHITE, "middle", True)
                 + text(x + 64, y - 4, name, 22, WHITE, bold=True)
                 + bar(x + 64, y + 8, 300, 8, pct, BLUE)
                 + text(x + 420, y - 4, f"{pct * 100:.1f}%", 20, BLUE, "end", True))
    rows = (len(top) + 1) // 2
    h = 100 + rows * 66
    body += text(500, h - 14, "Share of code across own public repos", 15, SOFT, "middle")
    return svg(1000, h + 20, "Skills: " + ", ".join(n for n, _ in top),
               window(10, 10, 980, h, "SKILLS", body, "PASSIVE"))


def quest(r, main):
    if main:
        kind, color = "MAIN QUEST", ORANGE
    elif r["isArchived"]:
        kind, color = "CLEARED", SOFT
    else:
        kind, color = "SIDE QUEST", BLUE
    lines = wrap(r["description"] or "No description yet.", 50)
    if len(lines) > 3:
        lines = lines[:3]
        lines[2] = lines[2][:46] + "..."
    body = text(30, 92, r["name"], 30, WHITE, bold=True)
    body += "".join(text(30, 124 + i * 24, ln, 18, SOFT) for i, ln in enumerate(lines))
    reward = f"★ {r['stargazerCount']}" + (f"   forks {r['forkCount']}" if r["forkCount"] else "")
    lang = (r["primaryLanguage"] or {}).get("name", "")
    body += (text(30, 214, "REWARD", 16, SOFT, bold=True, extra='letter-spacing="2"')
             + text(108, 214, reward, 19, WHITE, bold=True) + text(460, 214, lang, 18, BLUE, "end", True))
    return svg(490, 240, f"{kind}: {r['name']}. {r['description'] or ''}", window(6, 6, 478, 226, "QUEST INFO", body, kind, color))


def header(title, caption):
    w = len(title) * 15 + 70
    body = (f'<rect x="0" y="10" width="{w}" height="40" fill="{WHITE}" fill-opacity=".95"/>'
            f'<circle cx="22" cy="30" r="8" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
            + text(40, 38, title, 22, INK, bold=True, extra='letter-spacing="3"')
            + f'<line x1="{w}" y1="30" x2="1000" y2="30" stroke="{BLUE}" stroke-width="1.5"/>'
            + text(1000, 24, caption, 16, SOFT, "end"))
    return svg(1000, 60, f"{title}: {caption}", body)


def globe():
    return (f'<g fill="none" stroke="{WHITE}" stroke-width="1.8"><circle cx="12" cy="12" r="10"/>'
            '<ellipse cx="12" cy="12" rx="4.5" ry="10"/><path d="M2 12h20M4 6.5h16M4 17.5h16"/></g>')


def button(label, handle, slug):
    if slug:
        raw, _ = fetch(f"https://cdn.jsdelivr.net/npm/simple-icons@13/icons/{slug}.svg")
        d = re.search(r' d="([^"]+)"', raw.decode()).group(1)
        icon = f'<path d="{d}" fill="{WHITE}"/>'
    else:
        icon = globe()
    body = (f'<rect x="2" y="2" width="486" height="80" rx="10" fill="{WHITE}" fill-opacity=".96" stroke="{BLUE}" stroke-width="2"/>'
            f'<circle cx="46" cy="42" r="28" fill="{INK}"/><g transform="translate(34 30)">{icon}</g>'
            + text(92, 40, label, 26, INK, bold=True) + text(92, 64, handle, 18, "#36506e"))
    return svg(490, 84, f"{label}: {handle}", body)


def footer():
    body = (text(500, 104, "Thanks for visiting, adventurer. Your progress has been saved.", 24, WHITE, "middle", True)
            + text(500, 136, "Found a quest you like? Leave a ★ on its repo.", 19, SOFT, "middle"))
    return svg(1000, 170, "System: thanks for visiting", window(10, 10, 980, 150, "SYSTEM", body))


def main():
    d = graphql()
    avatar, ctype = fetch(d["user"]["avatarUrl"])
    cards = {
        "banner.svg": banner(),
        "status.svg": status(d, base64.b64encode(avatar).decode(), ctype.split(";")[0] or "image/png"),
        "skills.svg": skills(d),
        "header-quests.svg": header("QUEST LOG", "click a quest to open the repo"),
        "header-map.svg": header("DUNGEON MAP", "public contributions, eaten daily"),
        "header-party.svg": header("PARTY INVITE", "click to contact"),
        "footer.svg": footer(),
    }
    for i, n in enumerate(QUESTS):
        cards[f"quest-{n.lower()}.svg"] = quest(d[f"q{i}"], i == 0)
    for f, label, handle, slug in LINKS:
        cards[f"link-{f}.svg"] = button(label, handle, slug)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in cards.items():
        xml.dom.minidom.parseString(content)  # self-check: every card is well-formed XML
        (OUT / name).write_text(content, encoding="utf-8")
    print(f"built {len(cards)} cards into {OUT}")


if __name__ == "__main__":
    main()
