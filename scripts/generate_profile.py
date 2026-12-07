#!/usr/bin/env python3
"""Generate Tactile R&D Monograph SVGs for DivyanshuSingh96's GitHub profile."""

from __future__ import annotations

import base64
import html
import io
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import re

import requests
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

USERNAME = os.getenv("GITHUB_USERNAME", "DivyanshuSingh96")
ROOT = Path(__file__).resolve().parent.parent
THEMES_PATH = ROOT / "assets" / "themes.json"
FONTS_DIR = ROOT / "fonts"
OUTPUT_DIR = ROOT / "output"

CURATED_PAIRS = [
    ("botanical", "matcha", "forest"),
    ("observatory", "sky", "aurora"),
    ("atelier", "sakura", "moonsakura"),
    ("studio", "peach", "ember"),
    ("monograph", "lavender", "midnight"),
    ("coastal", "ocean", "neon"),
]

FALLBACK_THEMES = {
    "matcha": {
        "name": "Matcha", "paper": "#FAFCF5", "ink": "#2F3F35",
        "muted": "#546C5D", "line": "#D3E1CC", "accent": "#9CCB9E",
        "accent_ink": "#27432E", "chip": "#E6F2E1", "band1": "#D5EBCF",
        "band2": "#EEF7E9", "tints": ["#E1F0DB", "#FBF1CF", "#DDEEF0"],
        "bg1": "#EDF6E8", "bg2": "#F7F3DF", "mode": "light",
    },
    "forest": {
        "name": "Forest Night", "paper": "#141D18", "ink": "#EAF5EC",
        "muted": "#A9C4B0", "line": "#2F4437", "accent": "#8FD3A1",
        "accent_ink": "#0F2E1A", "chip": "#1F2D25", "band1": "#26402F",
        "band2": "#1A271F", "tints": ["#27402F", "#37381E", "#1F3B3A"],
        "bg1": "#0C130F", "bg2": "#1D2E24", "chip_ink": "#BFE8CA",
        "blob2": "rgba(143,211,161,.12)", "mode": "dark",
    },
}

FONT_SPECS = [
    ("Fraunces", "fraunces", 700, "normal"),
    ("Fraunces", "fraunces", 500, "italic"),
    ("Zen Maru Gothic", "zen-maru-gothic", 400, "normal"),
    ("Zen Maru Gothic", "zen-maru-gothic", 700, "normal"),
    ("DM Mono", "dm-mono", 400, "normal"),
    ("DM Mono", "dm-mono", 500, "normal"),
    ("Caveat Brush", "caveat-brush", 400, "normal"),
]

STACK_COLUMNS = [
    (
        "01 / ML & RETRIEVAL",
        ["Python", "PyTorch", "FAISS", "TensorFlow", "scikit-learn", "OpenCV"],
    ),
    (
        "02 / BACKEND & SYSTEMS",
        ["C++", "FastAPI", "Django", "PostgreSQL", "Redis", "Docker", "AWS", "Linux"],
    ),
    (
        "03 / CRAFT & WORKFLOW",
        ["Git", "Vim", "Bash", "VS Code", "Figma"],
    ),
]


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def load_theme_pair() -> tuple[dict[str, Any], dict[str, Any]]:
    themes = FALLBACK_THEMES.copy()
    if THEMES_PATH.exists():
        themes.update(json.loads(THEMES_PATH.read_text(encoding="utf-8")))

    override = os.getenv("THEME_PAIR", "").strip().lower()
    if ":" in override:
        l_key, d_key = [p.strip() for p in override.split(":", 1)]
        if l_key in themes and d_key in themes:
            return themes[l_key], themes[d_key]
    elif override:
        for pair_name, l_key, d_key in CURATED_PAIRS:
            if override == pair_name and l_key in themes and d_key in themes:
                return themes[l_key], themes[d_key]

    day_index = datetime.now(timezone.utc).timetuple().tm_yday % len(CURATED_PAIRS)
    _, l_key, d_key = CURATED_PAIRS[day_index]
    return themes.get(l_key, FALLBACK_THEMES["matcha"]), themes.get(
        d_key, FALLBACK_THEMES["forest"]
    )


class FontManager:
    """Auto-discovers local WOFF2 fonts and subsets them per SVG."""

    def __init__(self, fonts_dir: Path) -> None:
        self.files: dict[tuple[str, int, str], Path] = {}
        for family, folder, weight, style in FONT_SPECS:
            path = self._find_woff2(fonts_dir / folder, weight, style)
            if path:
                self.files[(family, weight, style)] = path

    @staticmethod
    def _find_woff2(folder: Path, weight: int, style: str) -> Path | None:
        if not folder.exists():
            return None
        candidates = sorted(folder.glob("*.woff2"))
        if not candidates:
            return None

        def score(p: Path) -> int:
            name = p.name.lower()
            pts = 0
            if "latin-ext" not in name and "latin" in name:
                pts += 20
            elif "latin" in name:
                pts += 10
            if str(weight) in name:
                pts += 15
            if style == "italic" and "italic" in name:
                pts += 15
            elif style == "normal" and "italic" not in name:
                pts += 12
            return pts

        best = max(candidates, key=score)
        if style == "italic" and "italic" not in best.name.lower():
            return None
        return best

    def build_css(self, text_corpus: str) -> str:
        chars = "".join(sorted(set(text_corpus + "0123456789.-/·+")))
        rules: list[str] = []
        for (family, weight, style), path in self.files.items():
            try:
                font = TTFont(str(path))
                opts = Options()
                opts.flavor = "woff2"
                opts.layout_features = ["kern", "liga"]
                subsetter = Subsetter(options=opts)
                subsetter.populate(text=chars)
                subsetter.subset(font)
                buf = io.BytesIO()
                font.save(buf)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                rules.append(
                    f"@font-face{{font-family:'{family}';font-weight:{weight};"
                    f"font-style:{style};src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
                )
            except Exception:
                continue
        return "\n".join(rules)


def fetch_pypi_version(package: str = "machyon") -> str:
    try:
        r = requests.get(f"https://pypi.org/pypi/{package}/json", timeout=8)
        if r.ok:
            return f"v{r.json()['info']['version']}"
    except Exception:
        pass
    return "v1.2.3"


def fetch_github_data(username: str) -> dict[str, Any]:
    token = os.getenv("PROFILE_TOKEN") or os.getenv("GITHUB_TOKEN")
    fallback = {
        "total_contributions": 412,
        "weeks": [
            {"contributionDays": [{"contributionCount": (w * 3 + d) % 7, "date": "2026-01-01"} for d in range(7)]}
            for w in range(52)
        ],
        "repos": {
            "machyon": {"stars": 14, "lang": "Python"},
            "AiMi-Anime-RAG-System": {"stars": 8, "lang": "Python"},
            "AnimeX": {"stars": 5, "lang": "JavaScript"},
            "stylizers": {"stars": 6, "lang": "Python"},
        },
        "languages": [("Python", 64.0), ("C++", 16.0), ("JavaScript", 12.0), ("HTML", 8.0)],
        "latest_repo": "machyon",
    }
    if not token:
        return fallback

    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
              }
            }
          }
        }
        repositories(first: 60, ownerAffiliations: OWNER, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
          nodes {
            name
            stargazerCount
            primaryLanguage { name }
            languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
      }
    }
    """
    try:
        res = requests.post(
            "https://api.github.com/graphql",
            json={"query": query, "variables": {"login": username}},
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
        )
        res.raise_for_status()
        payload = res.json()["data"]["user"]
        cal = payload["contributionsCollection"]["contributionCalendar"]
        repo_nodes = payload["repositories"]["nodes"]

        repo_map = fallback["repos"].copy()
        lang_bytes: dict[str, int] = {}
        latest_repo = "machyon"

        for idx, node in enumerate(repo_nodes):
            name = node["name"]
            if idx == 0 and name != username:
                latest_repo = name
            repo_map[name] = {
                "stars": node["stargazerCount"],
                "lang": (node["primaryLanguage"] or {}).get("name", "Python"),
            }
            for edge in node["languages"]["edges"]:
                lname = edge["node"]["name"]
                if lname not in {"TeX", "Jupyter Notebook"}:
                    lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]

        total_bytes = sum(lang_bytes.values()) or 1
        top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:4]
        languages = [(k, round(v * 100 / total_bytes, 1)) for k, v in top_langs]

        return {
            "total_contributions": cal["totalContributions"],
            "weeks": cal["weeks"][-52:],
            "repos": repo_map,
            "languages": languages or fallback["languages"],
            "latest_repo": latest_repo,
        }
    except Exception:
        return fallback


def theme_tokens(t: dict[str, Any]) -> dict[str, Any]:
    is_dark = t.get("mode") == "dark"
    return {
        **t,
        "is_dark": is_dark,
        "chip_text": t.get("chip_ink", t["accent_ink"]) if is_dark else t["accent_ink"],
        "highlight": t["accent"] if is_dark else t["accent_ink"],
        "aura": t.get("blob2", "rgba(255,255,255,0.06)") if is_dark else t["band1"],
    }


def wrap_svg(
    width: int,
    height: int,
    theme: dict[str, Any],
    fonts: FontManager,
    corpus: str,
    body: str,
    extra_css: str = "",
) -> str:
    t = theme_tokens(theme)
    font_css = fonts.build_css(corpus)
    aura_block = ""
    if t["is_dark"]:
        aura_block = (
            f'<radialGradient id="aura" cx="82%" cy="32%" r="55%">'
            f'<stop offset="0%" stop-color="{t["accent"]}" stop-opacity="0.18"/>'
            f'<stop offset="100%" stop-color="{t["paper"]}" stop-opacity="0"/>'
            f"</radialGradient>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
<defs>
  <linearGradient id="frameBg" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="{t['bg1']}"/>
    <stop offset="100%" stop-color="{t['bg2']}"/>
  </linearGradient>
  {aura_block}
</defs>
<style>
{font_css}
.serif {{ font-family: 'Fraunces', Georgia, serif; }}
.sans  {{ font-family: 'Zen Maru Gothic', system-ui, -apple-system, sans-serif; }}
.mono  {{ font-family: 'DM Mono', ui-monospace, SFMono-Regular, monospace; }}
.hand  {{ font-family: 'Caveat Brush', cursive; }}
@keyframes pulse {{ 0%, 100% {{ opacity: 0.95; }} 50% {{ opacity: 0.35; }} }}
@keyframes trace {{ to {{ stroke-dashoffset: -28; }} }}
.pulse {{ animation: pulse 3.4s ease-in-out infinite; }}
.trace {{ stroke-dasharray: 4 5; animation: trace 3.2s linear infinite; }}
@media (prefers-reduced-motion: reduce) {{
  .pulse, .trace {{ animation: none; }}
}}
{extra_css}
</style>
<rect width="{width}" height="{height}" rx="20" fill="url(#frameBg)"/>
<rect x="7" y="7" width="{width - 14}" height="{height - 14}" rx="15" fill="{t['paper']}" stroke="{t['line']}" stroke-width="1.2"/>
{f'<rect x="7" y="7" width="{width - 14}" height="{height - 14}" rx="15" fill="url(#aura)"/>' if t['is_dark'] else ''}
{body}
</svg>"""


def render_hero(theme: dict[str, Any], fonts: FontManager, gh: dict[str, Any]) -> str:
    t = theme_tokens(theme)
    # Build generative 30-day cryptographic lattice on right panel
    recent_days = [
        d["contributionCount"]
        for w in gh["weeks"][-5:]
        for d in w["contributionDays"]
    ][-24:]
    max_c = max(recent_days) if recent_days else 1
    max_c = max(max_c, 1)

    nodes: list[tuple[float, float, int]] = []
    cols, rows = 6, 4
    for idx in range(cols * rows):
        r, c = divmod(idx, cols)
        jitter_x = math.sin(idx * 1.7) * 6.5
        jitter_y = math.cos(idx * 2.1) * 5.5
        x = 556 + c * 46 + jitter_x
        y = 58 + r * 46 + jitter_y
        val = recent_days[idx] if idx < len(recent_days) else 0
        nodes.append((x, y, val))

    edges_svg: list[str] = []
    for i, (x1, y1, v1) in enumerate(nodes):
        r, c = divmod(i, cols)
        if c + 1 < cols:
            x2, y2, _ = nodes[i + 1]
            edges_svg.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{t["line"]}" stroke-width="1"/>'
            )
        if r + 1 < rows:
            x2, y2, _ = nodes[i + cols]
            edges_svg.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{t["line"]}" stroke-width="1"/>'
            )
        if r + 1 < rows and c + 1 < cols and (v1 > 0 or i % 3 == 0):
            x2, y2, _ = nodes[i + cols + 1]
            edges_svg.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{t["accent"]}" stroke-opacity="0.35" stroke-width="1"/>'
            )

    nodes_svg: list[str] = []
    ranked = sorted(range(len(nodes)), key=lambda i: nodes[i][2], reverse=True)
    pulse_set = set(ranked[:3])
    for i, (x, y, val) in enumerate(nodes):
        ratio = val / max_c
        radius = 2.8 + ratio * 3.8
        fill = t["accent"] if ratio > 0.35 else t["band1"]
        cls = ' class="pulse"' if i in pulse_set else ""
        nodes_svg.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.1f}" fill="{fill}" stroke="{t["paper"]}" stroke-width="1.2"{cls}/>'
        )

    pills = [
        ("PQ-V2X Protocol", 38, 134),
        ("Under 3 ms CPU Search", 182, 166),
        ("263k+ Image Pipeline", 358, 152),
    ]
    pills_svg = "".join(
        f'<rect x="{x}" y="196" width="{w}" height="28" rx="14" fill="{t["chip"]}" stroke="{t["line"]}" stroke-width="0.9"/>'
        f'<text x="{x + w / 2:.1f}" y="214" text-anchor="middle" class="mono" font-size="11" font-weight="500" fill="{t["chip_text"]}">{esc(label)}</text>'
        for label, x, w in pills
    )

    body = f"""
  <line x1="526" y1="26" x2="526" y2="234" stroke="{t['line']}" stroke-width="1" stroke-dasharray="3 4"/>
  <rect x="38" y="34" width="8" height="8" rx="4" fill="{t['accent']}" class="pulse"/>
  <text x="54" y="42" class="mono" font-size="11" font-weight="500" letter-spacing="1.2" fill="{t['muted']}">RESEARCH ENGINEER  /  SECURITY &amp; REAL-TIME SYSTEMS</text>

  <text x="38" y="96" class="serif" font-size="40" font-weight="700" fill="{t['ink']}">Divyanshu Singh</text>

  <text x="38" y="136" class="sans" font-size="14.5" font-weight="400" fill="{t['muted']}">
    I engineer systems that must be <tspan class="serif" font-style="italic" font-weight="500" fill="{t['highlight']}">secure and fast</tspan> at once:
  </text>
  <text x="38" y="160" class="sans" font-size="14.5" font-weight="400" fill="{t['muted']}">
    post-quantum V2X protocols, CPU search, and async Python.
  </text>

  {pills_svg}

  <text x="550" y="36" class="mono" font-size="10" fill="{t['muted']}">LATTICE // 24-DAY COMMIT SIGNAL</text>
  {''.join(edges_svg)}
  {''.join(nodes_svg)}
  <text x="802" y="232" text-anchor="end" class="mono" font-size="10" fill="{t['muted']}">DELHI, IN · {esc(t['name'].upper())}</text>
"""
    corpus = (
        "RESEARCH ENGINEER / SECURITY & REAL-TIME SYSTEMS Divyanshu Singh "
        "I engineer systems that must be secure and fast at the same time: "
        "post-quantum vehicular protocols, CPU retrieval, and high-throughput Python. "
        "PQ-V2X Protocol Under 3 ms CPU Search 263k+ Image Pipeline "
        f"LATTICE 24-DAY COMMIT SIGNAL DELHI, IN {t['name'].upper()}"
    )
    return wrap_svg(840, 260, theme, fonts, corpus, body)

def load_opa_artwork(is_dark: bool, fallback_svg: str) -> str:
    opa_dir = ROOT / "assets" / "opa"
    candidates = (
        [opa_dir / "opa-symbol-dark.svg", opa_dir / "opa-symbol-light.svg"]
        if is_dark
        else [opa_dir / "opa-symbol-light.svg", opa_dir / "opa-symbol-dark.svg"]
    )
    for path in candidates:
        if path.exists():
            raw = path.read_text(encoding="utf-8")
            vb_match = re.search(r'viewBox="([^"]+)"', raw)
            view_box = vb_match.group(1) if vb_match else "0 0 200 200"
            inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", raw, flags=re.DOTALL)
            return (
                f'<svg x="617" y="20" width="170" height="152" '
                f'viewBox="{esc(view_box)}" preserveAspectRatio="xMidYMid meet">'
                f"{inner}</svg>"
            )
    return fallback_svg

def render_machyon(theme: dict[str, Any], fonts: FontManager, gh: dict[str, Any], version: str) -> str:
    t = theme_tokens(theme)
    stars = gh["repos"].get("machyon", {}).get("stars", 0)
    chamber = t["tints"][0]

    fallback_opa_svg = f"""
    <g transform="translate(698, 104)">
      <ellipse cx="0" cy="48" rx="68" ry="12" fill="{t['band1']}" opacity="0.55"/>
      <path d="M -52,8 C -34,-24 22,-28 54,-8 C 68,2 68,22 48,26 C 18,32 -32,26 -52,8 Z"
            fill="{t['accent']}" stroke="{t['ink']}" stroke-width="2.2"/>
      <path d="M -20,-12 Q -16,8 -20,24 M 2,-16 Q 6,8 2,26 M 24,-14 Q 28,8 24,25"
            fill="none" stroke="{t['paper']}" stroke-width="1.8" stroke-linecap="round" opacity="0.8"/>
      <path d="M 52,2 C 74,-12 86,-2 76,12 C 86,20 72,30 50,18 Z"
            fill="{t['band1']}" stroke="{t['ink']}" stroke-width="2"/>
      <path d="M -48,12 C -68,14 -82,4 -88,-6" fill="none" stroke="{t['ink']}" stroke-width="3.2" stroke-linecap="round"/>
      <path d="M -88,-6 L -95,-11 M -88,-6 L -95,-1" stroke="{t['ink']}" stroke-width="2.2" stroke-linecap="round"/>
      <g stroke="{t['ink']}" stroke-width="1.6">
        <line x1="-38" y1="-10" x2="-46" y2="-28"/><circle cx="-46" cy="-30" r="4.2" fill="{t['paper']}"/>
        <line x1="-30" y1="-14" x2="-34" y2="-34"/><circle cx="-34" cy="-36" r="4.5" fill="{t['paper']}"/>
        <line x1="-22" y1="-16" x2="-22" y2="-36"/><circle cx="-22" cy="-38" r="4.2" fill="{t['paper']}"/>
        <line x1="-14" y1="-16" x2="-10" y2="-34"/><circle cx="-10" cy="-36" r="4.5" fill="{t['paper']}"/>
        <line x1="-6"  y1="-14" x2="2"   y2="-28"/><circle cx="2"   cy="-30" r="4.2" fill="{t['paper']}"/>
      </g>
      <circle cx="-46" cy="-30" r="1.8" fill="{t['ink']}"/>
      <circle cx="-34" cy="-36" r="1.8" fill="{t['ink']}"/>
      <circle cx="-22" cy="-38" r="1.8" fill="{t['ink']}"/>
      <circle cx="-10" cy="-36" r="1.8" fill="{t['ink']}"/>
      <circle cx="2"   cy="-30" r="1.8" fill="{t['ink']}"/>
    </g>
    """
    opa_svg = load_opa_artwork(t["is_dark"], fallback_opa_svg)

    body = f"""
  <clipPath id="machyonRight">
    <rect x="572" y="7" width="261" height="211" rx="14"/>
  </clipPath>
  <rect x="572" y="7" width="261" height="211" fill="{chamber}" clip-path="url(#machyonRight)"/>
  <line x1="572" y1="7" x2="572" y2="218" stroke="{t['line']}" stroke-width="1.2"/>

  <text x="38" y="42" class="mono" font-size="11" font-weight="500" letter-spacing="1.2" fill="{t['muted']}">01 / FLAGSHIP OPEN-SOURCE LIBRARY</text>
  <text x="38" y="84" class="serif" font-size="34" font-weight="700" fill="{t['ink']}">Machyon</text>
  <rect x="192" y="60" width="68" height="24" rx="12" fill="{t['chip']}"/>
  <text x="226" y="76" text-anchor="middle" class="mono" font-size="11" font-weight="500" fill="{t['chip_text']}">{esc(version)}</text>

  <text x="38" y="116" class="sans" font-size="14.5" fill="{t['muted']}">Every image, Mach speed, zero lost. Async image downloader for Python</text>
  <text x="38" y="138" class="sans" font-size="14.5" fill="{t['muted']}">forged in the Amazon ML Challenge across <tspan font-weight="700" fill="{t['ink']}">263,859 images</tspan>.</text>

  <rect x="38" y="162" width="214" height="34" rx="10" fill="{t['band2']}" stroke="{t['line']}" stroke-width="1"/>
  <text x="52" y="184" class="mono" font-size="13" font-weight="500" fill="{t['ink']}">$ pip install machyon</text>

  <rect x="266" y="162" width="108" height="34" rx="10" fill="{t['chip']}"/>
  <text x="320" y="184" text-anchor="middle" class="mono" font-size="12" font-weight="500" fill="{t['chip_text']}">★ {stars} stars</text>

  <rect x="386" y="162" width="146" height="34" rx="10" fill="{t['chip']}"/>
  <text x="459" y="184" text-anchor="middle" class="mono" font-size="12" font-weight="500" fill="{t['chip_text']}">PyPI · Docs →</text>

  {opa_svg}
  <path d="M 622,172 Q 642,162 652,148" fill="none" stroke="{t['highlight']}" stroke-width="1.5" stroke-linecap="round"/>
  <text x="698" y="196" text-anchor="middle" class="hand" font-size="17" fill="{t['highlight']}">meet Opa, 5 eyes &amp; zero drops!</text>
"""
    corpus = (
        f"01 / FLAGSHIP OPEN-SOURCE LIBRARY Machyon {version} "
        "Every image, Mach speed, zero lost. Async image downloader for Python "
        "forged in the Amazon ML Challenge across 263,859 images. "
        f"$ pip install machyon ★ {stars} stars PyPI Docs → meet Opa, 5 eyes & zero drops!"
    )
    return wrap_svg(840, 225, theme, fonts, corpus, body)


def render_pqv2x(theme: dict[str, Any], fonts: FontManager) -> str:
    t = theme_tokens(theme)
    body = f"""
  <path d="M 8,22 Q 8,8 22,8 L 392,8 Q 406,8 406,22 L 406,44 L 8,44 Z" fill="{t['band1']}"/>
  <line x1="8" y1="44" x2="406" y2="44" stroke="{t['line']}" stroke-width="1"/>
  <text x="26" y="30" class="mono" font-size="11" font-weight="500" letter-spacing="1.1" fill="{t['chip_text']}">02 / APPLIED CRYPTOGRAPHY RESEARCH</text>

  <text x="26" y="82" class="serif" font-size="25" font-weight="700" fill="{t['ink']}">Post-Quantum V2X</text>
  <text x="26" y="108" class="sans" font-size="13.5" fill="{t['muted']}">Resilient asynchronous security protocol</text>
  <text x="26" y="128" class="sans" font-size="13.5" fill="{t['muted']}">built for real-time connected vehicles.</text>

  <rect x="26" y="148" width="362" height="62" rx="12" fill="{t['band2']}" stroke="{t['line']}" stroke-width="1"/>
  <g transform="translate(46, 179)">
    <rect x="0" y="-14" width="66" height="28" rx="8" fill="{t['paper']}" stroke="{t['line']}"/>
    <text x="33" y="4" text-anchor="middle" class="mono" font-size="10.5" fill="{t['ink']}">NODE A</text>

    <line x1="68" y1="0" x2="122" y2="0" stroke="{t['accent']}" stroke-width="2" class="trace"/>

    <polygon points="158,-18 186,-8 186,10 158,20 130,10 130,-8" fill="{t['chip']}" stroke="{t['accent']}" stroke-width="1.6"/>
    <text x="158" y="4" text-anchor="middle" class="mono" font-size="10" font-weight="500" fill="{t['chip_text']}">PQ</text>

    <line x1="188" y1="0" x2="244" y2="0" stroke="{t['accent']}" stroke-width="2" class="trace"/>

    <rect x="246" y="-14" width="76" height="28" rx="8" fill="{t['paper']}" stroke="{t['line']}"/>
    <text x="284" y="4" text-anchor="middle" class="mono" font-size="10.5" fill="{t['ink']}">VEHICLE</text>
  </g>
"""
    corpus = (
        "02 / APPLIED CRYPTOGRAPHY RESEARCH Post-Quantum V2X "
        "Resilient asynchronous security protocol built for real-time connected vehicles. "
        "NODE A PQ VEHICLE"
    )
    return wrap_svg(414, 235, theme, fonts, corpus, body)


def render_aimi(theme: dict[str, Any], fonts: FontManager, gh: dict[str, Any]) -> str:
    t = theme_tokens(theme)
    stars = gh["repos"].get("AiMi-Anime-RAG-System", {}).get("stars", 0)
    body = f"""
  <path d="M 8,22 Q 8,8 22,8 L 392,8 Q 406,8 406,22 L 406,44 L 8,44 Z" fill="{t['tints'][2]}"/>
  <line x1="8" y1="44" x2="406" y2="44" stroke="{t['line']}" stroke-width="1"/>
  <text x="26" y="30" class="mono" font-size="11" font-weight="500" letter-spacing="1.1" fill="{t['chip_text']}">03 / SEMANTIC RETRIEVAL</text>
  <text x="388" y="30" text-anchor="end" class="mono" font-size="11" fill="{t['muted']}">★ {stars}</text>

  <text x="26" y="82" class="serif" font-size="25" font-weight="700" fill="{t['ink']}">AiMi</text>
  <text x="26" y="108" class="sans" font-size="13.5" fill="{t['muted']}">FAISS semantic anime search &amp; discovery</text>
  <text x="26" y="128" class="sans" font-size="13.5" fill="{t['muted']}">answering queries in under 3 ms on CPU.</text>

  <rect x="26" y="148" width="362" height="62" rx="12" fill="{t['band2']}" stroke="{t['line']}" stroke-width="1"/>
  <text x="40" y="169" class="mono" font-size="10" fill="{t['muted']}">TYPICAL API</text>
  <rect x="132" y="160" width="214" height="10" rx="5" fill="{t['line']}"/>
  <text x="376" y="169" text-anchor="end" class="mono" font-size="10" fill="{t['muted']}">~120ms</text>

  <text x="40" y="196" class="mono" font-size="10.5" font-weight="500" fill="{t['ink']}">AiMi (CPU)</text>
  <rect x="132" y="186" width="24" height="12" rx="6" fill="{t['accent']}"/>
  <text x="164" y="196" class="mono" font-size="11" font-weight="500" fill="{t['highlight']}">&lt; 3 ms</text>
  <text x="374" y="197" text-anchor="end" class="hand" font-size="16" fill="{t['highlight']}">no GPU needed!</text>
"""
    corpus = (
        f"03 / SEMANTIC RETRIEVAL ★ {stars} AiMi "
        "FAISS semantic anime search & discovery answering queries in under 3 ms on CPU. "
        "TYPICAL API ~120ms AiMi (CPU) < 3 ms no GPU needed!"
    )
    return wrap_svg(414, 235, theme, fonts, corpus, body)


def render_archive_card(
    theme: dict[str, Any],
    fonts: FontManager,
    index: str,
    title: str,
    tagline: str,
    lang: str,
    stars: int,
    tint_idx: int,
) -> str:
    t = theme_tokens(theme)
    body = f"""
  <rect x="20" y="20" width="6" height="68" rx="3" fill="{t['tints'][tint_idx]}"/>
  <text x="40" y="34" class="mono" font-size="10.5" font-weight="500" letter-spacing="1" fill="{t['muted']}">{esc(index)}</text>
  <text x="390" y="34" text-anchor="end" class="mono" font-size="11" fill="{t['muted']}">{esc(lang)} · ★ {stars} →</text>

  <text x="40" y="64" class="serif" font-size="22" font-weight="700" fill="{t['ink']}">{esc(title)}</text>
  <text x="40" y="86" class="sans" font-size="13" fill="{t['muted']}">{esc(tagline)}</text>
"""
    corpus = f"{index} {lang} ★ {stars} → {title} {tagline}"
    return wrap_svg(414, 108, theme, fonts, corpus, body)


def render_stack(theme: dict[str, Any], fonts: FontManager) -> str:
    t = theme_tokens(theme)
    cols_svg: list[str] = []
    corpus_parts = ["SYSTEMS STACK"]

    col_width = 254
    gap = 12
    start_x = 27

    for idx, (heading, items) in enumerate(STACK_COLUMNS):
        cx = start_x + idx * (col_width + gap)
        tint = t["tints"][idx % len(t["tints"])]
        cols_svg.append(
            f'<rect x="{cx}" y="22" width="{col_width}" height="136" rx="12" fill="{tint}" stroke="{t["line"]}" stroke-width="0.9"/>'
            f'<text x="{cx + 14}" y="44" class="mono" font-size="10.5" font-weight="500" letter-spacing="0.8" fill="{t["chip_text"]}">{esc(heading)}</text>'
        )
        corpus_parts.append(heading)

        px, py = cx + 14, 58
        for item in items:
            corpus_parts.append(item)
            pw = max(46, int(len(item) * 7.2 + 20))
            if px + pw > cx + col_width - 12:
                px = cx + 14
                py += 31
            cols_svg.append(
                f'<rect x="{px}" y="{py}" width="{pw}" height="24" rx="8" fill="{t["paper"]}" stroke="{t["line"]}" stroke-width="0.8"/>'
                f'<text x="{px + pw / 2:.1f}" y="{py + 15.5:.1f}" text-anchor="middle" class="mono" font-size="11" fill="{t["ink"]}">{esc(item)}</text>'
            )
            px += pw + 7

    return wrap_svg(840, 180, theme, fonts, " ".join(corpus_parts), "".join(cols_svg))


def render_activity(
    theme: dict[str, Any],
    fonts: FontManager,
    gh: dict[str, Any],
    pair_label: str,
) -> str:
    t = theme_tokens(theme)
    weeks = gh["weeks"][-52:]
    counts = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    peak = max(counts) if counts else 1
    peak = max(peak, 1)

    stops = [t["band2"], t["band1"], t["tints"][0], t["accent"], t["ink"]]
    dots_svg: list[str] = []
    month_labels: list[str] = []
    last_month = ""

    for w_idx, week in enumerate(weeks):
        wx = 34 + w_idx * 10
        days = week["contributionDays"]
        if days:
            try:
                m_str = datetime.strptime(days[0]["date"], "%Y-%m-%d").strftime("%b")
            except Exception:
                m_str = ""
            if m_str and m_str != last_month and w_idx < 50:
                month_labels.append(
                    f'<text x="{wx}" y="54" class="mono" font-size="9.5" fill="{t["muted"]}">{m_str}</text>'
                )
                last_month = m_str

        for d_idx, day in enumerate(days[:7]):
            c = day["contributionCount"]
            if c == 0:
                fill = stops[0]
            else:
                bucket = min(4, 1 + int((c / peak) * 3.2))
                fill = stops[bucket]
            dy = 64 + d_idx * 13
            dots_svg.append(
                f'<rect x="{wx}" y="{dy}" width="7.5" height="7.5" rx="2.5" fill="{fill}"/>'
            )

    # Language bar on right panel
    lang_colors = [t["accent"], t["band1"], t["tints"][1], t["tints"][2]]
    bar_x, bar_w = 582, 224
    seg_x = float(bar_x)
    bar_svg: list[str] = []
    legend_svg: list[str] = []
    corpus_langs: list[str] = []

    for i, (lname, pct) in enumerate(gh["languages"]):
        sw = max(8.0, (pct / 100.0) * bar_w)
        col = lang_colors[i % len(lang_colors)]
        bar_svg.append(
            f'<rect x="{seg_x:.1f}" y="114" width="{sw:.1f}" height="10" fill="{col}"/>'
        )
        seg_x += sw
        lx = bar_x + (i % 2) * 116
        ly = 142 + (i // 2) * 20
        legend_svg.append(
            f'<circle cx="{lx + 4}" cy="{ly - 3.5}" r="4" fill="{col}" stroke="{t["line"]}" stroke-width="0.8"/>'
            f'<text x="{lx + 13}" y="{ly}" class="mono" font-size="10.5" fill="{t["ink"]}">{esc(lname)} {pct:.0f}%</text>'
        )
        corpus_langs.append(f"{lname} {pct:.0f}%")

    today_str = datetime.now(timezone.utc).strftime("%d %b %Y").upper()
    total_str = f"{gh['total_contributions']:,}"

    body = f"""
  <text x="34" y="34" class="mono" font-size="11" font-weight="500" letter-spacing="1.1" fill="{t['muted']}">LAST 52 WEEKS ON GITHUB</text>
  {''.join(month_labels)}
  {''.join(dots_svg)}

  <line x1="564" y1="26" x2="564" y2="178" stroke="{t['line']}" stroke-width="1"/>

  <text x="582" y="34" class="mono" font-size="10.5" fill="{t['muted']}">CONTRIBUTIONS</text>
  <text x="582" y="76" class="serif" font-size="36" font-weight="700" fill="{t['ink']}">{total_str}</text>

  <circle cx="586" cy="96" r="3.5" fill="{t['accent']}" class="pulse"/>
  <text x="596" y="100" class="mono" font-size="10.5" fill="{t['muted']}">ACTIVE: {esc(gh['latest_repo'])}</text>

  <clipPath id="langBar"><rect x="{bar_x}" y="114" width="{bar_w}" height="10" rx="5"/></clipPath>
  <g clip-path="url(#langBar)">{''.join(bar_svg)}</g>
  {''.join(legend_svg)}

  <path d="M 8,194 L 832,194 L 832,217 Q 832,231 818,231 L 22,231 Q 8,231 8,217 Z" fill="{t['band2']}"/>
  <line x1="8" y1="194" x2="832" y2="194" stroke="{t['line']}" stroke-width="1"/>
  <text x="34" y="216" class="mono" font-size="10" fill="{t['muted']}">THEME: {esc(pair_label)}  ·  UPDATED {today_str}  ·  FRAUNCES + ZEN MARU GOTHIC + DM MONO</text>
"""
    corpus = (
        f"LAST 52 WEEKS ON GITHUB Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec "
        f"CONTRIBUTIONS {total_str} ACTIVE: {gh['latest_repo']} {' '.join(corpus_langs)} "
        f"THEME: {pair_label} UPDATED {today_str} FRAUNCES + ZEN MARU GOTHIC + DM MONO"
    )
    return wrap_svg(840, 238, theme, fonts, corpus, body)

def render_nav_pill(theme: dict[str, Any], fonts: FontManager, label: str) -> str:
    t = theme_tokens(theme)
    font_css = fonts.build_css(f"{label} ↗")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="196" height="38" viewBox="0 0 196 38" role="img">
        <style>
        {font_css}
        .mono {{ font-family: 'DM Mono', ui-monospace, SFMono-Regular, monospace; }}
        </style>
        <rect x="1" y="1" width="194" height="36" rx="12" fill="{t['chip']}" stroke="{t['line']}" stroke-width="1.2"/>
        <circle cx="20" cy="19" r="3.5" fill="{t['accent']}"/>
        <text x="34" y="23" class="mono" font-size="12" font-weight="500" fill="{t['ink']}">{esc(label)}</text>
        <text x="178" y="23" text-anchor="end" class="mono" font-size="12" font-weight="500" fill="{t['highlight']}">↗</text>
    </svg>"""

def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    light_theme, dark_theme = load_theme_pair()
    pair_label = f"{light_theme['name'].upper()} x {dark_theme['name'].upper()}"

    fonts = FontManager(FONTS_DIR)
    gh = fetch_github_data(USERNAME)
    machyon_ver = fetch_pypi_version("machyon")

    animex = gh["repos"].get("AnimeX", {"stars": 0, "lang": "JavaScript"})
    stylizers = gh["repos"].get("stylizers", {"stars": 0, "lang": "Python"})

    for suffix, theme in (("light", light_theme), ("dark", dark_theme)):
        cards = {
            f"hero-{suffix}.svg": render_hero(theme, fonts, gh),
            f"machyon-{suffix}.svg": render_machyon(theme, fonts, gh, machyon_ver),
            f"card-pqv2x-{suffix}.svg": render_pqv2x(theme, fonts),
            f"card-aimi-{suffix}.svg": render_aimi(theme, fonts, gh),
            f"card-animex-{suffix}.svg": render_archive_card(
                theme, fonts, "04 / WEB", "AnimeX",
                "Interactive anime catalogue & discovery UI.",
                animex["lang"], animex["stars"], 0,
            ),
            f"card-stylizers-{suffix}.svg": render_archive_card(
                theme, fonts, "05 / FIRST PYPI", "stylizers",
                "Turns names into styled text. Written in school.",
                stylizers["lang"], stylizers["stars"], 1,
            ),
            f"stack-{suffix}.svg": render_stack(theme, fonts),
            f"activity-{suffix}.svg": render_activity(theme, fonts, gh, pair_label),
            f"pill-linkedin-{suffix}.svg": render_nav_pill(theme, fonts, "LinkedIn"),
            f"pill-email-{suffix}.svg": render_nav_pill(theme, fonts, "Email"),
            f"pill-docs-{suffix}.svg": render_nav_pill(theme, fonts, "Machyon Docs"),
            f"pill-opa-{suffix}.svg": render_nav_pill(theme, fonts, "Meet Opa"),
        }
        for filename, svg in cards.items():
            (OUTPUT_DIR / filename).write_text(svg, encoding="utf-8")

    print(f"Generated 24 SVGs for pair: {pair_label}")


if __name__ == "__main__":
    main()
