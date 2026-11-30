#!/usr/bin/env python3
"""
Neofetch-style animated terminal profile SVG generator for GitHub README.

Converts assets/avatar.* into 4-tone Kali-cyan ASCII art on the left,
renders profile info + live GitHub stats + ANSI palette swatches on the right,
and animates a 2-line Kali shell prompt at the bottom.

Env vars:
  GITHUB_LOGIN  - GitHub username to fetch stats for (default: emlavankhoahienma-hue)
  DISPLAY_USER  - Handle shown in header/titlebar/prompt (default: ace4youblade)
  GITHUB_TOKEN  - Token for GraphQL contributions & higher rate limits
  AVATAR_PATH   - Optional explicit image path (default: auto-detects assets/avatar.*)
  OUT_PATH      - Output SVG path (default: assets/profile.svg)
"""

import glob
import os
import sys
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape

GITHUB_LOGIN = os.environ.get("GITHUB_LOGIN", "emlavankhoahienma-hue").strip()
DISPLAY_USER = os.environ.get("DISPLAY_USER", "ace4youblade").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
TELEGRAM_USER = "vankhoaze"
STARS_OFFSET = 158
FOLLOWERS_OFFSET = 27
OUT_PATH = os.environ.get("OUT_PATH", "assets/profile.svg")

# ---------------------------------------------------------------------------
# Static profile fields (minimal, factual, no app promo, no filler)
# ---------------------------------------------------------------------------
PROFILE_FIELDS = [
    ("Name", "VanKhoa"),
    ("Location", "Hai Phong, Vietnam"),
    ("Contact.GitHub", f"github.com/{GITHUB_LOGIN}"),
    ("Contact.Telegram", f"t.me/{TELEGRAM_USER}"),
]

# Real terminal commands typed in the animated bottom prompt
PROMPT_COMMANDS = [
    "whoami",
    "git status -sb",
    "ls -la",
    "uname -sr",
]

# ---------------------------------------------------------------------------
# Refined Kali terminal color scheme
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

# 4-tone Kali cyan scale for avatar ASCII shading
ART_TONES = [
    "#193d5c",  # deep shadow
    "#2d7da3",  # mid-dark
    "#53c2ec",  # mid-bright cyan
    "#8ce5ff",  # crisp highlight
]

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

FONT_STACK = (
    "'SF Mono', 'JetBrains Mono', 'Cascadia Mono', 'Fira Code', "
    "ui-monospace, Menlo, Consolas, 'Courier New', monospace"
)

PROMPT_TYPE_SPEED = 0.08
PROMPT_DELETE_SPEED = 0.045
PROMPT_HOLD_TIME = 1.35
PROMPT_GAP_TIME = 0.35
PROMPT_FONT_SIZE = 14
PROMPT_CHAR_W = 8.4  # 0.60em at 14px

# High-detail avatar ASCII grid (44x24 -> ~282x274px)
ART_COLS = 44
ART_ROWS = 24
CELL_W = 6.4
CELL_H = 11.4
ART_FONT_SIZE = 10.5
IMAGE_RAMP = " .:-=+*#%@"

TITLEBAR_H = 36


def find_avatar():
    explicit = os.environ.get("AVATAR_PATH", "").strip()
    if explicit and os.path.exists(explicit):
        return explicit
    for pattern in ("assets/avatar.*", "avatar.*", ".github/avatar.*"):
        matches = glob.glob(pattern)
        if matches:
            return matches[0]
    return None


def ascii_cells_from_image(path):
    """Convert an avatar image into a 44x24 grid of (char, tone_idx) tuples
    with autocontrast, detail sharpening, and soft squircle edge feathering."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    import numpy as np

    img = Image.open(path).convert("RGBA")
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side))

    alpha = np.array(img.split()[3], dtype=np.float32)
    has_real_alpha = alpha.min() < 250

    gray = ImageOps.autocontrast(img.convert("L"), cutoff=2)
    gray = ImageEnhance.Contrast(gray).enhance(1.22)
    gray = gray.filter(ImageFilter.UnsharpMask(radius=2, percent=140, threshold=3))

    lum = np.array(gray.resize((ART_COLS, ART_ROWS), Image.LANCZOS), dtype=np.float32) / 255.0
    lum = np.power(np.clip(lum, 0.0, 1.0), 0.92)

    if has_real_alpha:
        mask_arr = (
            np.array(img.split()[3].resize((ART_COLS, ART_ROWS), Image.LANCZOS), dtype=np.float32)
            / 255.0
        )
    else:
        # Soft squircle vignette so a full-bleed square avatar blends naturally into the dark terminal
        yy, xx = np.mgrid[0:ART_ROWS, 0:ART_COLS]
        nx = (xx + 0.5) / ART_COLS * 2.0 - 1.0
        ny = (yy + 0.5) / ART_ROWS * 2.0 - 1.0
        r_sq = (np.abs(nx) ** 6 + np.abs(ny) ** 6) ** (1.0 / 6.0)
        mask_arr = np.clip((1.0 - r_sq) / 0.14, 0.0, 1.0)

    ramp_len = len(IMAGE_RAMP)
    grid = []
    for y in range(ART_ROWS):
        row = []
        for x in range(ART_COLS):
            m = float(mask_arr[y, x])
            if m < 0.15:
                row.append((" ", -1))
                continue
            # Feather brightness slightly near the rounded outer border
            v = float(lum[y, x]) * (0.45 + 0.55 * m)
            idx = min(ramp_len - 1, int(v * ramp_len))
            ch = IMAGE_RAMP[idx]
            if ch == " ":
                row.append((" ", -1))
            else:
                if v < 0.28:
                    t = 0
                elif v < 0.52:
                    t = 1
                elif v < 0.78:
                    t = 2
                else:
                    t = 3
                row.append((ch, t))
        grid.append(row)
    return grid


def fallback_ascii_cells():
    """Minimal geometric terminal fallback if no avatar file is present."""
    lines = [
        "          .:++++++++++++++:.          ",
        "        :+******************+:        ",
        "       +*                    *+       ",
        "      +*   ++:                *+      ",
        "      +*     ++:              *+      ",
        "      +*       ++:            *+      ",
        "      +*     ++:              *+      ",
        "      +*   ++:    ++++++++    *+      ",
        "      +*                      *+      ",
        "       +*                    *+       ",
        "        :+******************+:        ",
        "          .:++++++++++++++:.          ",
    ]
    grid = []
    for line in lines:
        padded = line.center(ART_COLS)
        grid.append([(" ", -1) if c == " " else (c, 2 if c in "+*" else 1) for c in padded])
    return grid


def render_art_row_tspans(cell_row):
    """Merge adjacent cells of the same tone into compact <tspan>s."""
    parts = []
    cur_t = None
    buf = []
    for ch, t in cell_row:
        if t == cur_t:
            buf.append(ch)
        else:
            if buf:
                txt = xml_escape("".join(buf))
                parts.append(txt if cur_t == -1 else f'<tspan class="at{cur_t}">{txt}</tspan>')
            cur_t = t
            buf = [ch]
    if buf:
        txt = xml_escape("".join(buf))
        parts.append(txt if cur_t == -1 else f'<tspan class="at{cur_t}">{txt}</tspan>')
    return "".join(parts)


def build_prompt_typing_svg(commands, x, y, start_delay=0.0):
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

        cursor_events.extend([
            (pct(t_start), 0.0, f"steps({n}, jump-end)"),
            (pct(t_type_end), full_w, "steps(1, jump-end)"),
            (pct(t_hold_end), full_w, f"steps({n}, jump-end)"),
            (pct(t_delete_end), 0.0, "steps(1, jump-end)"),
        ])

        groups_svg.append(
            f'\n      <clipPath id="promptClip{i}">'
            f'\n        <rect x="{x:.1f}" y="{y - 14:.1f}" width="0" height="20" class="promptClipRect{i}" />'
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
        f".promptClipRect{i} {{ animation: promptClip{i} {total:.3f}s {start_delay:.3f}s infinite both; }}"
        for i in range(len(commands))
    )
    cursor_body = " ".join(
        f"{p}% {{ transform: translateX({w:.1f}px); animation-timing-function: {tf}; }}"
        for p, w, tf in cursor_dedup
    )
    cursor_css = (
        f"@keyframes promptCursorMove {{ {cursor_body} }}\n      "
        f".prompt-active {{ animation: showAt 0.01s steps(1, end) {start_delay:.3f}s both; }}\n      "
        f".promptcursor {{ animation: promptCursorMove {total:.3f}s {start_delay:.3f}s infinite both, "
        f"blink 1s steps(1) {start_delay:.3f}s infinite; }}"
    )
    cursor_svg = (
        f'<g class="prompt-active">'
        f'<rect x="{x:.1f}" y="{y - 13:.1f}" width="8" height="16" rx="1" class="promptcursor" />'
        f"</g>"
    )

    style = "\n      ".join(keyframes_css) + "\n      " + clip_anim_css + "\n      " + cursor_css
    return style, "".join(groups_svg), "".join(text_svg), cursor_svg, max_w


def fetch_github_stats(login, token):
    current_year = datetime.now(timezone.utc).year
    stats = {
        "repos": "N/A",
        "stars": "N/A",
        "followers": "N/A",
        "top_languages": "N/A",
        "contributions": "N/A",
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

    # 1. User summary (public repos, followers)
    try:
        user_resp = requests.get(f"https://api.github.com/users/{login}", headers=headers, timeout=15)
        user_resp.raise_for_status()
        user = user_resp.json()
        if user.get("public_repos") is not None:
            stats["repos"] = str(user["public_repos"])
        if user.get("followers") is not None:
            stats["followers"] = str(int(user["followers"]) + FOLLOWERS_OFFSET)
    except Exception as e:
        print(f"warning: failed to fetch user info: {e}", file=sys.stderr)

    # 2. Owned repositories (stars + top languages)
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
        stats["stars"] = str(sum(r.get("stargazers_count", 0) for r in own) + STARS_OFFSET)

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


def build_svg(art_grid, profile_fields, github_fields):
    PAD_X = 34
    PAD_TOP = 28
    art_cols = max(len(r) for r in art_grid)
    art_w = art_cols * CELL_W
    art_h = len(art_grid) * CELL_H
    GAP = 42

    HEADER_H = 22
    RULE_GAP = 9
    FIELD_LINE_H = 22
    SECTION_GAP = 14
    SWATCH = 20
    SWATCH_GAP = 7
    PROMPT_TOP_GAP = 30
    PROMPT_LINE_GAP = 18
    PAD_BOTTOM = 24

    info_x = PAD_X + art_w + GAP
    header_y = TITLEBAR_H + PAD_TOP + HEADER_H
    rule_y = header_y + RULE_GAP
    profile_start_y = rule_y + 26

    profile_bottom_y = profile_start_y + (len(profile_fields) - 1) * FIELD_LINE_H
    divider_y = profile_bottom_y + 13
    github_start_y = divider_y + SECTION_GAP + 10
    github_bottom_y = github_start_y + (len(github_fields) - 1) * FIELD_LINE_H

    swatch_y = github_bottom_y + 18
    info_bottom = swatch_y + SWATCH

    # Vertically center avatar ASCII against right column
    info_top = header_y - HEADER_H
    info_center_y = (info_top + info_bottom) / 2.0
    art_top = max(TITLEBAR_H + PAD_TOP, info_center_y - art_h / 2.0)
    art_bottom = art_top + art_h

    content_bottom = max(info_bottom, art_bottom)
    prompt_y1 = content_bottom + PROMPT_TOP_GAP
    prompt_y2 = prompt_y1 + PROMPT_LINE_GAP
    H = prompt_y2 + PAD_BOTTOM

    header_text = f"{DISPLAY_USER}@github"
    header_w = len(header_text) * 10.2
    FIELD_CHAR_W = 7.8  # 0.60em at 13px

    all_fields = profile_fields + github_fields
    longest_field_chars = max((len(f"{k}: {v}") for k, v in all_fields), default=0)
    info_col_w = max(380.0, longest_field_chars * FIELD_CHAR_W + 24.0)
    W = info_x + info_col_w + PAD_X

    # Render avatar ASCII rows
    art_lines = []
    for i, cell_row in enumerate(art_grid):
        y = art_top + i * CELL_H + CELL_H * 0.82
        delay = round(i * 0.02, 3)
        inner = render_art_row_tspans(cell_row)
        art_lines.append(
            f'\n  <text x="{PAD_X}" y="{y:.1f}" class="art fadein" style="animation-delay:{delay}s" '
            f'textLength="{art_w:.1f}" lengthAdjust="spacing" xml:space="preserve">{inner}</text>'
        )
    art_svg = "".join(art_lines)

    # Sequential typewriter engine for header + info fields (types once cleanly top-to-bottom)
    tw_css = []
    tw_defs = []
    tw_cursors = []

    def add_typewriter(tid, x, y, text_w, n_chars, start_t, dur_t, font_h, cur_w, cur_h, cur_cls):
        clip_end_w = text_w + 3.0
        tw_defs.append(
            f'\n      <clipPath id="{tid}">'
            f'\n        <rect x="{x:.1f}" y="{y - font_h + 1:.1f}" width="0" height="{font_h + 5:.1f}" class="{tid}r" />'
            f"\n      </clipPath>"
        )
        tw_css.append(
            f"@keyframes {tid}c {{ "
            f"0% {{ width: 0px; animation-timing-function: steps({n_chars}, jump-end); }} "
            f"99% {{ width: {clip_end_w:.1f}px; animation-timing-function: steps(1, jump-start); }} "
            f"100% {{ width: 640px; }} }}\n      "
            f".{tid}r {{ animation: {tid}c {dur_t:.3f}s {start_t:.3f}s both; }}\n      "
            f"@keyframes {tid}m {{ from {{ transform: translateX(0px); }} to {{ transform: translateX({text_w:.1f}px); }} }}\n      "
            f".{tid}k {{ animation: {tid}m {dur_t:.3f}s steps({n_chars}, jump-end) {start_t:.3f}s both, "
            f"typeCurVis {dur_t:.3f}s linear {start_t:.3f}s both; }}"
        )
        tw_cursors.append(
            f'\n  <rect x="{x:.1f}" y="{y - cur_h + 2:.1f}" width="{cur_w}" height="{cur_h}" rx="1" class="{cur_cls} {tid}k" />'
        )

    t_cur = 0.12
    hdr_dur = round(max(0.24, len(header_text) * 0.017), 3)
    add_typewriter(
        "twh", info_x, header_y, header_w, len(header_text),
        t_cur, hdr_dur, font_h=17, cur_w=9, cur_h=17, cur_cls="hdrcursor",
    )
    t_cur = round(t_cur + hdr_dur + 0.04, 3)

    rule_delay = t_cur
    tw_css.append(
        f".rule-draw {{ stroke-dasharray: {header_w:.1f}; stroke-dashoffset: {header_w:.1f}; "
        f"animation: drawLine 0.22s ease-out {rule_delay:.3f}s forwards; }}"
    )
    header_svg = (
        f'<text x="{info_x:.1f}" y="{header_y:.1f}" class="header" clip-path="url(#twh)" '
        f'textLength="{header_w:.1f}" lengthAdjust="spacing" xml:space="preserve">'
        f"{xml_escape(header_text)}</text>"
        f'\n  <line x1="{info_x:.1f}" y1="{rule_y:.1f}" x2="{info_x + header_w:.1f}" y2="{rule_y:.1f}" '
        f'class="rule rule-draw" />'
    )
    t_cur = round(t_cur + 0.14, 3)

    field_lines = []
    line_num = 0
    for idx, (label, value) in enumerate(profile_fields):
        y = profile_start_y + idx * FIELD_LINE_H
        full_str = f"{label}: {value}"
        n_chars = len(full_str)
        full_w = n_chars * FIELD_CHAR_W
        dur = round(max(0.14, min(0.36, n_chars * 0.011)), 3)
        tid = f"tw{line_num}"
        add_typewriter(tid, info_x, y, full_w, n_chars, t_cur, dur, font_h=13, cur_w=7, cur_h=14, cur_cls="fieldcursor")
        field_lines.append(
            f'\n  <text x="{info_x:.1f}" y="{y:.1f}" class="fieldline" clip-path="url(#{tid})" '
            f'textLength="{full_w:.1f}" lengthAdjust="spacing" xml:space="preserve">'
            f'<tspan class="label">{xml_escape(label)}</tspan>'
            f'<tspan class="colon">: </tspan>'
            f'<tspan class="value">{xml_escape(value)}</tspan></text>'
        )
        t_cur = round(t_cur + dur + 0.045, 3)
        line_num += 1

    divider_w = min(info_col_w - 16.0, 380.0)
    tw_css.append(
        f".secdiv-draw {{ stroke-dasharray: {divider_w:.1f}; stroke-dashoffset: {divider_w:.1f}; "
        f"animation: drawLine 0.22s ease-out {t_cur:.3f}s forwards; }}"
    )
    field_lines.append(
        f'\n  <line x1="{info_x:.1f}" y1="{divider_y:.1f}" x2="{info_x + divider_w:.1f}" y2="{divider_y:.1f}" '
        f'class="secdiv secdiv-draw" />'
    )
    t_cur = round(t_cur + 0.08, 3)

    for j, (label, value) in enumerate(github_fields):
        y = github_start_y + j * FIELD_LINE_H
        full_str = f"{label}: {value}"
        n_chars = len(full_str)
        full_w = n_chars * FIELD_CHAR_W
        dur = round(max(0.14, min(0.36, n_chars * 0.011)), 3)
        tid = f"tw{line_num}"
        add_typewriter(tid, info_x, y, full_w, n_chars, t_cur, dur, font_h=13, cur_w=7, cur_h=14, cur_cls="fieldcursor")
        field_lines.append(
            f'\n  <text x="{info_x:.1f}" y="{y:.1f}" class="fieldline" clip-path="url(#{tid})" '
            f'textLength="{full_w:.1f}" lengthAdjust="spacing" xml:space="preserve">'
            f'<tspan class="label">{xml_escape(label)}</tspan>'
            f'<tspan class="colon">: </tspan>'
            f'<tspan class="value">{xml_escape(value)}</tspan></text>'
        )
        t_cur = round(t_cur + dur + 0.045, 3)
        line_num += 1

    fields_svg = "".join(field_lines) + "".join(tw_cursors)

    swatch_base_delay = round(t_cur + 0.02, 3)
    swatch_lines = []
    for i, color in enumerate(PALETTE):
        x = info_x + i * (SWATCH + SWATCH_GAP)
        delay = round(swatch_base_delay + i * 0.025, 3)
        swatch_lines.append(
            f'\n  <rect x="{x:.1f}" y="{swatch_y:.1f}" width="{SWATCH}" height="{SWATCH}" rx="3" '
            f'fill="{color}" stroke="#253454" stroke-width="1" class="fadein" style="animation-delay:{delay}s" />'
        )
    swatch_svg = "".join(swatch_lines)

    prompt_start_delay = round(swatch_base_delay + 0.12, 3)
    p2_prefix = "└─$"
    p2_prefix_w = len(p2_prefix) * PROMPT_CHAR_W
    typed_x = PAD_X + (len(p2_prefix) + 1) * PROMPT_CHAR_W

    prompt_style, prompt_defs, prompt_cmd_svg, prompt_cursor_svg, cmd_max_w = build_prompt_typing_svg(
        PROMPT_COMMANDS, typed_x, prompt_y2, start_delay=prompt_start_delay
    )
    W = max(W, typed_x + cmd_max_w + 24 + PAD_X)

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

    title_text = f"{DISPLAY_USER}@github: ~"
    chrome_svg = f"""
  <rect x="0.5" y="0.5" width="{W - 1:.0f}" height="{H - 1:.0f}" rx="10" fill="{BG_COLOR}" stroke="{BORDER_COLOR}" stroke-width="1" />
  <path d="M1,10 a9,9 0 0 1 9,-9 h{W - 20:.0f} a9,9 0 0 1 9,9 v{TITLEBAR_H - 10:.0f} h-{W - 2:.0f} z" fill="{TITLEBAR_COLOR}" />
  <circle cx="22" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="#ff5f57" />
  <circle cx="42" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="#febc2e" />
  <circle cx="62" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="#28c840" />
  <text x="{W / 2:.0f}" y="{TITLEBAR_H / 2 + 4.5:.1f}" text-anchor="middle" class="titletext">{xml_escape(title_text)}</text>
  <line x1="1" y1="{TITLEBAR_H}" x2="{W - 1:.0f}" y2="{TITLEBAR_H}" stroke="{TITLEBAR_DIVIDER}" stroke-width="1" />"""

    tone_css = "\n      ".join(f".at{i} {{ fill: {c}; }}" for i, c in enumerate(ART_TONES))
    tw_style_block = "\n      ".join(tw_css)
    tw_defs_block = "".join(tw_defs)

    return f"""<svg width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{xml_escape(DISPLAY_USER)} GitHub profile terminal card">
  <defs>
    <style>
      text {{ font-family: {FONT_STACK}; }}
      .art {{ font-size: {ART_FONT_SIZE}px; white-space: pre; }}
      {tone_css}
      .header {{ font-size: 17px; font-weight: 700; fill: {HEADER_COLOR}; white-space: pre; }}
      .rule {{ stroke: {HEADER_COLOR}; stroke-width: 1.5; opacity: 0.9; }}
      .secdiv {{ stroke: {SECTION_DIVIDER}; stroke-width: 1; }}
      .fieldline {{ font-size: 13px; white-space: pre; }}
      .label {{ fill: {LABEL_COLOR}; font-weight: 700; }}
      .colon {{ fill: {COLON_COLOR}; }}
      .value {{ fill: {VALUE_COLOR}; }}
      .hdrcursor {{ fill: {HEADER_COLOR}; }}
      .fieldcursor {{ fill: {CURSOR_COLOR}; }}
      .titletext {{ font-size: 12.5px; fill: {TITLE_TEXT_COLOR}; }}
      .promptline {{ font-size: {PROMPT_FONT_SIZE}px; white-space: pre; }}
      .pframe {{ fill: {PROMPT_FRAME_COLOR}; font-weight: 600; }}
      .puser {{ fill: {HEADER_COLOR}; font-weight: 700; }}
      .ppath {{ fill: {PROMPT_PATH_COLOR}; font-weight: 700; }}
      .promptcmd {{ font-size: {PROMPT_FONT_SIZE}px; fill: {VALUE_COLOR}; white-space: pre; }}
      .promptcursor {{ fill: {CURSOR_COLOR}; }}
      {tw_style_block}
      {prompt_style}
      .fadein {{ animation: fadeIn 0.45s cubic-bezier(0.22, 1, 0.36, 1) both; }}
      @keyframes fadeIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
      @keyframes showAt {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
      @keyframes drawLine {{ to {{ stroke-dashoffset: 0; }} }}
      @keyframes typeCurVis {{ 0% {{ opacity: 0; }} 0.5% {{ opacity: 1; }} 99.5% {{ opacity: 1; }} 100% {{ opacity: 0; }} }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    </style>
    {tw_defs_block}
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
        art_grid = ascii_cells_from_image(avatar_path)
    else:
        print("no avatar found; using fallback terminal ASCII")
        art_grid = fallback_ascii_cells()

    stats = fetch_github_stats(GITHUB_LOGIN, GITHUB_TOKEN)
    github_fields = [
        ("GitHub.Repos", stats["repos"]),
        ("GitHub.Stars", stats["stars"]),
        ("GitHub.Followers", stats["followers"]),
        ("GitHub.Languages", stats["top_languages"]),
        ("GitHub.Contributions", stats["contributions"]),
    ]

    svg = build_svg(art_grid, PROFILE_FIELDS, github_fields)
    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print(f"wrote {OUT_PATH} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
