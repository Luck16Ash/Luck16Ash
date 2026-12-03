#!/usr/bin/env python3
"""Gera dois cards SVG (estatísticas e linguagens) no tema preto e verde.

Uso:
    GH_TOKEN=<token> GH_LOGIN=Luck16Ash python scripts/generate_cards.py
    python scripts/generate_cards.py --demo --out preview   # dados fictícios, só para ver o visual
"""
import html
import json
import math
import os
import sys
import urllib.request

LOGIN = os.environ.get("GH_LOGIN", "Luck16Ash")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = "cards"

INCLUDE_CONTRIBUTED = True  # soma as linguagens dos repositórios de outras contas em que você contribuiu
SHOW_RANK = True            # False remove o anel de rank e centraliza as estatísticas
MAX_LANGS = 8
EXCLUDE_LANGS = set()       # ex.: {"Dockerfile", "Shell"}

BG = "#000000"
BORDER = "#00C853"
TITLE = "#00FF41"
TEXT = "#00C853"
VALUE = "#00FF41"
TRACK = "#003300"

W, H = 420, 230

FALLBACK_COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "PLpgSQL": "#336790",
    "CSS": "#563d7c", "Java": "#b07219", "EJS": "#a91e50", "HTML": "#e34c26",
    "Python": "#3572A5", "Go": "#00ADD8", "PHP": "#4F5D95", "Shell": "#89e051",
    "Dockerfile": "#384d54", "SCSS": "#c6538c", "C": "#555555", "C++": "#f34b7d",
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    repositoriesContributedTo(
      first: 100, includeUserRepositories: false,
      contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]
    ) {
      totalCount
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar { totalContributions }
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
    }
  }
}
"""


def graphql(query, variables):
    if not TOKEN:
        sys.exit("Defina GH_TOKEN (ou GITHUB_TOKEN) para consultar a API do GitHub.")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "profile-cards",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if "errors" in payload:
        sys.exit(f"Erro da API: {payload['errors']}")
    return payload["data"]


def exponential_cdf(x):
    return 1 - 2 ** -x


def log_normal_cdf(x):
    return x / (1 + x)


def calculate_rank(commits, prs, issues, reviews, stars, followers):
    """Mesma fórmula usada pelo github-readme-stats."""
    weights = {"commits": 2, "prs": 3, "issues": 1, "reviews": 1, "stars": 4, "followers": 1}
    total = sum(weights.values())
    score = (
        weights["commits"] * exponential_cdf(commits / 250)
        + weights["prs"] * exponential_cdf(prs / 50)
        + weights["issues"] * exponential_cdf(issues / 25)
        + weights["reviews"] * exponential_cdf(reviews / 2)
        + weights["stars"] * log_normal_cdf(stars / 50)
        + weights["followers"] * log_normal_cdf(followers / 10)
    )
    rank = 1 - score / total
    thresholds = [1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100]
    levels = ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]
    level = next(l for t, l in zip(thresholds, levels) if rank * 100 <= t)
    return level, rank


def add_languages(acc, repos):
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name in EXCLUDE_LANGS:
                continue
            color = edge["node"]["color"] or FALLBACK_COLORS.get(name, "#8b949e")
            entry = acc.setdefault(name, {"size": 0, "color": color})
            entry["size"] += edge["size"]


def collect(data):
    user = data["user"]
    own = user["repositories"]["nodes"]
    external = user["repositoriesContributedTo"]["nodes"] if INCLUDE_CONTRIBUTED else []
    cc = user["contributionsCollection"]

    langs = {}
    add_languages(langs, own)
    add_languages(langs, external)

    stats = {
        "stars": sum(r["stargazerCount"] for r in own),
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "contributed_to": user["repositoriesContributedTo"]["totalCount"],
    }
    level, rank = calculate_rank(
        cc["totalCommitContributions"], stats["prs"], stats["issues"],
        cc["totalPullRequestReviewContributions"], stats["stars"],
        user["followers"]["totalCount"],
    )
    stats["rank_level"], stats["rank_value"] = level, rank
    return stats, langs


def demo_data():
    stats = {"stars": 6, "contributions": 246, "prs": 7, "issues": 11, "contributed_to": 10}
    level, rank = calculate_rank(230, 7, 11, 0, 6, 63)
    stats["rank_level"], stats["rank_value"] = level, rank
    sizes = {
        "TypeScript": 21.3, "JavaScript": 16.4, "PLpgSQL": 12.5, "CSS": 12.5,
        "Java": 10.0, "EJS": 9.1, "Python": 5.7, "HTML": 4.4,
    }
    langs = {n: {"size": s, "color": FALLBACK_COLORS[n]} for n, s in sizes.items()}
    return stats, langs


STRINGS = {
    "pt": {
        "stats_title": "Estatísticas do GitHub",
        "stars": "Total de estrelas",
        "contributions": "Contribuições (12 meses)",
        "prs": "Pull Requests (12 meses)",
        "issues": "Issues (12 meses)",
        "contributed_to": "Contribuiu para",
        "langs_title": "Linguagens mais usadas",
        "no_langs": "Sem dados de linguagens.",
        "no_data": "Sem dados",
        "suffix": "",
    },
    "en": {
        "stats_title": "GitHub Stats",
        "stars": "Total stars",
        "contributions": "Contributions (12 months)",
        "prs": "Pull requests (12 months)",
        "issues": "Issues (12 months)",
        "contributed_to": "Contributed to",
        "langs_title": "Most used languages",
        "no_langs": "No language data.",
        "no_data": "No data",
        "suffix": ".en",
    },
}


def fmt_int(n, lang="pt"):
    text = f"{n:,}"
    return text.replace(",", ".") if lang == "pt" else text


def fmt_pct(p, lang="pt"):
    text = f"{p:.1f}"
    return (text.replace(".", ",") if lang == "pt" else text) + "%"


ICONS = {
    "star": '<polygon points="8,1.6 10.1,5.9 14.8,6.5 11.4,9.8 12.2,14.5 8,12.3 3.8,14.5 4.6,9.8 1.2,6.5 5.9,5.9"/>',
    "commit": '<circle cx="8" cy="8" r="3"/><path d="M1 8h4M11 8h4"/>',
    "pr": '<circle cx="4" cy="3.5" r="1.8"/><circle cx="4" cy="12.5" r="1.8"/><circle cx="12" cy="12.5" r="1.8"/>'
          '<path d="M4 5.3v5.4M12 10.7V6a2 2 0 0 0-2-2H8.5M10 2.2 8.2 4l1.8 1.8"/>',
    "issue": '<circle cx="8" cy="8" r="6"/><circle cx="8" cy="8" r="1" fill="#00FF41"/>',
    "fork": '<circle cx="4" cy="3" r="1.8"/><circle cx="12" cy="3" r="1.8"/><circle cx="8" cy="13" r="1.8"/>'
            '<path d="M4 4.8v1.2a2 2 0 0 0 2 2h4a2 2 0 0 0 2-2V4.8M8 8v3.2"/>',
    "pulse": '<polyline points="1,8 4,8 6,3 9,13 11,8 15,8"/>',
    "code": '<polyline points="5.5,4 1.5,8 5.5,12"/><polyline points="10.5,4 14.5,8 10.5,12"/>',
}


def icon(name, x, y, scale=1.0):
    return (
        f'<g transform="translate({x} {y}) scale({scale})" fill="none" stroke="{VALUE}" '
        f'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>'
    )


def svg_open(title, desc):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-labelledby="t d" font-family="Segoe UI, Ubuntu, \'Helvetica Neue\', Arial, sans-serif">'
        f'<title id="t">{html.escape(title)}</title><desc id="d">{html.escape(desc)}</desc>'
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="16" fill="{BG}" '
        f'stroke="{BORDER}" stroke-opacity="0.5"/>'
    )


def stats_card(stats, lang="pt"):
    t = STRINGS[lang]
    rows = [
        ("star", t["stars"], stats["stars"]),
        ("commit", t["contributions"], stats["contributions"]),
        ("pr", t["prs"], stats["prs"]),
        ("issue", t["issues"], stats["issues"]),
        ("fork", t["contributed_to"], stats["contributed_to"]),
    ]
    desc = "; ".join(f"{label}: {value}" for _, label, value in rows)
    out = [svg_open(t["stats_title"], desc)]
    out.append(icon("pulse", 24, 26, 1.25))
    out.append(f'<text x="50" y="42" font-size="18" font-weight="700" fill="{TITLE}">{html.escape(t["stats_title"])}</text>')

    value_x = 272 if SHOW_RANK else 380
    for i, (name, label, value) in enumerate(rows):
        y = 82 + i * 28
        out.append(icon(name, 24, y - 12))
        out.append(f'<text x="50" y="{y}" font-size="14" fill="{TEXT}">{html.escape(label)}</text>')
        out.append(
            f'<text x="{value_x}" y="{y}" font-size="14" font-weight="700" fill="{VALUE}" '
            f'text-anchor="end">{fmt_int(value, lang)}</text>'
        )

    if SHOW_RANK:
        cx, cy, r = 336, 118, 40
        circ = 2 * math.pi * r
        frac = max(0.05, min(1.0, 1 - stats["rank_value"]))
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{TRACK}" stroke-width="8"/>')
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{VALUE}" stroke-width="8" '
            f'stroke-linecap="round" stroke-dasharray="{circ * frac:.2f} {circ:.2f}" '
            f'transform="rotate(-90 {cx} {cy})"/>'
        )
        out.append(
            f'<text x="{cx}" y="{cy + 11}" font-size="32" font-weight="700" fill="{VALUE}" '
            f'text-anchor="middle">{html.escape(stats["rank_level"])}</text>'
        )
        out.append(
            f'<rect x="{cx - 30}" y="178" width="60" height="20" rx="10" fill="#001a00" '
            f'stroke="{BORDER}" stroke-opacity="0.5"/>'
        )
        out.append(f'<text x="{cx}" y="192" font-size="11" fill="{TEXT}" text-anchor="middle">RANK</text>')

    out.append("</svg>")
    return "".join(out)


def langs_card(langs, lang="pt"):
    t = STRINGS[lang]
    top = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:MAX_LANGS]
    total = sum(v["size"] for _, v in top) or 1
    shares = [(name, v["color"], v["size"] / total * 100) for name, v in top]

    desc = ", ".join(f"{n} {fmt_pct(p, lang)}" for n, _, p in shares) or t["no_data"]
    out = [svg_open(t["langs_title"], desc)]
    out.append(icon("code", 24, 26, 1.25))
    out.append(f'<text x="50" y="42" font-size="18" font-weight="700" fill="{TITLE}">{html.escape(t["langs_title"])}</text>')

    if not shares:
        out.append(f'<text x="24" y="110" font-size="14" fill="{TEXT}">{html.escape(t["no_langs"])}</text></svg>')
        return "".join(out)

    bar_x, bar_y, bar_w, bar_h = 24, 62, 372, 10
    out.append(
        f'<defs><clipPath id="bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/></clipPath></defs>'
    )
    out.append('<g clip-path="url(#bar)">')
    x = float(bar_x)
    for name, color, pct in shares:
        seg = bar_w * pct / 100
        out.append(f'<rect x="{x:.2f}" y="{bar_y}" width="{seg + 0.5:.2f}" height="{bar_h}" fill="{html.escape(color)}"/>')
        x += seg
    out.append("</g>")

    for i, (name, color, pct) in enumerate(shares):
        col, row = i % 2, i // 2
        cx0 = 24 + col * 190
        y = 108 + row * 30
        out.append(f'<circle cx="{cx0 + 5}" cy="{y - 5}" r="5" fill="{html.escape(color)}"/>')
        out.append(f'<text x="{cx0 + 18}" y="{y}" font-size="13" fill="{TEXT}">{html.escape(name)}</text>')
        out.append(
            f'<text x="{cx0 + 176}" y="{y}" font-size="13" font-weight="700" fill="{VALUE}" '
            f'text-anchor="end">{fmt_pct(pct, lang)}</text>'
        )

    out.append("</svg>")
    return "".join(out)


def main():
    out_dir = OUT_DIR
    if "--out" in sys.argv:
        out_dir = sys.argv[sys.argv.index("--out") + 1]

    if "--demo" in sys.argv:
        stats, langs = demo_data()
    else:
        stats, langs = collect(graphql(QUERY, {"login": LOGIN}))

    os.makedirs(out_dir, exist_ok=True)
    for lang, t in STRINGS.items():
        suffix = t["suffix"]
        with open(os.path.join(out_dir, f"github-stats{suffix}.svg"), "w", encoding="utf-8") as f:
            f.write(stats_card(stats, lang))
        with open(os.path.join(out_dir, f"top-langs{suffix}.svg"), "w", encoding="utf-8") as f:
            f.write(langs_card(langs, lang))
    print(f"Cards gerados em {out_dir}/")


if __name__ == "__main__":
    main()
