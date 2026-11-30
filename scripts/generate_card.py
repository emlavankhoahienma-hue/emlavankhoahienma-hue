#!/usr/bin/env python3
"""
Neofetch-style animated terminal profile SVG generator for GitHub README.

Keeps the classic Kali dark-navy terminal window form (ASCII art on the left,
key-value info + live GitHub stats + color palette on the right, animated
shell prompt at the bottom) with refined typography, contrast, and live stats.

Env vars:
  GITHUB_LOGIN          - GitHub username to fetch stats for (default: emlavankhoahienma-hue)
  DISPLAY_USER          - Handle shown in header/titlebar/prompt (default: ace4youblade)
  GITHUB_TOKEN          - Token for GraphQL contributions & higher rate limits (optional for REST)
  LATEST_RELEASE_REPO   - Repo name to pull latest release tag from (default: ai-smart-framing-camera)
  AVATAR_PATH           - Optional explicit image path to convert to ASCII instead of built-in art
  OUT_PATH              - Output SVG path (default: assets/profile.svg)
"""

import glob
import os
import sys
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape

GITHUB_LOGIN = os.environ.get("GITHUB_LOGIN", "emlavankhoahienma-hue").strip()
DISPLAY_USER = os.environ.get("DISPLAY_USER", "ace4youblade").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
LATEST_RELEASE_REPO = os.environ.get("LATEST_RELEASE_REPO", "ai-smart-framing-camera").strip()
LATEST_RELEASE_LABEL = "AlignAI Studio"
OUT_PATH = os.environ.get("OUT_PATH", "assets/profile.svg")

# ---------------------------------------------------------------------------
# Static profile fields (factual, concise, zero filler)
# ---------------------------------------------------------------------------
PROFILE_FIELDS = [
    ("Name", "VanKhoa"),
    ("Location", "Hai Phong, Vietnam"),
    ("Focus", "native iOS apps, camera/CV, utilities"),
    ("Stack.iOS", "Swift, SwiftUI, AVFoundation, Metal"),
    ("Stack.OnDevice", "Vision, CoreML, CoreImage, ARKit"),
    ("Stack.Systems", "Darwin/Mach, C++, Python, TypeScript"),
    ("Tooling", "Xcode, GitHub Actions (IPA CI), Git"),
]

# Real shell commands typed in the animated bottom prompt
PROMPT_COMMANDS = [
    "swift build -c release",
    "xcrun metal -v",
    "git status -sb",
    "gh release list --limit 5",
]

# ---------------------------------------------------------------------------
# Refined Kali terminal color scheme (high contrast, clean framing)
# ---------------------------------------------------------------------------
BG_COLOR = "#0b1120"
BORDER_COLOR = "#1e2c48"
TITLEBAR_COLOR = "#111a2e"
TITLEBAR_DIVIDER = "#1b2742"
TITLE_TEXT_COLOR = "#8496b8"
SECTION_DIVIDER = "#1c2842"

HEADER_COLOR = "#f04b5a"
LABEL_COLOR = "#e6edf7"
COLON_COLOR = "#5c6f91"
VALUE_COLOR = "#6ad1f7"

ART_EDGE_COLOR = "#2c7da3"     # anti-aliased edge (. :)
ART_HIGHLIGHT_COLOR = "#7ce0ff"  # lit upper-left (+)
ART_MID_COLOR = "#53c2ec"      # midtone (*)
ART_SHADOW_COLOR = "#349bc7"   # deeper core (# @)

PROMPT_FRAME_COLOR = "#4e6388"
PROMPT_PATH_COLOR = "#e6edf7"
CURSOR_COLOR = "#6ad1f7"

PALETTE = [
    "#16223a",
    "#f04b5a",
    "#3ddc84",
    "#f2c94c",
    "#4d8cff",
    "#a77bff",
    "#5dc9f2",
    "#dce6f5",
]

# Typography & animation tuning
FONT_STACK = (
    "'SF Mono', 'JetBrains Mono', 'Cascadia Mono', 'Fira Code', "
    "ui-monospace, Menlo, Consolas, 'Courier New', monospace"
)

PROMPT_TYPE_SPEED = 0.075
PROMPT_DELETE_SPEED = 0.04
PROMPT_HOLD_TIME = 1.3
PROMPT_GAP_TIME = 0.35
PROMPT_FONT_SIZE = 14
PROMPT_CHAR_W = 8.4  # 0.60em at 14px

CELL_W = 8.0
CELL_H = 14.4
ART_COLS = 32
TITLEBAR_H = 36

# Built-in Apple silhouette (32 cols x 20 rows, clean anti-aliased edge + smooth diagonal shading)
APPLE_ASCII = [
    "                    .:+:        ",
    "                  :*+++:        ",
    "                 *+++++         ",
    "                .*+++:          ",
    "        ..::.         ..::.     ",
    "    .:++++++++++:::+********:   ",
    "   ++++++++++++++************#. ",
    "  *+++++++++++++***********#*:  ",
    " +++++++++++++************#*    ",
    ".++++++++++++************#*     ",
    ":+++++++++++***********###:     ",
    ":++++++++++***********####*     ",
    ".++++++++************######.    ",
    " *++++++************########*   ",
    " .+++++***********############: ",
    "  :++************#############* ",
    "   :************#############*  ",
    "    .*********##############*   ",
    "      *******###**########*:    ",
    "        :***:.     .:***:.      ",
]

IMAGE_RAMP = " .:+*#@"


def find_avatar():
    explicit = os.environ.get("AVATAR_PATH", "").strip()
    if explicit and os.path.exists(explicit):
        return explicit
    for pattern in ("assets/avatar.*", "avatar.*", ".github/avatar.*"):
        matches = glob.glob(pattern)
        if matches:
            return matches[0]
    return None


def ascii_rows_from_image(path):
    """Convert a custom avatar image into contrast-normalized ASCII rows."""
    from PIL import Image
    import numpy as np

    img = Image.open(path).convert("RGBA")
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side))

    arr = np.array(img).astype(np.float32)
    rgb = arr[..., :3]
    alpha = arr[..., 3]
    has_real_alpha = alpha.min() < 250

    rows = max(1, round(ART_COLS * (CELL_W / CELL_H)))
    gray = Image.fromarray(rgb.astype(np.uint8)).convert("L").resize((ART_COLS, rows), Image.LANCZOS)
    gray_arr = np.array(gray).astype(np.float32)

    # Percentile stretch for crisp contrast
    lo, hi = np.percentile(gray_arr, (5, 95))
    if hi > lo:
        gray_norm = np.clip((gray_arr - lo) / (hi - lo), 0.0, 1.0)
    else:
        gray_norm = gray_arr / 255.0

    if has_real_alpha:
        mask = Image.fromarray(alpha.astype(np.uint8), mode="L").resize((ART_COLS, rows), Image.LANCZOS)
        mask_arr = np.array(mask).astype(np.float32) / 255.0
    else:
        mask_arr = np.ones_like(gray_norm)

    out_rows = []
    max_idx = len(IMAGE_RAMP) - 1
    for y in range(rows):
        chars = []
        for x in range(ART_COLS):
            if mask_arr[y, x] < 0.22:
                chars.append(" ")
                continue
            idx = min(max_idx, int(round(gray_norm[y, x] * max_idx)))
            chars.append(IMAGE_RAMP[idx])
        out_rows.append("".join(chars))
    return out_rows


def _char_tone_class(ch):
    if ch in ".:":
        return "art-edge"
    if ch == "+":
        return "art-hi"
    if ch == "*":
        return "art-mid"
    return "art-core"


def render_art_row_tspans(row):
    """Group consecutive chars sharing the same tone class into compact <tspan>s."""
    parts = []
    i = 0
    n = len(row)
    while i < n:
        ch = row[i]
        if ch == " ":
            j = i + 1
            while j < n and row[j] == " ":
                j += 1
            parts.append(row[i:j])
            i = j
            continue
        cls = _char_tone_class(ch)
        j = i + 1
        while j < n and row[j] != " " and _char_tone_class(row[j]) == cls:
            j += 1
        parts.append(f'<tspan class="{cls}">{xml_escape(row[i:j])}</tspan>')
        i = j
    return "".join(parts)


def build_prompt_typing_svg(commands, x, y):
    if not commands:
        commands = [""]

    durations = []
    for cmd in commands:
        n = max(1, len(cmd))
        durations.append(
            n * PROMPT_TYPE_SPEED + PROMPT_HOLD_TIME + n * PROMPT_DELETE_SPEED + PROMPT_GAP_TIME
        )
    total = sum(durations)
    max_w = max(len(c) for c in commands) * PROMPT_CHAR_W

    def pct(sec):
        return round(max(0.0, min(100.0, sec / total * 100.0)), 3)

    keyframes_css = []
    groups_svg = []
    cursor_events = [(0.0, 0.0, "steps(1, jump-end)")]
    t = 0.0

    for i, cmd in enumerate(commands):
        n = max(1, len(cmd))
        full_w = n * PROMPT_CHAR_W
        t_start = t
        t_type_end = t_start + n * PROMPT_TYPE_SPEED
        t_hold_end = t_type_end + PROMPT_HOLD_TIME
        t_delete_end = t_hold_end + n * PROMPT_DELETE_SPEED
        t = t_delete_end + PROMPT_GAP_TIME

        stops = [
            (0.0, 0.0, "steps(1, jump-end)"),
            (pct(t_start), 0.0, f"steps({n}, jump-end)"),
            (pct(t_type_end), full_w, "steps(1, jump-end)"),
            (pct(t_hold_end), full_w, f"steps({n}, jump-end)"),
            (pct(t_delete_end), 0.0, "steps(1, jump-end)"),
            (100.0, 0.0, "steps(1, jump-end)"),
        ]
        dedup = []
        for p, w, tf in stops:
            if dedup and dedup[-1][0] == p:
                dedup[-1] = (p, w, tf)
            else:
                dedup.append((p, w, tf))

        body = " ".join(
            f"{p}% {{ width: {w:.1f}px; animation-timing-function: {tf}; }}"
            for p, w, tf in dedup
        )
        keyframes_css.append(f"@keyframes promptClip{i} {{ {body} }}")

        # Monotonic cursor stops (no duplicate 0%/100% collisions across commands)
        cursor_events.extend([
            (pct(t_start), 0.0, f"steps({n}, jump-end)"),
            (pct(t_type_end), full_w, "steps(1, jump-end)"),
            (pct(t_hold_end), full_w, f"steps({n}, jump-end)"),
            (pct(t_delete_end), 0.0, "steps(1, jump-end)"),
        ])

        groups_svg.append(
            f'\n      <clipPath id="promptClip{i}">'
            f'\n        <rect x="{x:.1f}" y="{y - 14:.1f}" width="{full_w:.1f}" height="20" class="promptClipRect{i}" />'
            f"\n      </clipPath>"
        )

    cursor_events.append((100.0, 0.0, "steps(1, jump-end)"))
    cursor_dedup = []
    for p, w, tf in cursor_events:
        if cursor_dedup and cursor_dedup[-1][0] == p:
            cursor_dedup[-1] = (p, w, tf)
        else:
            cursor_dedup.append((p, w, tf))

    text_svg = []
    for i, cmd in enumerate(commands):
        full_w = max(1, len(cmd)) * PROMPT_CHAR_W
        text_svg.append(
            f'\n  <text x="{x:.1f}" y="{y:.1f}" class="promptcmd" clip-path="url(#promptClip{i})" '
            f'textLength="{full_w:.1f}" lengthAdjust="spacing" xml:space="preserve">{xml_escape(cmd)}</text>'
        )

    clip_anim_css = "\n      ".join(
        f".promptClipRect{i} {{ animation: promptClip{i} {total:.3f}s infinite; }}"
        for i in range(len(commands))
    )
    cursor_body = " ".join(
        f"{p}% {{ transform: translateX({w:.1f}px); animation-timing-function: {tf}; }}"
        for p, w, tf in cursor_dedup
    )
    cursor_css = (
        f"@keyframes promptCursorMove {{ {cursor_body} }}\n      "
        f".promptcursor {{ animation: promptCursorMove {total:.3f}s infinite, blink 1s steps(1) infinite; }}"
    )
    cursor_svg = f'<rect x="{x:.1f}" y="{y - 13:.1f}" width="8" height="16" rx="1" class="promptcursor" />'

    style = "\n      ".join(keyframes_css) + "\n      " + clip_anim_css + "\n      " + cursor_css
    return style, "".join(groups_svg), "".join(text_svg), cursor_svg, max_w


def fetch_github_stats(login, token):
    current_year = datetime.now(timezone.utc).year
    stats = {
        "repos": "N/A",
        "stars": "N/A",
        "top_languages": "N/A",
        "contributions": "N/A",
        "latest_release": "N/A",
        "year": current_year,
    }
    try:
        import requests
    except ImportError as e:
        print(f"warning: requests not installed: {e}", file=sys.stderr)
        return stats

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{login}-profile-card",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # 1. Public repositories (non-fork own repos)
    try:
        repos = []
        repos_url = f"https://api.github.com/users/{login}/repos?per_page=100&type=owner"
        seen = set()
        while repos_url:
            if repos_url in seen:
                raise ValueError("repeated GitHub pagination URL")
            seen.add(repos_url)
            resp = requests.get(repos_url, headers=headers, timeout=15)
            resp.raise_for_status()
            page = resp.json()
            if not isinstance(page, list):
                raise ValueError("unexpected repos payload")
            repos.extend(page)
            repos_url = resp.links.get("next", {}).get("url")

        own = [r for r in repos if not r.get("fork")]
        swift_count = sum(1 for r in own if r.get("language") == "Swift")
        if swift_count > 0:
            stats["repos"] = f"{len(own)} public ({swift_count} Swift)"
        else:
            stats["repos"] = f"{len(own)} public"

        stats["stars"] = str(sum(r.get("stargazers_count", 0) for r in own))

        lang_count = {}
        lang_size = {}
        for r in own:
            lang = r.get("language")
            if lang:
                lang_count[lang] = lang_count.get(lang, 0) + 1
                lang_size[lang] = lang_size.get(lang, 0) + int(r.get("size", 0))
        top_langs = sorted(
            lang_count.keys(),
            key=lambda k: (-lang_count[k], -lang_size[k], k),
        )[:4]
        if top_langs:
            stats["top_languages"] = ", ".join(top_langs)
    except Exception as e:
        print(f"warning: failed to fetch repos: {e}", file=sys.stderr)

    # 2. Latest release tag for flagship repo
    if LATEST_RELEASE_REPO:
        try:
            rel_resp = requests.get(
                f"https://api.github.com/repos/{login}/{LATEST_RELEASE_REPO}/releases/latest",
                headers=headers,
                timeout=15,
            )
            if rel_resp.status_code == 200:
                tag = rel_resp.json().get("tag_name")
                if tag:
                    stats["latest_release"] = f"{LATEST_RELEASE_LABEL} {tag}"
        except Exception as e:
            print(f"warning: failed to fetch latest release: {e}", file=sys.stderr)

    # 3. Current-year contributions via GraphQL (requires token)
    if token:
        try:
            query = """
            query($login: String!, $from: DateTime!, $to: DateTime!) {
              user(login: $login) {
                contributionsCollection(from: $from, to: $to) {
                  contributionCalendar {
                    totalContributions
                  }
                }
              }
            }
            """
            gql_resp = requests.post(
                "https://api.github.com/graphql",
                headers=headers,
                json={
                    "query": query,
                    "variables": {
                        "login": login,
                        "from": f"{current_year}-01-01T00:00:00Z",
                        "to": f"{current_year}-12-31T23:59:59Z",
                    },
                },
                timeout=15,
            )
            gql_resp.raise_for_status()
            payload = gql_resp.json()
            if payload.get("errors"):
                print(f"warning: GraphQL errors: {payload['errors']}", file=sys.stderr)
            else:
                total = (
                    payload.get("data", {})
                    .get("user", {})
                    .get("contributionsCollection", {})
                    .get("contributionCalendar", {})
                    .get("totalContributions")
                )
                if total is not None:
                    stats["contributions"] = f"{total:,} ({current_year})"
        except Exception as e:
            print(f"warning: failed to fetch contributions: {e}", file=sys.stderr)
    else:
        print("info: GITHUB_TOKEN not set; skipping GraphQL contributions", file=sys.stderr)

    return stats


def build_svg(art_rows, profile_fields, github_fields):
    PAD_X = 34
    PAD_TOP = 28
    ART_COLS_ACTUAL = max(len(r) for r in art_rows)
    ART_W = ART_COLS_ACTUAL * CELL_W
    ART_H = len(art_rows) * CELL_H
    GAP = 42

    HEADER_H = 22
    RULE_GAP = 9
    FIELD_LINE_H = 21
    SECTION_GAP = 14
    SWATCH = 20
    SWATCH_GAP = 7
    PROMPT_TOP_GAP = 30
    PROMPT_LINE_GAP = 18
    PAD_BOTTOM = 24

    info_x = PAD_X + ART_W + GAP
    header_y = TITLEBAR_H + PAD_TOP + HEADER_H
    rule_y = header_y + RULE_GAP
    profile_start_y = rule_y + 26

    profile_bottom_y = profile_start_y + (len(profile_fields) - 1) * FIELD_LINE_H
    divider_y = profile_bottom_y + 13
    github_start_y = divider_y + SECTION_GAP + 10
    github_bottom_y = github_start_y + (len(github_fields) - 1) * FIELD_LINE_H

    swatch_y = github_bottom_y + 18
    info_bottom = swatch_y + SWATCH

    # Vertically center ASCII art against header-to-swatch block
    info_top = header_y - HEADER_H
    info_center_y = (info_top + info_bottom) / 2.0
    art_top = max(TITLEBAR_H + PAD_TOP, info_center_y - ART_H / 2.0)
    art_bottom = art_top + ART_H

    content_bottom = max(info_bottom, art_bottom)
    prompt_y1 = content_bottom + PROMPT_TOP_GAP
    prompt_y2 = prompt_y1 + PROMPT_LINE_GAP
    H = prompt_y2 + PAD_BOTTOM

    header_text = f"{DISPLAY_USER}@github"
    header_w = len(header_text) * 10.2  # 17px bold monospace ~0.60em

    all_fields = profile_fields + github_fields
    longest_field_chars = max((len(f"{k}: {v}") for k, v in all_fields), default=0)
    info_col_w = max(410.0, longest_field_chars * 8.0 + 16.0)
    W = info_x + info_col_w + PAD_X

    # Prompt layout (Kali 2-line prompt, accurately aligned)
    p2_prefix = "└─$"
    p2_prefix_w = len(p2_prefix) * PROMPT_CHAR_W
    typed_x = PAD_X + (len(p2_prefix) + 1) * PROMPT_CHAR_W

    prompt_style, prompt_defs, prompt_cmd_svg, prompt_cursor_svg, cmd_max_w = build_prompt_typing_svg(
        PROMPT_COMMANDS, typed_x, prompt_y2
    )
    W = max(W, typed_x + cmd_max_w + 24 + PAD_X)

    # Render ASCII art lines
    art_lines = []
    for i, row in enumerate(art_rows):
        padded = row.ljust(ART_COLS_ACTUAL)
        y = art_top + i * CELL_H + CELL_H * 0.82
        delay = round(i * 0.025, 3)
        inner = render_art_row_tspans(padded)
        art_lines.append(
            f'\n  <text x="{PAD_X}" y="{y:.1f}" class="art fadein" style="animation-delay:{delay}s" '
            f'textLength="{ART_W:.1f}" lengthAdjust="spacing" xml:space="preserve">{inner}</text>'
        )
    art_svg = "".join(art_lines)

    # Header & exact-width underline
    header_svg = (
        f'<text x="{info_x:.1f}" y="{header_y:.1f}" class="header fadein" '
        f'style="animation-delay:0.15s" textLength="{header_w:.1f}" lengthAdjust="spacing">'
        f"{xml_escape(header_text)}</text>"
        f'\n  <line x1="{info_x:.1f}" y1="{rule_y:.1f}" x2="{info_x + header_w:.1f}" y2="{rule_y:.1f}" '
        f'class="rule fadein" style="animation-delay:0.20s" />'
    )

    # Profile fields
    field_lines = []
    idx = 0
    for label, value in profile_fields:
        y = profile_start_y + idx * FIELD_LINE_H
        delay = round(0.22 + idx * 0.035, 3)
        field_lines.append(
            f'\n  <text x="{info_x:.1f}" y="{y:.1f}" class="fieldline fadein" style="animation-delay:{delay}s">'
            f'<tspan class="label">{xml_escape(label)}</tspan>'
            f'<tspan class="colon">: </tspan>'
            f'<tspan class="value">{xml_escape(value)}</tspan></text>'
        )
        idx += 1

    # Subtle divider between profile and live GitHub stats
    divider_delay = round(0.22 + idx * 0.035, 3)
    divider_w = min(info_col_w - 16.0, 380.0)
    field_lines.append(
        f'\n  <line x1="{info_x:.1f}" y1="{divider_y:.1f}" x2="{info_x + divider_w:.1f}" y2="{divider_y:.1f}" '
        f'class="secdiv fadein" style="animation-delay:{divider_delay}s" />'
    )

    # Live GitHub stats fields
    for j, (label, value) in enumerate(github_fields):
        y = github_start_y + j * FIELD_LINE_H
        delay = round(0.26 + (idx + j) * 0.035, 3)
        field_lines.append(
            f'\n  <text x="{info_x:.1f}" y="{y:.1f}" class="fieldline fadein" style="animation-delay:{delay}s">'
            f'<tspan class="label">{xml_escape(label)}</tspan>'
            f'<tspan class="colon">: </tspan>'
            f'<tspan class="value">{xml_escape(value)}</tspan></text>'
        )
    fields_svg = "".join(field_lines)

    # Color swatches
    swatch_base_delay = 0.28 + (len(all_fields)) * 0.035
    swatch_lines = []
    for i, color in enumerate(PALETTE):
        x = info_x + i * (SWATCH + SWATCH_GAP)
        delay = round(swatch_base_delay + i * 0.025, 3)
        swatch_lines.append(
            f'\n  <rect x="{x:.1f}" y="{swatch_y:.1f}" width="{SWATCH}" height="{SWATCH}" rx="3" '
            f'fill="{color}" stroke="#253454" stroke-width="1" class="fadein" style="animation-delay:{delay}s" />'
        )
    swatch_svg = "".join(swatch_lines)

    # Bottom Kali-style 2-line prompt (with proper closing parenthesis & aligned stems)
    p1_plain = f"┌──({header_text})-[~]"
    p1_w = len(p1_plain) * PROMPT_CHAR_W
    prompt_svg = (
        f'<text x="{PAD_X}" y="{prompt_y1:.1f}" class="promptline" '
        f'textLength="{p1_w:.1f}" lengthAdjust="spacing" xml:space="preserve">'
        f'<tspan class="pframe">┌──(</tspan>'
        f'<tspan class="puser">{xml_escape(header_text)}</tspan>'
        f'<tspan class="pframe">)-[</tspan>'
        f'<tspan class="ppath">~</tspan>'
        f'<tspan class="pframe">]</tspan></text>'
        f'\n  <text x="{PAD_X}" y="{prompt_y2:.1f}" class="promptline" '
        f'textLength="{p2_prefix_w:.1f}" lengthAdjust="spacing" xml:space="preserve">'
        f'<tspan class="pframe">└─</tspan><tspan class="puser">$</tspan></text>'
        f"{prompt_cmd_svg}"
        f"\n  {prompt_cursor_svg}"
    )

    # Terminal window chrome
    title_text = f"{DISPLAY_USER}@github: ~"
    chrome_svg = f"""
  <rect x="0.5" y="0.5" width="{W - 1:.0f}" height="{H - 1:.0f}" rx="10" fill="{BG_COLOR}" stroke="{BORDER_COLOR}" stroke-width="1" />
  <path d="M1,10 a9,9 0 0 1 9,-9 h{W - 20:.0f} a9,9 0 0 1 9,9 v{TITLEBAR_H - 10:.0f} h-{W - 2:.0f} z" fill="{TITLEBAR_COLOR}" />
  <circle cx="22" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="#ff5f57" />
  <circle cx="42" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="#febc2e" />
  <circle cx="62" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="#28c840" />
  <text x="{W / 2:.0f}" y="{TITLEBAR_H / 2 + 4.5:.1f}" text-anchor="middle" class="titletext">{xml_escape(title_text)}</text>
  <line x1="1" y1="{TITLEBAR_H}" x2="{W - 1:.0f}" y2="{TITLEBAR_H}" stroke="{TITLEBAR_DIVIDER}" stroke-width="1" />"""

    return f"""<svg width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{xml_escape(DISPLAY_USER)} GitHub profile terminal card">
  <defs>
    <style>
      text {{ font-family: {FONT_STACK}; }}
      .art {{ font-size: 13px; white-space: pre; }}
      .art-edge {{ fill: {ART_EDGE_COLOR}; }}
      .art-hi {{ fill: {ART_HIGHLIGHT_COLOR}; }}
      .art-mid {{ fill: {ART_MID_COLOR}; }}
      .art-core {{ fill: {ART_SHADOW_COLOR}; }}
      .header {{ font-size: 17px; font-weight: 700; fill: {HEADER_COLOR}; }}
      .rule {{ stroke: {HEADER_COLOR}; stroke-width: 1.5; opacity: 0.9; }}
      .secdiv {{ stroke: {SECTION_DIVIDER}; stroke-width: 1; }}
      .fieldline {{ font-size: 13px; }}
      .label {{ fill: {LABEL_COLOR}; font-weight: 700; }}
      .colon {{ fill: {COLON_COLOR}; }}
      .value {{ fill: {VALUE_COLOR}; }}
      .titletext {{ font-size: 12.5px; fill: {TITLE_TEXT_COLOR}; }}
      .promptline {{ font-size: {PROMPT_FONT_SIZE}px; white-space: pre; }}
      .pframe {{ fill: {PROMPT_FRAME_COLOR}; font-weight: 600; }}
      .puser {{ fill: {HEADER_COLOR}; font-weight: 700; }}
      .ppath {{ fill: {PROMPT_PATH_COLOR}; font-weight: 700; }}
      .promptcmd {{ font-size: {PROMPT_FONT_SIZE}px; fill: {VALUE_COLOR}; white-space: pre; }}
      .promptcursor {{ fill: {CURSOR_COLOR}; }}
      {prompt_style}
      .fadein {{ animation: fadeIn 0.45s cubic-bezier(0.22, 1, 0.36, 1) both; }}
      @keyframes fadeIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    </style>
    {prompt_defs}
  </defs>
  {chrome_svg}
  {art_svg}

  {header_svg}
  {fields_svg}
  {swatch_svg}

  {prompt_svg}
</svg>
"""


def main():
    avatar_path = find_avatar()
    if avatar_path:
        print(f"using avatar image: {avatar_path}")
        art_rows = ascii_rows_from_image(avatar_path)
    else:
        print("using built-in Apple ASCII art")
        art_rows = APPLE_ASCII

    stats = fetch_github_stats(GITHUB_LOGIN, GITHUB_TOKEN)
    github_fields = [
        ("GitHub.Repos", stats["repos"]),
        ("GitHub.Stars", stats["stars"]),
        ("GitHub.Languages", stats["top_languages"]),
        ("GitHub.Contribs", stats["contributions"]),
        ("GitHub.Latest", stats["latest_release"]),
    ]

    svg = build_svg(art_rows, PROFILE_FIELDS, github_fields)
    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print(f"wrote {OUT_PATH} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
