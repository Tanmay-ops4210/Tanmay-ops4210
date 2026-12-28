#!/usr/bin/env python3
"""Generate a dark-mode profile-card.svg from GitHub's GraphQL API."""

import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

USERNAME = os.environ.get("GITHUB_USERNAME", "Tanmay-ops4210")
OUTPUT = os.environ.get("OUTPUT_PATH", "profile-card.svg")
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")

WIDTH, PAD = 500, 24
INNER = WIDTH - PAD * 2

LEVEL_COLORS = {
    "NONE": "#161b22",
    "FIRST_QUARTILE": "#0e4429",
    "SECOND_QUARTILE": "#0f8a5f",
    "THIRD_QUARTILE": "#12c780",
    "FOURTH_QUARTILE": "#2ef5a7",
}

HIGHLIGHTS = [
    ("B.Sc. CS (9.02 CGPA):", "SICES College · M.Sc. CS @ B.K. Birla"),
    ("Civic-Resolve:", "React, Express, PostgreSQL, Drizzle & Supabase"),
    ("NeuroForge AI Studio:", "full-stack AI media generation web app"),
    ("gnetic-optmisation:", "FastAPI + Vite · GA & GradientBoosting"),
    ("lod:", "active software build under Tanmay-ops4210"),
    ("MahaKaushalya 2025:", "shortlisted in Software App Development"),
    ("PracticalVault:", "offline Python/Jupyter tool built via Termux"),
    ("tanmaycodes.online:", "live portfolio · IndiaSkills 2025 & NIPAM"),
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            contributionLevel
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def safe_color(value: object, fallback: str = "#8b949e") -> str:
    return value if isinstance(value, str) and HEX_COLOR.fullmatch(value) else fallback


def fetch_github_data(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "tanmay-profile-card",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raise RuntimeError(f"GitHub API HTTP {err.code}: {err.read().decode('utf-8', 'replace')}") from err

    if body.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    user = (body.get("data") or {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user not found: {username}")
    return user


def compute_languages(repo_nodes: list[dict]) -> list[tuple[str, str, int]]:
    totals: dict[str, int] = {}
    colors: dict[str, str] = {}
    for repo in repo_nodes or []:
        edges = ((repo or {}).get("languages") or {}).get("edges") or []
        for edge in edges:
            size = int(edge.get("size") or 0)
            node = edge.get("node") or {}
            name = (node.get("name") or "").strip()
            if size <= 0 or not name:
                continue
            totals[name] = totals.get(name, 0) + size
            colors.setdefault(name, safe_color(node.get("color")))

    if not totals:
        return []

    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    if len(ranked) > 5:
        head = [(k, colors[k], v) for k, v in ranked[:4]]
        other_size = sum(v for _, v in ranked[4:])
        return head + [("Other", "#8b949e", other_size)]
    return [(k, colors[k], v) for k, v in ranked]


def render_svg(username: str, total_contribs: int, weeks: list[dict], langs: list[tuple[str, str, int]]) -> str:
    parts: list[str] = []
    font = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"

    # Header
    parts.append(f'<text x="{PAD}" y="42" fill="#f9fafb" font-size="20" font-weight="700" font-family="{font}">Tanmay Mogaveera 🇮🇳</text>')
    parts.append(f'<text x="{PAD}" y="63" fill="#9ca3af" font-size="12.5" font-family="{font}">Full-Stack Dev · M.Sc. CS @ B.K. Birla College</text>')
    parts.append(
        f'<text x="{PAD}" y="87" fill="#6b7280" font-size="11.5" font-family="{font}">'
        f'@{esc(username)}  ·  tanmaycodes.online  ·  Mumbai Region, India</text>'
    )

    # Segmented language bar
    bar_y = 108
    parts.append(f'<clipPath id="lang-bar"><rect x="{PAD}" y="{bar_y}" width="{INNER}" height="8" rx="4"/></clipPath>')
    total_bytes = sum(s for _, _, s in langs)
    if total_bytes > 0:
        cx = float(PAD)
        segs = []
        for idx, (_, color, size) in enumerate(langs):
            w = (PAD + INNER - cx) if idx == len(langs) - 1 else round(INNER * size / total_bytes, 2)
            segs.append(f'<rect x="{cx:.2f}" y="{bar_y}" width="{max(w, 0):.2f}" height="8" fill="{safe_color(color)}"/>')
            cx += w
        parts.append(f'<g clip-path="url(#lang-bar)">{"".join(segs)}</g>')

        step = INNER / len(langs)
        for idx, (name, color, _) in enumerate(langs):
            lx = PAD + idx * step
            label = name if len(name) <= 12 else name[:11] + "…"
            parts.append(f'<circle cx="{lx + 4:.1f}" cy="{bar_y + 22}" r="3.5" fill="{safe_color(color)}"/>')
            parts.append(f'<text x="{lx + 12:.1f}" y="{bar_y + 26}" fill="#d1d5db" font-size="10.5" font-family="{font}">{esc(label)}</text>')
    else:
        parts.append(f'<rect x="{PAD}" y="{bar_y}" width="{INNER}" height="8" rx="4" fill="#21262d"/>')
        parts.append(f'<text x="{PAD}" y="{bar_y + 26}" fill="#6b7280" font-size="10.5" font-family="{font}">No public language data yet</text>')

    # Contribution heatmap (last 22 weeks for chunky mobile-readable dots)
    label_y = 164
    parts.append(
        f'<text x="{PAD}" y="{label_y}" fill="#9ca3af" font-size="10.5" font-weight="600" letter-spacing="0.8" font-family="{font}">'
        f'{int(total_contribs):,} CONTRIBUTIONS IN THE LAST YEAR</text>'
    )
    parts.append(
        f'<text x="{PAD + INNER}" y="{label_y}" text-anchor="end" fill="#6b7280" font-size="9.5" letter-spacing="0.6" font-family="{font}">'
        f'LAST 22W</text>'
    )

    shown_weeks = weeks[-22:]
    cell, gap = 15, 5.5
    grid_w = max(len(shown_weeks), 1) * cell + max(len(shown_weeks) - 1, 0) * gap
    grid_x0 = PAD + (INNER - grid_w) / 2
    grid_y0 = 176
    for col, week in enumerate(shown_weeks):
        for row, day in enumerate((week or {}).get("contributionDays") or []):
            if row >= 7:
                break
            fill = LEVEL_COLORS.get(day.get("contributionLevel"), "#161b22")
            count = int(day.get("contributionCount") or 0)
            date_str = esc(day.get("date") or "")
            rx_x = grid_x0 + col * (cell + gap)
            ry_y = grid_y0 + row * (cell + gap)
            parts.append(
                f'<rect x="{rx_x:.1f}" y="{ry_y:.1f}" width="{cell}" height="{cell}" rx="4" fill="{fill}">'
                f'<title>{date_str}: {count} contributions</title></rect>'
            )

    # Compact project mini-cards (2-column row under the grid)
    card_y = 332
    parts.append(
        f'<rect x="{PAD}" y="{card_y}" width="220" height="58" rx="10" fill="#121519" stroke="#22272e"/>'
        f'<rect x="{PAD + 12}" y="{card_y + 14}" width="30" height="30" rx="7" fill="#0d3528"/>'
        f'<text x="{PAD + 27}" y="{card_y + 33}" text-anchor="middle" fill="#2ef5a7" font-size="11" font-weight="700" font-family="{font}">CR</text>'
        f'<text x="{PAD + 52}" y="{card_y + 26}" fill="#f3f4f6" font-size="12" font-weight="600" font-family="{font}">Civic-Resolve</text>'
        f'<text x="{PAD + 52}" y="{card_y + 42}" fill="#6b7280" font-size="10.5" font-family="{font}">React · Express · Postgres</text>'
    )
    c2 = PAD + 232
    parts.append(
        f'<rect x="{c2}" y="{card_y}" width="220" height="58" rx="10" fill="#121519" stroke="#22272e"/>'
        f'<circle cx="{c2 + 27}" cy="{card_y + 29}" r="15" fill="#0284c7"/>'
        f'<text x="{c2 + 27}" y="{card_y + 33}" text-anchor="middle" fill="#ffffff" font-size="11" font-weight="700" font-family="{font}">NF</text>'
        f'<text x="{c2 + 52}" y="{card_y + 26}" fill="#f3f4f6" font-size="12" font-weight="600" font-family="{font}">NeuroForge AI</text>'
        f'<text x="{c2 + 52}" y="{card_y + 42}" fill="#6b7280" font-size="10.5" font-family="{font}">AI Media Studio · Full-Stack</text>'
    )

    # Checkmark highlights
    hy = 418
    for lead, body in HIGHLIGHTS:
        parts.append(
            f'<g transform="translate({PAD},{hy - 9})">'
            f'<path d="M1 5.5L4.5 9L11 1.5" stroke="#2ef5a7" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'</g>'
            f'<text x="{PAD + 20}" y="{hy}" font-size="11.5" font-family="{font}">'
            f'<tspan fill="#f3f4f6" font-weight="600">{esc(lead)}</tspan> '
            f'<tspan fill="#9ca3af">{esc(body)}</tspan></text>'
        )
        hy += 24

    height = hy + 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{esc(username)} GitHub profile card">'
        f'<title>{esc(username)} GitHub Profile Card</title>'
        f'<desc>Dark-mode developer card showing languages, recent contributions, projects, and highlights.</desc>'
        f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="16" fill="#0a0c0e" stroke="#232830"/>'
        f'{"".join(parts)}</svg>\n'
    )


def self_test() -> None:
    assert compute_languages([{"languages": {"edges": [{"size": 0, "node": {"name": "Go", "color": "#00ADD8"}}]}}]) == []
    sample = compute_languages([
        {"languages": {"edges": [
            {"size": 100, "node": {"name": "TypeScript", "color": "#3178c6"}},
            {"size": 80, "node": {"name": "Python", "color": "bad-color"}},
            {"size": 60, "node": {"name": "JavaScript", "color": "#f1e05a"}},
            {"size": 40, "node": {"name": "CSS", "color": "#563d7c"}},
            {"size": 20, "node": {"name": "HTML", "color": "#e34c26"}},
            {"size": 10, "node": {"name": "Shell", "color": "#89e051"}},
        ]}}
    ])
    assert len(sample) == 5 and sample[1][1] == "#8b949e" and sample[-1] == ("Other", "#8b949e", 30)
    partial_week = [{"contributionDays": [{"contributionCount": 3, "date": "2026-12-28", "contributionLevel": "FOURTH_QUARTILE"}]}]
    svg = render_svg('x"<script>', 0, partial_week, sample)
    ET.fromstring(svg)  # fails loudly if any escaping or tag bug exists
    ET.fromstring(render_svg("empty", 0, [], []))
    print("self-test passed")


def main() -> int:
    if "--self-test" in sys.argv:
        self_test()
        return 0

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("Error: GITHUB_TOKEN is required", file=sys.stderr)
        return 1

    user = fetch_github_data(USERNAME, token)
    calendar = user["contributionsCollection"]["contributionCalendar"]
    langs = compute_languages(user["repositories"]["nodes"])
    svg = render_svg(USERNAME, calendar["totalContributions"], calendar["weeks"], langs)

    tmp_path = f"{OUTPUT}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    os.replace(tmp_path, OUTPUT)
    print(f"Wrote {OUTPUT} ({calendar['totalContributions']} contributions, {len(langs)} lang segments)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
