"""Draws the README's cards and writes data/profile.js for the portfolio page, from GitHub's own numbers.

Counts every repository of the token's person and of their organisations, private ones too; only
totals are drawn, never a repository's name. Forks are left out: their code is somebody else's.
Usage: GH_TOKEN=... python3 scripts/cards.py
"""
import json
import os
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
GREENS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
REPOS = """repositories(first: 100, after: $after, %s) {
  pageInfo { hasNextPage endCursor }
  nodes { isFork stargazerCount languages(first: 100) { edges { size node { name color } } } } }"""


def ask(query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(request, timeout=60) as answer:
        body = json.load(answer)
    # A half answer would draw wrong numbers: the cards of before stay instead.
    if body.get("errors"):
        raise SystemExit(f"GitHub refused: {body['errors'][0]['message']}")
    return body["data"]


def repos(owner, query, **variables):
    after = None
    while True:
        page = ask(query, after=after, **variables)[owner]["repositories"]
        yield from (r for r in page["nodes"] if not r["isFork"])
        if not page["pageInfo"]["hasNextPage"]:
            return
        after = page["pageInfo"]["endCursor"]


def shares(sizes, top=8):
    """The largest languages with their share in percent; the rest together as Other."""
    total = sum(sizes.values()) or 1
    rows = [(name, 100 * size / total) for name, size in sizes.most_common()]
    rest = sum(share for _, share in rows[top:])
    return rows[:top] + ([("Other", rest)] if rest else [])


def languages_card(rows, colors, note):
    """A bar for each language, as wide as its share next to the first one's; dressed as the calendar."""
    out = ""
    for i, (name, share) in enumerate(rows):
        x, y = 18 + 376 * (i % 2), 66 + 28 * (i // 2)
        color, width = escape(colors.get(name) or "#8b949e"), max(6, 190 * share / rows[0][1])
        out += (
            f'<text x="{x}" y="{y}">{escape(name)}</text>'
            f'<rect x="{x + 92}" y="{y - 7}" width="190" height="6" rx="3" fill="#161b22"/>'
            f'<rect x="{x + 92}" y="{y - 7}" width="{width:.1f}" height="6" rx="3" fill="{color}"/>'
            f'<text x="{x + 344}" y="{y}" text-anchor="end" fill="#9198a1">{share:.1f}%</text>'
        )
    height = 82 + 28 * ((len(rows) + 1) // 2)
    label = "Most used languages: " + ", ".join(f"{name} {share:.1f}%" for name, share in rows)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" viewBox="0 0 760 {height}" role="img" aria-label="{escape(label)}">
<rect x=".5" y=".5" width="759" height="{height - 1}" rx="8" fill="#0d1117" stroke="#30363d"/>
<g font-family="'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif" font-size="13" fill="#e6edf3"><text x="18" y="30" font-size="15">Most used languages</text>{out}
<text x="18" y="{height - 16}" font-size="11" fill="#9198a1">{escape(note)}</text></g>
</svg>
"""


def streaks(days, today):
    """The longest run of days with a contribution and the one going on: (length, first, last)."""
    longest = run = (0, None, None)
    for day, count, _ in days:
        run = (run[0] + 1, run[1] or day, day) if count else (0, None, None)
        longest = max(longest, run, key=lambda r: r[0])
        # Today is not over: without a contribution yet it ends no run.
        if day == today - timedelta(days=1):
            before = run
    return longest, run if run[0] else before


def say(first, last, today):
    if not first:
        return f"{today:%b} {today.day}"
    text = lambda d: f"{d:%b} {d.day}" + (f", {d.year}" if d.year != today.year else "")
    return text(first) if first == last else f"{text(first)} - {text(last)}"


def stats_card(columns):
    """Five numbers side by side, as wide as the other cards; the middle one burns."""
    out = ""
    for i, (value, name, note) in enumerate(columns):
        x, fire = 76 + 152 * i, i == 2
        if fire:
            out += (
                f'<circle cx="{x}" cy="71" r="40" fill="none" stroke="#fe428e" stroke-width="5"/><ellipse cx="{x}" cy="32" rx="13" ry="18" fill="#141321"/>'
                f'<path transform="translate({x - 12} 16)" fill="#fe428e" d="M13.5.67s.74 2.65.74 4.8c0 2.06-1.35 3.73-3.41 3.73-2.07 0-3.63-1.67-3.63-3.73l.03-.36C5.21 7.51 4 10.62 4 14c0 4.42 3.58 8 8 8s8-3.58 8-8C20 8.61 17.41 3.8 13.5.67zM11.71 19c-1.78 0-3.22-1.4-3.22-3.14 0-1.62 1.05-2.76 2.81-3.12 1.77-.36 3.6-1.21 4.62-2.58.39 1.29.59 2.65.59 4.04 0 2.65-2.15 4.8-4.8 4.8z"/>'
            )
        color = "#f8d847" if fire else "#fe428e"
        weight = 700 if fire else 400
        out += (
            f'<text x="{x}" y="80" font-size="28" font-weight="700" fill="{color}">{value:,}</text>'
            f'<text x="{x}" y="{140 if fire else 116}" font-size="14" font-weight="{weight}" fill="{color}">{escape(name)}</text>'
            f'<text x="{x}" y="{166 if fire else 146}" font-size="12" fill="#a9fef7">{escape(note)}</text>'
        )
    lines = "".join(f'<path d="M{152 * i} 28V167" stroke="#e4e2e2"/>' for i in range(1, 5))
    label = ", ".join(f"{name}: {value:,}" for value, name, _ in columns)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="195" viewBox="0 0 760 195" role="img" aria-label="{escape(label)}">
<rect x=".5" y=".5" width="759" height="194" rx="10" fill="#141321" stroke="#e4e2e2"/>{lines}
<g text-anchor="middle" font-family="'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif">{out}</g>
</svg>
"""


def calendar_card(days):
    """The last year, a column for each week from Sunday on, as GitHub's profile shows it."""
    start = days[-1][0] - timedelta(days=365)
    start -= timedelta(days=(start.weekday() + 1) % 7)
    shown = [d for d in days if d[0] >= start]
    cells = months = ""
    for day, count, level in shown:
        week, row = divmod((day - start).days, 7)
        cells += f'<rect x="{50 + 13 * week}" y="{62 + 13 * row}" width="10" height="10" rx="2" fill="{GREENS[level]}"/>'
        if day.day == 1 and week < 52:
            months += f'<text x="{50 + 13 * week}" y="54">{day:%b}</text>'
    names = "".join(f'<text x="18" y="{71 + 13 * row}">{name}</text>' for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")))
    key = "".join(f'<rect x="{645 + 13 * i}" y="166" width="10" height="10" rx="2" fill="{c}"/>' for i, c in enumerate(GREENS))
    title = f"{sum(d[1] for d in shown if d[0] >= days[-1][0] - timedelta(days=365)):,} contributions in the last year"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="195" viewBox="0 0 760 195" role="img" aria-label="{title}">
<rect x=".5" y=".5" width="759" height="194" rx="8" fill="#0d1117" stroke="#30363d"/>
<g font-family="'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif" font-size="11" fill="#e6edf3"><text x="18" y="28" font-size="15">{title}</text>{months}{names}
<text x="612" y="175" fill="#9198a1">Less</text>{key}<text x="715" y="175" fill="#9198a1">More</text></g>
{cells}
</svg>
"""


def main():
    me = ask("{ viewer { login createdAt organizations(first: 100) { nodes { login } } } }")["viewer"]
    mine = list(repos("viewer", "query($after: String) { viewer { %s } }" % (REPOS % "ownerAffiliations: OWNER")))
    for org in me["organizations"]["nodes"]:
        query = "query($after: String, $org: String!) { organization(login: $org) { %s } }" % (REPOS % "isFork: false")
        mine += repos("organization", query, org=org["login"])

    sizes, colors = Counter(), {}
    for edge in (e for r in mine for e in r["languages"]["edges"]):
        sizes[edge["node"]["name"]] += edge["size"]
        colors[edge["node"]["name"]] = edge["node"]["color"]

    now, done, days, years = datetime.now(timezone.utc), Counter(), [], {}
    for year in range(int(me["createdAt"][:4]), now.year + 1):
        part = ask(
            """query($from: DateTime!, $to: DateTime!) { viewer { contributionsCollection(from: $from, to: $to) {
              totalCommitContributions totalPullRequestContributions totalIssueContributions
              contributionCalendar { totalContributions weeks { contributionDays {
                date contributionCount contributionLevel } } } } } }""",
            **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"},
        )["viewer"]["contributionsCollection"]
        calendar = part.pop("contributionCalendar")
        years[year] = calendar["totalContributions"]
        done.update(part)
        days += [
            (date.fromisoformat(d["date"]), d["contributionCount"], LEVELS.index(d["contributionLevel"]))
            for week in calendar["weeks"]
            for d in week["contributionDays"]
        ]

    joined = date.fromisoformat(me["createdAt"][:10])
    # The person's day may be one ahead of UTC's.
    last = max((d[0] for d in days if d[1]), default=now.date())
    today = max(now.date(), last)
    days = [d for d in days if joined <= d[0] <= today]
    total = sum(years.values())
    longest, current = streaks(days, today)
    since = f"{joined:%b} {joined.day}, {joined.year}"
    note = f"{len(mine)} repositories, private and organisations included · {now:%d %b %Y}"
    numbers = [
        (total, "Total Contributions", f"{since} - Present"),
        (current[0], "Current Streak", say(*current[1:], today)),
        (longest[0], "Longest Streak", say(*longest[1:], today)),
    ]
    commits = (done["totalCommitContributions"], "Commits", "Private included")
    pulls = (done["totalPullRequestContributions"], "Pull Requests", "Private included")
    rows = shares(sizes)
    for folder in ("cards", "data"):
        (ROOT / folder).mkdir(exist_ok=True)
    (ROOT / "cards/languages.svg").write_text(languages_card(rows, colors, note), "utf-8")
    (ROOT / "cards/stats.svg").write_text(stats_card([commits, *numbers, pulls]), "utf-8")
    (ROOT / "cards/contributions.svg").write_text(calendar_card(days), "utf-8")
    page = {
        "updated": f"{now:%d %b %Y}",
        "numbers": numbers,
        "languages": [(name, round(share, 1), colors.get(name) or "#8b949e") for name, share in rows],
        "years": years,
        "first": days[0][0].isoformat(),
        "counts": [d[1] for d in days],
        "levels": "".join(str(d[2]) for d in days),
    }
    (ROOT / "data/profile.js").write_text(f"window.PROFILE = {json.dumps(page, ensure_ascii=False)};\n", "utf-8")
    print(commits, *numbers, pulls, *rows, sep="\n")


if __name__ == "__main__":
    assert shares(Counter(a=3, b=1), top=1) == [("a", 75.0), ("Other", 25.0)]
    d = [date(2026, 1, n) for n in range(1, 7)]
    runs = [(d[0], 1, 1), (d[1], 2, 1), (d[2], 0, 0), (d[3], 1, 1), (d[4], 1, 1), (d[5], 0, 0)]
    assert streaks(runs, d[5]) == ((2, d[0], d[1]), (2, d[3], d[4]))
    main()
