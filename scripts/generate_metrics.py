#!/usr/bin/env python3
"""Generate clean dark/light GitHub profile metrics SVGs from GraphQL API.

Uses zero third-party dependencies. Aggregates private repo activity and
language totals without ever exposing private repository names.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

GRAPHQL_URL = "https://api.github.com/graphql"
IGNORED_LANGUAGES = {"HTML", "CSS", "Batchfile", "Standard ML"}
FALLBACK_COLORS = {
    "Python": "#3572A5",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "PHP": "#4F5D95",
    "Common Lisp": "#3fb68b",
    "Shell": "#89e051",
    "Liquid": "#67b8de",
    "PowerShell": "#012456",
    "Rust": "#dea584",
    "Lua": "#000080",
}

QUERY = """
{
  viewer {
    login
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        isPrivate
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
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "tile_bg": "#161b22",
        "tile_border": "#21262d",
        "title": "#f0f6fc",
        "text": "#c9d1d9",
        "muted": "#8b949e",
        "bar_bg": "#21262d",
        "levels": {
            "NONE": "#161b22",
            "FIRST_QUARTILE": "#0e4429",
            "SECOND_QUARTILE": "#006d32",
            "THIRD_QUARTILE": "#26a641",
            "FOURTH_QUARTILE": "#39d353",
        },
        "cell_stroke": "#30363d",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "tile_bg": "#f6f8fa",
        "tile_border": "#e1e4e8",
        "title": "#1f2328",
        "text": "#24292f",
        "muted": "#59636e",
        "bar_bg": "#eaeef2",
        "levels": {
            "NONE": "#ebedf0",
            "FIRST_QUARTILE": "#9be9a8",
            "SECOND_QUARTILE": "#40c463",
            "THIRD_QUARTILE": "#30a14e",
            "FOURTH_QUARTILE": "#216e39",
        },
        "cell_stroke": "#d0d7de",
    },
}


def resolve_token() -> str | None:
    token = os.environ.get("METRICS_TOKEN", "").strip()
    if token:
        return token
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        return None
    try:
        out = subprocess.check_output(
            ["gh", "auth", "token"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        return out or None
    except (subprocess.SubprocessError, FileNotFoundError):
        return None


def fetch_viewer(token: str) -> dict:
    payload = json.dumps({"query": QUERY}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "bycandid-profile-metrics",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("errors"):
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data["data"]["viewer"]


def compute_stats(viewer: dict) -> dict:
    login = viewer["login"]
    repos = viewer["repositories"]["nodes"]
    non_profile_repos = [
        r for r in repos if r.get("name", "").lower() != login.lower()
    ]
    private_count = sum(1 for r in non_profile_repos if r.get("isPrivate"))

    calendar = viewer["contributionsCollection"]["contributionCalendar"]
    total_contributions = int(calendar["totalContributions"])
    weeks = calendar["weeks"]

    days = [d for w in weeks for d in w.get("contributionDays", [])]
    days.sort(key=lambda d: d["date"])

    active_days = sum(1 for d in days if int(d.get("contributionCount", 0)) > 0)
    longest_streak = 0
    current = 0
    for d in days:
        if int(d.get("contributionCount", 0)) > 0:
            current += 1
            if current > longest_streak:
                longest_streak = current
        else:
            current = 0

    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    for repo in non_profile_repos:
        edges = repo.get("languages", {}).get("edges", [])
        for edge in edges:
            node = edge.get("node") or {}
            name = node.get("name")
            size = int(edge.get("size", 0))
            if not name or size <= 0 or name in IGNORED_LANGUAGES:
                continue
            lang_bytes[name] = lang_bytes.get(name, 0) + size
            if name not in lang_colors:
                lang_colors[name] = (
                    node.get("color") or FALLBACK_COLORS.get(name) or "#8b949e"
                )

    sorted_langs = sorted(lang_bytes.items(), key=lambda item: -item[1])[:5]
    top_total = sum(size for _, size in sorted_langs)
    languages = []
    if top_total > 0:
        for name, size in sorted_langs:
            pct = (size / top_total) * 100.0
            languages.append(
                {
                    "name": name,
                    "color": lang_colors[name],
                    "pct": pct,
                }
            )
        # Keep displayed rounded percentages summing cleanly to 100.0%
        rounded = [round(item["pct"], 1) for item in languages]
        diff = round(100.0 - sum(rounded), 1)
        rounded[0] = round(rounded[0] + diff, 1)
        for item, r_pct in zip(languages, rounded):
            item["pct_rounded"] = r_pct

    return {
        "total_contributions": total_contributions,
        "repo_count": len(non_profile_repos),
        "private_count": private_count,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "languages": languages,
        "weeks": weeks,
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def render_svg(stats: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    width, height = 900, 302
    pad_x = 24
    inner_w = width - 2 * pad_x  # 852

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="GitHub activity metrics">',
        "  <defs>",
        "    <style>",
        '      .sans { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif; }',
        '      .mono { font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace; }',
        "    </style>",
        '    <clipPath id="lang-bar-clip">',
        f'      <rect x="{pad_x}" y="114" width="{inner_w}" height="8" rx="4"/>',
        "    </clipPath>",
        "  </defs>",
        "",
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" '
        f'fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>',
    ]

    # Top row: 4 KPI tiles
    tiles = [
        ("Contributions (12m)", f'{stats["total_contributions"]:,}', "includes private"),
        ("Repositories", str(stats["repo_count"]), "active systems"),
        ("Active Days", str(stats["active_days"]), "last 12 months"),
        ("Longest Streak", f'{stats["longest_streak"]}d', "consecutive days"),
    ]
    gap = 12
    tile_w = (inner_w - 3 * gap) / 4.0  # 204
    tile_y = 20
    tile_h = 64

    for idx, (label, value, caption) in enumerate(tiles):
        tx = pad_x + idx * (tile_w + gap)
        lines.append(
            f'  <rect x="{tx:.1f}" y="{tile_y}" width="{tile_w:.1f}" height="{tile_h}" rx="8" '
            f'fill="{t["tile_bg"]}" stroke="{t["tile_border"]}" stroke-width="1"/>'
        )
        lines.append(
            f'  <text x="{tx + 14:.1f}" y="{tile_y + 21}" class="sans" font-size="11" '
            f'font-weight="500" fill="{t["muted"]}">{escape(label)}</text>'
        )
        lines.append(
            f'  <text x="{tx + 14:.1f}" y="{tile_y + 49}" class="mono" font-size="22" '
            f'font-weight="700" fill="{t["title"]}">{escape(value)}</text>'
        )
        lines.append(
            f'  <text x="{tx + tile_w - 14:.1f}" y="{tile_y + 48}" class="sans" font-size="10.5" '
            f'text-anchor="end" fill="{t["muted"]}">{escape(caption)}</text>'
        )

    # Middle section: Top Languages
    lines.append(
        f'  <text x="{pad_x}" y="106" class="sans" font-size="11" font-weight="600" '
        f'fill="{t["muted"]}">TOP LANGUAGES</text>'
    )
    lines.append(
        f'  <text x="{width - pad_x}" y="106" class="sans" font-size="10.5" '
        f'text-anchor="end" fill="{t["muted"]}">HTML/CSS excluded</text>'
    )
    lines.append(
        f'  <rect x="{pad_x}" y="114" width="{inner_w}" height="8" rx="4" fill="{t["bar_bg"]}"/>'
    )

    languages = stats["languages"]
    if languages:
        lines.append('  <g clip-path="url(#lang-bar-clip)">')
        cur_x = float(pad_x)
        for i, lang in enumerate(languages):
            seg_w = (
                (pad_x + inner_w) - cur_x
                if i == len(languages) - 1
                else inner_w * (lang["pct"] / 100.0)
            )
            lines.append(
                f'    <rect x="{cur_x:.2f}" y="114" width="{max(seg_w, 0.0):.2f}" height="8" '
                f'fill="{escape(lang["color"])}"/>'
            )
            cur_x += seg_w
        lines.append("  </g>")

        # Aligned horizontal legend
        legend_y = 140
        item_w = inner_w / len(languages)
        for i, lang in enumerate(languages):
            lx = pad_x + i * item_w
            lines.append(
                f'  <circle cx="{lx + 4.5:.1f}" cy="{legend_y - 3.5:.1f}" r="4" '
                f'fill="{escape(lang["color"])}"/>'
            )
            lines.append(
                f'  <text x="{lx + 14:.1f}" y="{legend_y}" class="sans" font-size="11.5" '
                f'font-weight="500" fill="{t["text"]}">{escape(lang["name"])} '
                f'<tspan class="mono" font-size="11" fill="{t["muted"]}">'
                f'{lang["pct_rounded"]:.1f}%</tspan></text>'
            )
    else:
        lines.append(
            f'  <text x="{pad_x}" y="140" class="sans" font-size="11.5" fill="{t["muted"]}">'
            f'No language data available</text>'
        )

    # Bottom section: 52-Week Activity Heatmap
    lines.append(
        f'  <text x="{pad_x}" y="167" class="sans" font-size="11" font-weight="600" '
        f'fill="{t["muted"]}">52-WEEK ACTIVITY</text>'
    )

    # Legend squares (Less ... More) aligned right
    legend_levels = [
        "NONE",
        "FIRST_QUARTILE",
        "SECOND_QUARTILE",
        "THIRD_QUARTILE",
        "FOURTH_QUARTILE",
    ]
    legend_right = width - pad_x
    lines.append(
        f'  <text x="{legend_right}" y="167" class="sans" font-size="10.5" '
        f'text-anchor="end" fill="{t["muted"]}">More</text>'
    )
    sq_start = legend_right - 30 - 5 * 11
    lines.append(
        f'  <text x="{sq_start - 5}" y="167" class="sans" font-size="10.5" '
        f'text-anchor="end" fill="{t["muted"]}">Less</text>'
    )
    for i, lvl in enumerate(legend_levels):
        sx = sq_start + i * 11
        lines.append(
            f'  <rect x="{sx}" y="158.5" width="9" height="9" rx="2" '
            f'fill="{t["levels"][lvl]}"/>'
        )

    # Calendar grid: show most recent 53 weeks centered cleanly inside inner_w
    weeks = stats["weeks"][-53:]
    num_weeks = max(len(weeks), 1)
    cell = 11
    cell_gap = 3
    step = cell + cell_gap  # 14
    grid_w = num_weeks * step - cell_gap
    grid_x = pad_x + (inner_w - grid_w) / 2.0
    grid_y = 178

    for w_idx, week in enumerate(weeks):
        wx = grid_x + w_idx * step
        days = week.get("contributionDays", [])
        for d_idx, day in enumerate(days):
            if d_idx > 6:
                continue
            level = day.get("contributionLevel", "NONE")
            fill = t["levels"].get(level, t["levels"]["NONE"])
            wy = grid_y + d_idx * step
            stroke_attr = ""
            if level == "NONE":
                stroke_attr = f' stroke="{t["cell_stroke"]}" stroke-opacity="0.35" stroke-width="0.6"'
            lines.append(
                f'  <rect x="{wx:.1f}" y="{wy}" width="{cell}" height="{cell}" rx="2" '
                f'fill="{fill}"{stroke_attr}/>'
            )

    # Footer note inside card (never reveals private repo names)
    footer = f'Updated {stats["updated_date"]} UTC  &#183;  private repos aggregated'
    lines.append(
        f'  <text x="{width - pad_x}" y="290" class="mono" font-size="10" '
        f'text-anchor="end" fill="{t["muted"]}">{footer}</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main() -> int:
    token = resolve_token()
    if not token:
        print(
            "METRICS_TOKEN is not set; skipping metrics SVG regeneration.",
            file=sys.stderr,
        )
        return 0

    try:
        viewer = fetch_viewer(token)
    except (urllib.error.URLError, RuntimeError, KeyError, json.JSONDecodeError) as exc:
        print(f"Failed to fetch GitHub metrics: {exc}", file=sys.stderr)
        return 1

    stats = compute_stats(viewer)
    if stats["total_contributions"] == 0 and stats["private_count"] == 0:
        print(
            "Warning: API returned zero contributions and zero private repos; "
            "keeping existing SVG files untouched.",
            file=sys.stderr,
        )
        return 0

    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        out_path = assets_dir / f"metrics-{theme}.svg"
        out_path.write_text(render_svg(stats, theme), encoding="utf-8")

    print(
        f"Generated metrics SVGs: {stats['total_contributions']} contributions, "
        f"{stats['repo_count']} repos, {stats['active_days']} active days, "
        f"{stats['longest_streak']}d longest streak, {len(stats['languages'])} top languages."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
