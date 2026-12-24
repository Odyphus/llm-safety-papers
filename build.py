"""Build a static bilingual bibliography using only the Python standard library."""

from __future__ import annotations
import base64
from collections import Counter, defaultdict
from html import escape
from pathlib import Path
import json
import hashlib
import zipfile
import re

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
SRC = ROOT / "src"
ICONS = json.loads((SRC / "icons.json").read_text("utf8"))
TOPIC_DESCRIPTIONS = json.loads((SRC / "topics.json").read_text("utf8"))
CODES = "AHRCDWBEJSTUMYFPV"
PUBLIC_FIELDS = set(
    "id code venue track status title by pa topic scope focus agent multi keywords record forum paper preprint pt html doi axdate axversion axlast subjects prepo".split()
)
PUBLIC_META = set("stamp root gh topics eng slugs name total coverage".split())
VENUES = ["NeurIPS 2026", "ICLR 2027"]
VENUE_SLUG = {"NeurIPS 2026": "neurips-2026", "ICLR 2027": "iclr-2027"}
LEX = {
    "安全研究": "Safety research",
    "相邻研究": "Adjacent research",
    "语言模型": "Language models",
    "多模态": "Multimodal",
    "智能体": "Agents",
    "多模态智能体": "Multimodal agents",
    "具身模型": "Embodied models",
    "主会": "Main track",
    "观点论文": "Position papers",
    "评测与数据集": "Evaluations & datasets",
}
PROVIDERS = [
    (
        "NeurIPS 2026",
        "https://neurips.cc/virtual/2026/papers.html",
        "官方论文与会议日程",
        "Official program and papers",
    ),
    (
        "ICLR 2027",
        "https://openreview.net/group?id=ICLR.cc/2027/Conference",
        "OpenReview 的论文、评审与决定",
        "OpenReview submissions, reviews and decisions",
    ),
    (
        "ICLR 2027 submissions",
        "https://huggingface.co/datasets/ngocquanofficial/iclr2027-submissions",
        "公开投稿记录的归档",
        "Public submission archive",
    ),
    (
        "ICLR 2027 accepted papers",
        "https://github.com/23whguo/iclr-2027-accepted-papers",
        "交叉核对录用名单",
        "Acceptance list cross-check",
    ),
    (
        "Paper Copilot",
        "https://github.com/papercopilot/paperlists",
        "会议分轨与公开元数据",
        "Public track metadata",
    ),
    ("arXiv", "https://arxiv.org/", "预印本作者、版本与全文", "Preprint credits, versions and full text"),
    ("Figshare", "https://figshare.com/", "公开预印本", "Public preprints"),
    ("Zenodo", "https://zenodo.org/", "公开预印本与相关资料", "Public preprints and research materials"),
    (
        "DataCite",
        "https://commons.datacite.org/",
        "核对预印本 DOI、学科、作者和版本日期",
        "Preprint DOIs, subject headings, authors and version dates",
    ),
    (
        "arXiv metadata",
        "https://www.kaggle.com/datasets/Cornell-University/arxiv",
        "预印本题名与摘要匹配",
        "Preprint title and abstract matching",
    ),
]


def current_export():
    book = DOCS / "data" / "llm-safety-papers.xlsx"
    if not book.is_file():
        return False
    checksum = (
        hashlib.sha256((DOCS / "data/library.json").read_bytes().replace(b"\r\n", b"\n"))
        .hexdigest()
        .encode("ascii")
    )
    with zipfile.ZipFile(book) as z:
        return any(
            checksum in z.read(name)
            for name in z.namelist()
            if name == "xl/sharedStrings.xml" or name.startswith("xl/worksheets/sheet")
        )


def e(s):
    return escape(str(s), quote=True)


def js(obj):
    return (
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
        .replace("\u2028", r"\u2028")
        .replace("\u2029", r"\u2029")
    )


def write(p, source):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(source.rstrip() + "\n", encoding="utf-8", newline="\n")


def asset(path):
    return (ASSETS / path).read_text("utf8")


def icon(k, extra=""):
    return f'<svg class="i {extra}" viewBox="0 0 24 24" aria-hidden="true">{ICONS[k]}</svg>'


def link(href, caption, cls="", new=False, attrs=""):
    ex = ' target="_blank" rel="noopener noreferrer"' if new else ""
    return f'<a href="{e(href)}" class="{cls}"{ex} {attrs}>{caption}</a>'


def external(href, caption, cls=""):
    return link(href, e(caption) + icon("out"), cls, True)


def edition(x):
    match = re.search(r"v\d+$", x["html"])
    return match[0] if match and x["axversion"] and match[0] != x["axversion"] else ""


def authors(x):
    return x["by"] or x.get("namecheck") or x["pa"]


def tex_text(value):
    # Preserve the few math and emphasis commands used by these titles.
    safe = re.sub(r"\\\\\s*", " ", value)
    safe = re.sub(r"\\(?!(?:infty|mathcal|tau|textit)\b)", r"\\textbackslash{}", safe)
    assert safe.count("{") == safe.count("}") and safe.count("$") % 2 == 0
    safe = re.sub(r"([&#%])", r"\\\1", safe)
    return "".join(
        seg if i % 2 else seg.replace("_", r"\_") for i, seg in enumerate(re.split(r"(\$[^$]+\$)", safe))
    )


def bib(x):
    # Conference citations contain only credits confirmed by that venue.
    pending = x["status"] == "Conditional Accept"
    kind = "misc" if pending else "inproceedings"
    key = VENUE_SLUG[x["venue"]].replace("-", "") + "_" + x["code"]
    values = {"title": "{" + tex_text(x["title"]) + "}"}
    if x["by"]:
        values["author"] = " and ".join(tex_text(a) for a in x["by"])
    if pending:
        values["note"] = x["venue"] + " conditional acceptance at the time of indexing"
    else:
        values["booktitle"] = (
            "Advances in Neural Information Processing Systems"
            if x["venue"].startswith("N")
            else "International Conference on Learning Representations"
        )
        values["year"] = x["venue"][-4:]
        if x["track"] != "主会":
            values["note"] = tex_text(LEX[x["track"]])
    values["url"] = x["forum"]
    return (
        "@"
        + kind
        + "{"
        + key
        + ",\n"
        + ",\n".join("  " + k + " = {" + v + "}" for k, v in values.items())
        + "\n}"
    )


def validate(m, rows):
    assert m["total"] == len(rows) == len(set(r["id"] for r in rows)) == len(set(r["code"] for r in rows))
    assert set(TOPIC_DESCRIPTIONS) == set(CODES) == set(m["topics"]) == set(m["eng"]) == set(m["slugs"])
    assert set(m) == PUBLIC_META and set(m["coverage"]) == {"neurips", "iclr", "reviewed"}
    assert all(set(x) == PUBLIC_FIELDS for x in rows), "Use only documented public catalogue fields"
    for x in rows:
        assert re.fullmatch(r"[NIPD]\d{5,6}", x["code"]) and re.fullmatch(r"[a-zA-Z0-9_-]{5,20}", x["id"])
        assert x["topic"] in CODES and x["venue"] in VENUES
        assert x["forum"] == "https://openreview.net/forum?id=" + x["id"]
        assert x["paper"] == "https://openreview.net/pdf?id=" + x["id"]
        assert x["record"] == x["forum"] or re.fullmatch(
            r"https://neurips.cc/virtual/2026/[a-zA-Z-]+/\d+", x["record"]
        ), x["record"]
        assert not x["preprint"] or re.fullmatch(r"\d{4}\.\d{4,5}", x["preprint"])
        assert (
            not x["html"]
            or (
                x["preprint"]
                and re.fullmatch(
                    r"https://arxiv\.org/html/" + re.escape(x["preprint"]) + r"(?:v\d+)?", x["html"]
                )
            )
            or x["html"] == "https://jeremyjc67.github.io/papers/agentecc/html/"
        )
        assert bool(x["pa"]) <= bool(x["prepo"])
        assert x["prepo"] in ("", "arXiv", "Figshare", "Zenodo")
        assert (
            not x.get("doi")
            or (x["preprint"] and x["doi"] == "10.48550/arxiv." + x["preprint"])
            or (
                x["prepo"] in ("Zenodo", "Figshare")
                and re.fullmatch(r"10\.(?:5281/zenodo\.|6084/m9\.figshare\.)\d+", x["doi"])
            )
        )
        assert not x.get("axversion") or re.fullmatch(r"v\d+", x["axversion"])


def record_path(x):
    return "papers/" + x["code"].lower() + ".html"


def topic_path(m, k):
    return "topics/" + m["slugs"][k] + ".html"


def venue_path(v):
    return "venues/" + VENUE_SLUG[v] + ".html"


def name(en):
    return "LLM Safety Papers" if en else "大模型安全论文库"


def prefix(en):
    return "en/" if en else ""


def order(m, k, en):
    return m["eng" if en else "topics"][k]


def tval(v, en):
    return LEX.get(v, v) if en else v


def label(v, en):
    return {"Accept": ("录用", "Accepted"), "Conditional Accept": ("条件录用", "Conditional accept")}.get(
        v, (v, v)
    )[int(en)]


def meta_row(x, m, en):
    l = [
        ("venue", x["venue"]),
        ("hold" if x["status"] == "Conditional Accept" else "", label(x["status"], en)),
        ("", order(m, x["topic"], en)),
    ]
    if x["scope"] == "相邻研究":
        l.append(("", tval(x["scope"], en)))
    return '<div class="rowmeta">' + "".join(f'<span class="{c}">{e(z)}</span>' for c, z in l) + "</div>"


def byline(x, en, brief=False):
    names = authors(x)
    if not names:
        return '<p class="byline">' + ("Author list not verified" if en else "暂未核到作者名单") + "</p>"
    count = len(names)
    people = ", ".join(names[:5] if brief else names)
    if count > 5 and brief:
        people += " + " + str(count - 5) if en else " 等 " + str(count) + " 人"
    s = ""
    if not x["by"]:
        role = ("Preprint authors" if en else "预印本署名") if not x.get("namecheck") else "会议截图署名"
        s = '<span class="source">' + role + "</span>"
    return '<p class="byline">' + s + e(people) + "</p>"


def schema_paper(x, m, en, path):
    topic = order(m, x["topic"], en)
    res = {
        "@type": "ScholarlyArticle",
        "name": x["title"],
        "headline": x["title"],
        "inLanguage": "en",
        "url": m["root"] + path,
        "identifier": {"@type": "PropertyValue", "propertyID": "OpenReview", "value": x["id"]},
        "mainEntityOfPage": m["root"] + path,
        "sameAs": x["forum"],
        "about": {"@type": "Thing", "name": topic},
        "keywords": x["keywords"] or [topic],
        "isPartOf": {
            "@type": "CreativeWork",
            "name": x["venue"],
            "url": PROVIDERS[0 if x["venue"].startswith("N") else 1][1],
        },
    }
    if x["by"]:
        res["author"] = [{"@type": "Person", "name": a} for a in x["by"]]
    if x["prepo"]:
        other = {
            "@type": "ScholarlyArticle",
            "url": (
                "https://arxiv.org/abs/" + x["preprint"] if x["preprint"] else "https://doi.org/" + x["doi"]
            ),
        }
        if x.get("doi"):
            other["identifier"] = "https://doi.org/" + x["doi"]
        if x["axversion"]:
            other["version"] = x["axversion"]
        res["workExample"] = other
    return res


def crumb(m, en, parts):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": n, "item": m["root"] + prefix(en) + path, "name": v}
            for n, (v, path) in enumerate([(name(en), "")] + parts, 1)
        ],
    }


def inline_style():
    css = asset("site.css")
    for font in ("source-serif-4", "source-sans-3"):
        data = base64.b64encode((ASSETS / (font + ".woff2")).read_bytes()).decode()
        css = css.replace(font + ".woff2", "data:font/woff2;base64," + data)
        css += "\n/* " + asset(font + "-LICENSE.txt").replace("*/", "* /") + " */\n"
    return "<style>" + css + "</style>"


class Page:
    def __init__(self, m, en=False, route="", offline=False):
        self.m = m
        self.en = en
        self.off = offline
        self.route = route
        self.path = prefix(en) + route
        self.up = "../" * self.path.count("/")
        self.home = self.up + prefix(en)
        self.site = m["root"] + prefix(en)
        self.uid = m["root"] + self.path
        self.brand = name(en)

    def t(self, zh, en):
        return en if self.en else zh

    def url(self, path=""):
        return (self.m["root"] + prefix(self.en) + path) if self.off else (self.home + path or "./")

    def nav(self):
        t = self.t
        img = (
            asset("mark.svg").replace("<svg ", '<svg aria-hidden="true" ')
            if self.off
            else f'<img src="{self.up}assets/mark.svg" alt="" width="35" height="35">'
        )
        wrap = lambda s: '<span class="label">' + s + "</span>"
        html = link(
            "#list" if self.off else self.url(),
            img + "<span>LLM Safety Papers</span>",
            "brand",
            attrs='id="brand" aria-label="' + t("全部论文", "All papers") + '"',
        )
        actions = link(self.url("topics/"), t("主题目录", "Topics"), "action aux", self.off)
        actions += link(self.url("about.html"), t("收录说明", "About"), "action aux", self.off)
        if self.off:
            actions += link(
                self.m["excel"],
                icon("download") + wrap("Excel"),
                "action",
                attrs='aria-label="打开 Excel" title="打开 Excel"',
            )
        else:
            actions += link(
                (
                    self.up + prefix(not self.en) + self.route
                    if self.route
                    else self.up + prefix(not self.en) + "index.html"
                ),
                t("EN", "中文"),
                "action",
                attrs='id="switchLanguage" lang="'
                + t("en", "zh-CN")
                + '" title="'
                + t("Read in English", "使用中文")
                + '"',
            )
        saved = t("阅读清单", "Reading list")
        savedBody = icon("save") + wrap(saved) + '<span id="savedN"></span>'
        if self.route == "":
            actions += (
                '<button class="action" id="openSaved" aria-pressed="false" title="'
                + saved
                + '" aria-label="'
                + saved
                + '">'
                + savedBody
                + "</button>"
            )
        else:
            actions += link(
                self.url() + "#saved=1", savedBody, "action", attrs='aria-label="' + saved + '"'
            )
        actions += f'<div class="tools"><button type="button" id="theme" class="icon" title="{t("切换配色","Change theme")}" aria-label="{t("切换配色","Change theme")}">{icon("sun","sun")}{icon("moon","moon")}</button>'
        actions += (
            link(
                self.m["gh"],
                icon("repo") + wrap("GitHub"),
                "action",
                True,
                attrs='title="GitHub" aria-label="GitHub"',
            )
            + "</div>"
        )
        return (
            '<header class="top"><nav aria-label="'
            + t("主导航", "Primary")
            + '" class="nav wrap">'
            + html
            + '<div class="actions">'
            + actions
            + "</div></nav></header>"
        )

    def foot(self):
        t = self.t
        foot = link(self.url("about.html"), t("收录说明与来源", "Scope and sources"), new=self.off)
        foot += link(self.url("topics/"), t("按主题浏览", "Topic index"), new=self.off)
        for v in VENUES:
            foot += link(self.url(venue_path(v)), v, new=self.off)
        if self.off:
            foot += link(self.m["excel"], "Excel 题录") + link(self.url(), "在线论文库", new=True)
        else:
            if HAS_EXCEL:
                foot += link(
                    self.up + "data/llm-safety-papers.xlsx",
                    t("下载 Excel", "Download Excel"),
                    attrs="download",
                )
            foot += link(self.up + "data/library.json", t("下载 JSON", "Download JSON"), attrs="download")
        foot += link(self.m["gh"] + "/issues", t("报告问题", "Report an issue"), new=True)
        desc = t(
            "本库独立整理。署名与版本可能变化，正式引用前请核对会议记录。",
            "An independent bibliography. Check authorship and versions against the conference record before citing.",
        )
        if self.off:
            desc += " 本地阅读页从 PDF 提取文字，公式和图表请对照原件。"
        return (
            '<footer><div class="wrap"><div class="flex">'
            + foot
            + "</div><p>"
            + desc
            + " · "
            + t("更新于 ", "Updated ")
            + self.m["stamp"]
            + "</p></div></footer>"
        )

    def html(self, title, desc, main, ld=None, x=None, config=None):
        en = self.en
        t = self.t
        lang = t("zh-CN", "en")
        top = (
            '<!doctype html>\n<html lang="'
            + lang
            + '"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
        )
        top += "<title>" + e(title) + '</title>\n<meta name="description" content="' + e(desc) + '">\n'
        top += '<meta name="theme-color" content="#00594b"><script>' + asset("theme.js") + "</script>\n"
        if self.off:
            top += '<meta name="robots" content="noindex,nofollow">' + inline_style()
        else:
            path = self.up + "assets/"
            top += f'<link rel="icon" type="image/svg+xml" href="{path}mark.svg"><link rel="stylesheet" href="{path}site.css?v=2">\n'
            for font in ["source-sans-3", "source-serif-4"]:
                top += f'<link rel="preload" href="{path}{font}.woff2" as="font" type="font/woff2" crossorigin>\n'
            top += '<link rel="canonical" href="' + self.uid + '">\n'
            for code, base in [("zh-Hans", ""), ("en", "en/"), ("x-default", "")]:
                top += (
                    f'<link rel="alternate" hreflang="{code}" href="{self.m["root"]}{base}{self.route}">\n'
                )
            card = self.m["root"] + "assets/" + t("cover-zh", "cover-en") + ".png"
            meta = {
                "og:title": title,
                "og:description": desc,
                "og:site_name": "LLM Safety Papers",
                "og:locale": t("zh_CN", "en_US"),
                "og:type": "article" if x else "website",
                "og:url": self.uid,
                "og:image": card,
                "og:image:alt": self.brand + " · NeurIPS 2026 / ICLR 2027",
                "og:image:width": "1200",
                "og:image:height": "630",
                "og:image:type": "image/png",
                "twitter:image:alt": self.brand + " · NeurIPS 2026 / ICLR 2027",
                "twitter:card": "summary_large_image",
                "twitter:title": title,
                "twitter:description": desc,
                "twitter:image": card,
                "robots": "index,follow,max-image-preview:large",
            }
            for prop, v in meta.items():
                top += (
                    f'<meta {"property" if prop.startswith("og:") else "name"}="{prop}" content="{e(v)}">\n'
                )
            if x:
                pairs = [
                    ("citation_title", x["title"]),
                    ("citation_abstract_html_url", x["forum"]),
                    ("citation_pdf_url", x["paper"]),
                    ("citation_language", "en"),
                ]
                # Keep preprint authors distinct and leave the publication year unset until confirmed.
                if x["status"] != "Conditional Accept":
                    pairs += [("citation_conference_title", x["venue"])]
                pairs += [("citation_author", a) for a in x["by"]]
                if x["keywords"]:
                    pairs.append(("citation_keywords", "; ".join(x["keywords"])))
                for prop, v in pairs:
                    top += f'<meta name="{prop}" content="{e(v)}">\n'
            if ld:
                top += (
                    '<script type="application/ld+json">'
                    + js({"@context": "https://schema.org", "@graph": ld})
                    + "</script>\n"
                )
        body = (
            '</head><body><a class="skip" href="#main">'
            + t("跳到正文", "Skip to content")
            + "</a>"
            + self.nav()
            + main
            + self.foot()
        )
        body += '<div id="toast" role="status" hidden></div>'
        flags = {
            "off": self.off,
            "en": en,
            "home": self.home or "./",
            "root": self.up or "./",
            "page": self.route,
        }
        if config:
            flags.update(config)
        if not self.route:
            flags["icons"] = ICONS
        body += '<script id="settings" type="application/json">' + js(flags) + "</script>\n"
        for src in (["common.js", "search.js"] if not self.route else ["common.js"]):
            body += (
                "<script>" + asset(src) + "</script>"
                if self.off
                else f'<script defer src="{self.up}assets/{src}?v=2"></script>'
            ) + "\n"
        return top + body + "</body></html>"

    def trail(self, parts):
        return (
            '<nav class="trail" aria-label="'
            + self.t("位置", "Breadcrumb")
            + '">'
            + link(self.url(), e(self.brand))
            + "".join(link(self.url(p), e(s)) if p else "<span>" + e(s) + "</span>" for s, p in parts)
            + "</nav>"
        )

    def list_item(self, x):
        linkto = link(self.url(record_path(x)), e(x["title"]))
        rec = external(x["record"], self.t("会议页", "Record"))
        access = external(x["html"], ("HTML " + edition(x)).rstrip(), "mainlink") if x["html"] else ""
        return f'<li>{meta_row(x,self.m,self.en)}<h2 lang="en">{linkto}</h2>{byline(x,self.en,True)}<p class="links">{access}{rec}</p></li>'

    def page(self, title, intro, main, crumbs=None, ld=None):
        s = '<main id="main" class="wrap detail">' + self.trail(crumbs or [(title, "")])
        s += (
            '<header class="pagehead"><p class="edition">NeurIPS 2026 &nbsp; / &nbsp; ICLR 2027</p><h1>'
            + e(title)
            + '</h1><p class="intro">'
            + e(intro)
            + "</p></header>"
            + main
            + "</main>"
        )
        title_tag = title + " · " + self.brand
        if self.route.startswith("topics/") and self.route != "topics/":
            title_tag += " | NeurIPS 2026 & ICLR 2027"
        return self.html(title_tag, intro, s, ld)

    def article(self, x, others):
        t = self.t
        en = self.en
        m = self.m
        venue = x["venue"]
        topic = order(m, x["topic"], en)
        route = topic_path(m, x["topic"])
        fore = [(topic, route), (x["code"], "")]
        body = (
            '<main id="main" class="wrap detail">'
            + self.trail(fore)
            + '<article><header class="paperhead">'
            + meta_row(x, m, en)
        )
        body += '<h1 lang="en" class="paper-title">' + e(x["title"]) + "</h1>" + byline(x, en)
        body += '<div class="paper-actions">'
        if x["html"]:
            body += external(
                x["html"], (t("HTML 全文", "HTML full text") + " " + edition(x)).rstrip(), "btn solid"
            )
        body += external(
            x["record"], t("会议页与摘要", "Record & abstract"), "btn" if x["html"] else "btn solid"
        )
        body += external(x["paper"], "PDF", "btn")
        if x["forum"] != x["record"]:
            body += external(x["forum"], "OpenReview", "btn")
        if x["preprint"]:
            body += external("https://arxiv.org/abs/" + x["preprint"], "arXiv", "btn")
        elif x["prepo"]:
            body += external("https://doi.org/" + x["doi"], x["prepo"], "btn")
        body += (
            '<button class="btn save" data-code="'
            + x["code"]
            + '" aria-pressed="false">'
            + icon("save")
            + "<span>"
            + t("加入清单", "Save")
            + "</span></button>"
        )
        body += '</div></header><div class="details"><article>'
        if x["keywords"]:
            body += (
                "<section><h2>"
                + t("原始关键词", "Source keywords")
                + '</h2><div class="keywords">'
                + "".join("<span>" + e(k) + "</span>" for k in x["keywords"])
                + "</div></section>"
            )
        body += "<section><h2>" + t("来源与版本", "Sources and versions") + "</h2>"
        text = [
            link(x["record"], t("会议页面", "Conference record"), new=True)
            + t("收录了这篇论文的摘要，评审记录见 ", " includes the abstract. Reviews are available on ")
            + link(x["forum"], "OpenReview", new=True)
            + t("。", ".")
        ]
        if x["status"] == "Conditional Accept":
            text.append(
                t(
                    "此条决定为条件录用，最终状态请核对会议记录。",
                    "The decision is conditional. Check the final conference record.",
                )
            )
        if x["preprint"]:
            pre = link("https://arxiv.org/abs/" + x["preprint"], "arXiv:" + x["preprint"], new=True)
            text.append(
                t("关联预印本 ", "Matched preprint ")
                + pre
                + t(
                    "，内容和署名可能与会议版本有差异。",
                    ". Its text and authors may differ from the conference version.",
                )
            )
            if x.get("doi"):
                doi = link("https://doi.org/" + x["doi"], e(x["doi"]), new=True)
                info = t("预印本 DOI 为 ", "Preprint DOI ") + doi
                if x["axdate"] != x["axlast"]:
                    info += (
                        t("。首次提交于 ", " · First submitted ")
                        + e(x["axdate"])
                        + t("，", " · ")
                        + e(x["axversion"])
                        + t(" 提交于 ", " submitted ")
                        + e(x["axlast"])
                        + t("。", ".")
                    )
                else:
                    info += " · " + e(x["axversion"]) + " · " + e(x["axdate"])
                text.append(info)
            if edition(x):
                text.append(
                    t(
                        f'网页全文链接打开的是 {edition(x)}，预印本记录已更新至 {x["axversion"]}。核对图表和实验数字时，请查看对应版本。',
                        f'The HTML link opens {edition(x)}. The preprint record lists {x["axversion"]}. Check the corresponding version for figures and results.',
                    )
                )
            if x.get("subjects"):
                text.append(
                    t("arXiv 学科分类为 ", "arXiv subjects include ") + e(" · ".join(x["subjects"]))
                )
            if x["pt"]:
                text.append(t("预印本的题名为 ", "Preprint title is ") + f'<em lang="en">{e(x["pt"])}</em>')
            if x["by"] and x["pa"] and x["by"] != x["pa"]:
                text.append(t("预印本署名为 ", "Preprint authors are ") + e(", ".join(x["pa"])))
        elif x["prepo"]:
            doi = link("https://doi.org/" + x["doi"], e(x["doi"]), new=True)
            text.append(
                t("关联预印本发布在 ", "Preprint on ") + x["prepo"] + " · " + e(x["axdate"]) + " · " + doi
            )
        if not x["by"]:
            text.append(
                t(
                    "尚未核到会议署名。引用模板将作者留空，请在正式引用前核对。",
                    "Conference authorship is unverified. Add the confirmed authors before using the citation.",
                )
            )
        body += "".join("<p>" + p + "</p>" for p in text) + "</section>"
        body += (
            '<section><details class="cite"><summary>'
            + t("查看 BibTeX 引用模板", "Show BibTeX draft")
            + '</summary><pre id="citation">'
            + e(bib(x))
            + '</pre><button id="copyBib" class="btn">'
            + t("复制 BibTeX", "Copy BibTeX")
            + "</button></details></section></article><aside><h2>"
            + t("论文信息", "Paper details")
            + "</h2><dl>"
        )
        for a, b in [
            (t("会议", "Venue"), link(self.url(venue_path(venue)), venue)),
            (t("分轨", "Track"), tval(x["track"], en)),
            (t("主题", "Topic"), link(self.url(route), e(topic))),
            (t("研究对象", "Focus"), tval(x["focus"], en)),
            (t("范围", "Scope"), tval(x["scope"], en)),
            (t("索引号", "Index ID"), x["code"]),
            ("OpenReview", link(x["forum"], e(x["id"]), "mono", True)),
        ]:
            body += f"<div><dt>{a}</dt><dd>{b}</dd></div>"
        body += "</dl></aside></div></article>"
        body += '<section class="related"><h2>' + t("同主题论文", "Related papers") + "</h2><ul>"
        for y in others:
            body += (
                "<li><span>"
                + y["venue"]
                + "</span>"
                + link(self.url(record_path(y)), e(y["title"]))
                + "</li>"
            )
        body += (
            '</ul></section><p class="backtop">'
            + link(self.url() + "#topic=" + x["topic"], t("筛选同主题论文", "Filter this topic"), "btn")
            + "</p></main>"
        )
        intro = " · ".join([venue, label(x["status"], en), topic, x["code"]])
        detail = x["title"][:84].rsplit(" ", 1)[0] + "…" if len(x["title"]) > 84 else x["title"]
        desc = (
            intro
            + " — "
            + detail
            + t("。查看摘要来源、全文入口与引用信息。", " · Abstract, full text links and citation.")
        )
        return self.html(
            x["title"] + " | " + venue,
            desc,
            body,
            [schema_paper(x, m, en, self.path), crumb(m, en, [(topic, route), (x["title"], self.route)])],
            x,
        )


def selector(k, desc, choices):
    return (
        f'<label class="select"><select id="{k}" aria-label="{e(desc)}">'
        + "".join(f'<option value="{e(v)}">{e(text)}</option>' for v, text in choices)
        + "</select>"
        + icon("down")
        + "</label>"
    )


def index_page(m, rows, en=False, off=False):
    pg = Page(m, en, offline=off)
    t = pg.t
    title = pg.brand + " · NeurIPS 2026 & ICLR 2027"
    size = len(rows)
    cnt = Counter(r["venue"] for r in rows)
    nm = Counter(r["topic"] for r in rows)
    n = len(m["topics"])
    intro = t(
        f"共 {size:,} 篇论文，按 {n} 个研究主题分类。",
        f"Browse {size:,} papers across {n} research topics.",
    )
    intro = intro.replace(f"{size:,}", f"<strong>{size:,}</strong>")
    desc = t(
        f"按会议、主题、作者或关键词检索 NeurIPS 2026 和 ICLR 2027 的 {size:,} 篇大模型安全及相关论文。查看摘要来源、预印本及全文链接。",
        f"Search {size:,} LLM safety and related papers from NeurIPS 2026 and ICLR 2027 by topic, author, keyword or venue. Find abstracts, preprints and full texts.",
    )
    ph = (
        "搜索标题、作者、关键词或摘要"
        if off
        else t("搜索标题、作者、关键词或编号", "Search by title, author, keyword or ID")
    )
    primary = (
        '<main class="wrap" id="main"><section class="hero"><div><p class="edition">NeurIPS 2026 &nbsp; / &nbsp; ICLR 2027</p><h1>'
        + pg.brand
        + '</h1><p class="subtitle">'
        + intro
        + "</p>"
    )
    primary += (
        '<form class="searchbar" role="search" id="searchForm">'
        + icon("search")
        + '<input type="search" spellcheck="false" id="q" name="q" placeholder="'
        + ph
        + '" aria-label="'
        + ph
        + '" maxlength="300" autocomplete="off"><kbd aria-hidden="true" id="hot">/</kbd><button class="icon" id="clearSearch" type="button" aria-label="'
        + t("清除搜索", "Clear search")
        + '" hidden>'
        + icon("close")
        + "</button></form></div>"
    )
    primary += (SRC / "folio.svg").read_text("utf8") + "</section>"
    primary += (
        '<section class="branch" id="list"><div class="views" role="group" aria-label="'
        + t("会议", "Venue")
        + '">'
    )
    for opt, s, ct in [
        ("", t("全部", "All"), size),
        ("N", VENUES[0], cnt[VENUES[0]]),
        ("I", VENUES[1], cnt[VENUES[1]]),
    ]:
        primary += f'<button type="button" data-venue="{opt}" aria-pressed="{str(not opt).lower()}">{s} <span>{ct:,}</span></button>'
    export = t("导出结果", "Export results")
    primary += "</div>"
    if HAS_EXCEL and not off:
        primary += link(
            pg.up + "data/llm-safety-papers.xlsx",
            icon("download") + "<span>Excel</span>",
            "tlink exportall",
            attrs='download title="'
            + t("下载完整题录", "Download the complete catalogue")
            + '" aria-label="'
            + t("下载完整 Excel 题录", "Download the full Excel catalogue")
            + '"',
        )
    primary += (
        '<button type="button" class="tlink" id="download" title="'
        + export
        + ' CSV" aria-label="'
        + export
        + ' CSV">'
        + icon("download")
        + '<span class="export-text">'
        + export
        + " CSV</span></button></section>"
    )
    primary += (
        '<div class="catalog"><aside class="mobile-facets"><div class="flex between"><h2>'
        + t("研究主题", "Research topics")
        + '</h2><button id="topicToggle" type="button" class="btn mobile" aria-expanded="false" aria-controls="facets"><span id="topicLabel">'
        + t("全部主题", "All topics")
        + "</span>"
        + icon("down")
        + "</button></div>"
    )
    primary += '<div class="facets" id="facets" hidden>'
    for k in [""] + list(CODES):
        text = order(m, k, en) if k else t("全部主题", "All topics")
        primary += f'<button data-topic="{k}" aria-pressed="{str(not k).lower()}">{e(text)}<span>{nm[k] if k else size:,}</span></button>'
    primary += (
        '</div><div class="aside-end">'
        + link(pg.url("topics/"), t("浏览主题目录", "Browse all topics") + icon("arrow"), new=off)
        + link(pg.url("about.html"), t("收录范围与来源", "Scope and sources") + icon("arrow"), new=off)
        + "</div></aside>"
    )
    primary += (
        '<section id="results" tabindex="-1" aria-label="'
        + t("检索结果", "Search results")
        + '"><div class="quick" role="group" aria-label="'
        + t("快捷筛选", "Quick filters")
        + '">'
    )
    quick = [
        (label, tval(label, en)) for label in ("语言模型", "多模态", "智能体", "多模态智能体", "具身模型")
    ]
    for k, text in quick:
        primary += (
            '<button class="chip" type="button" data-quick="'
            + k
            + '" aria-pressed="false">'
            + text
            + "</button>"
        )
    primary += (
        '<button class="chip" id="filterToggle" aria-expanded="false" aria-controls="extra">'
        + icon("filter")
        + '<span id="filterText">'
        + t("更多", "More")
        + "</span></button></div>"
    )
    primary += '<div id="extra" class="filters" hidden>'
    for key, lab, opts in [
        ("scope", t("研究范围", "Scope"), ["安全研究", "相邻研究"]),
        ("track", t("会议分轨", "Track"), ["主会", "评测与数据集", "观点论文"]),
    ]:
        primary += selector(key, lab, [("", lab)] + [(s, tval(s, en)) for s in opts])
    primary += selector(
        "status",
        t("录用或展示", "Decision or presentation"),
        [("", t("录用与展示", "Status")), ("final", t("不含条件录用", "Exclude conditional"))]
        + [(v, label(v, en)) for v in ["Accept", "Conditional Accept", "Oral", "Spotlight", "Poster"]],
    )
    choices = [
        ("", t("全文与版本", "Access")),
        ("html", t("有在线 HTML", "HTML available")),
        ("ax", t("有预印本", "Preprint available")),
    ]
    if off:
        choices += [("file", "有本地 PDF"), ("gap", "待补 PDF")]
    primary += selector("access", t("全文与版本", "Access"), choices)
    primary += '</div><p id="context" hidden></p>'
    primary += (
        '<div class="count"><div class="flex"><span id="countText" role="status" aria-live="polite">'
        + t(f"<strong>{size:,}</strong> 篇论文", f"<strong>{size:,}</strong> papers")
        + '</span><button type="button" id="reset" hidden>'
        + t("清空筛选", "Reset")
        + "</button></div>"
    )
    primary += (
        '<div class="result-tools"><label class="sort"><select id="sort" aria-label="'
        + t("排序方式", "Sort order")
        + '">'
    )
    for v, word in [
        ("", t("默认顺序", "Default")),
        ("title", t("按标题 A–Z", "Title A–Z")),
        ("code", t("按编号", "Index ID")),
        ("venue", t("按会议", "Venue")),
        ("html", t("在线全文优先", "HTML first")),
    ]:
        primary += f'<option value="{v}">{word}</option>'
    primary += "</select>" + icon("down") + '</label></div></div><div id="papers">'
    if not off:
        primary += '<ol class="listed">' + "".join(pg.list_item(x) for x in rows[:12]) + "</ol>"
    primary += (
        '</div><nav id="pager" class="pager" aria-label="'
        + t("翻页", "Pagination")
        + '"></nav></section></div>'
    )
    primary += (
        '<noscript><section class="static-directory"><h2>'
        + t("按主题浏览", "Browse by topic")
        + '</h2><div class="table-list">'
    )
    for k in CODES:
        primary += link(pg.url(topic_path(m, k)), e(order(m, k, en)) + f"<span>{nm[k]}</span>", new=off)
    primary += "</div></section></noscript></main>"
    data = {"lex": LEX}
    if off:
        data["library"] = {"papers": rows, "meta": m}
    ld = [
        {
            "@type": "WebSite",
            "@id": m["root"] + "#site",
            "name": "LLM Safety Papers",
            "alternateName": "大模型安全论文库",
            "url": m["root"],
            "inLanguage": ["en", "zh-CN"],
        },
        {
            "@type": "CollectionPage",
            "url": pg.uid,
            "name": title,
            "description": desc,
            "dateModified": m["stamp"],
            "inLanguage": t("zh-CN", "en"),
            "isPartOf": {"@id": m["root"] + "#site"},
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(rows),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i + 1,
                        "url": pg.site + record_path(x),
                        "name": x["title"],
                    }
                    for i, x in enumerate(rows[:12])
                ],
            },
        },
    ]
    return pg.html(title, desc, primary, ld, config=data)


def offline(m, rows, out):
    write(out, index_page(m, rows, off=True))


def browse(m, rows, en, topic=None, venue=None):
    if topic:
        route = topic_path(m, topic)
    elif venue:
        route = venue_path(venue)
    else:
        route = "topics/"
    pg = Page(m, en, route)
    t = pg.t
    if not topic and not venue:
        title = t("研究主题", "Research topics")
        desc = t(
            "按主题或会议浏览所有题录。每篇论文只计入一个主主题。",
            "Browse by topic or venue. Each paper has one primary topic.",
        )
        counts = Counter(x["topic"] for x in rows)
        body = '<div class="table-list">'
        for k in CODES:
            body += link(pg.url(topic_path(m, k)), e(order(m, k, en)) + f"<span>{counts[k]}</span>")
        body += '</div><section class="browse"><h2>' + t("会议", "Venues") + '</h2><div class="table-list">'
        for v in VENUES:
            body += link(pg.url(venue_path(v)), v + f'<span>{sum(1 for r in rows if r["venue"]==v)}</span>')
        return pg.page(title, desc, body + "</div></section>", ld=[crumb(m, en, [(title, route)])])
    title = order(m, topic, en) if topic else venue + t(" 大模型安全论文", " LLM safety papers")
    desc = t(f"共 {len(rows)} 篇。", "Browse " + str(len(rows)) + " papers. ")
    if topic:
        desc = (
            t(
                f"NeurIPS 2026 与 ICLR 2027 共 {len(rows)} 篇。",
                f"{len(rows)} papers from NeurIPS 2026 and ICLR 2027. ",
            )
            + TOPIC_DESCRIPTIONS[topic][int(en)]
        )
    elif venue == VENUES[0]:
        desc = t(
            f"从 NeurIPS 2026 主会、评测与数据集、观点论文三个分轨筛出 {len(rows)} 篇。打开论文页可核对报告形式、作者署名与不同版本。",
            f"{len(rows)} NeurIPS 2026 papers across the main, evaluations and datasets, and position paper tracks. Check presentation types, authors and preprint versions.",
        )
    else:
        cond = sum(x["status"] == "Conditional Accept" for x in rows)
        desc = t(
            f"ICLR 2027 共收录 {len(rows)} 篇，其中 {cond} 篇为条件录用。署名来源与预印本版本见每篇论文的独立页面。",
            f"{len(rows)} ICLR 2027 entries, including {cond} conditional acceptances. See each record for attribution and preprint versions.",
        )
    condition = "topic=" + topic if topic else "v=" + venue[0]
    body = '<div class="paper-actions">' + link(
        pg.url() + "#" + condition, t("在论文库中筛选", "Refine in the library"), "btn solid"
    )
    for key, cn, eng, field in [
        ("html", "有 HTML 全文", "HTML full text", "html"),
        ("ax", "有预印本", "Preprints", "prepo"),
    ]:
        n = sum(bool(r[field]) for r in rows)
        if n:
            body += link(pg.url() + "#" + condition + "&access=" + key, t(cn, eng) + " · " + str(n), "btn")
    body += link(pg.url("topics/"), t("所有主题", "All topics"), "btn") + '</div><ol class="listed">'
    for x in sorted(rows, key=lambda a: a["title"].casefold()):
        body += pg.list_item(x)
    body += '</ol><p class="backtop">' + link("#main", t("回到顶部", "Back to top"), "btn") + "</p>"
    titleindex = t("主题与会议", "Topics and venues")
    ld = {
        "@type": "CollectionPage",
        "name": title,
        "url": pg.uid,
        "description": desc,
        "inLanguage": t("zh-CN", "en"),
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(rows),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": i + 1,
                    "url": pg.site + record_path(x),
                    "name": x["title"],
                }
                for i, x in enumerate(sorted(rows, key=lambda a: a["title"].casefold())[:12])
            ],
        },
    }
    return pg.page(
        title,
        desc,
        body,
        [(titleindex, "topics/"), (title, "")],
        ld=[ld, crumb(m, en, [(titleindex, "topics/"), (title, route)])],
    )


def about(m, rows, en):
    pg = Page(m, en, "about.html")
    t = pg.t
    n = Counter(x["venue"] for x in rows)
    core = sum(x["scope"] == "安全研究" for x in rows)
    cond = sum(x["status"] == "Conditional Accept" for x in rows)
    by = sum(not (x["by"] or x["pa"]) for x in rows)
    title = t("收录说明与来源", "Scope and sources")
    desc = t(
        f'截至 {m["stamp"]}，论文库收录 {len(rows):,} 条记录，覆盖 {len(m["topics"])} 个研究主题。',
        f'As of {m["stamp"]}, this independent index covers {len(rows):,} papers in {len(m["topics"])} research areas.',
    )
    c = m["coverage"]
    sections = [
        (
            t("收录了哪些论文", "What the index covers"),
            [
                t(
                    f'从两个会议的 {c["reviewed"]:,} 条记录中筛选。NeurIPS 2026 的 {c["neurips"]:,} 条记录涵盖主会、评测与数据集、观点论文三个分轨，入选 {n[VENUES[0]]:,} 条。ICLR 2027 的 {c["iclr"]:,} 条录用与条件录用记录中入选 {n[VENUES[1]]:,} 条，其中有 {cond} 条条件录用。',
                    f'We screened {c["reviewed"]:,} venue records. The index includes {n[VENUES[0]]:,} of {c["neurips"]:,} NeurIPS 2026 entries across the main, evaluations and datasets, and position paper tracks, and {n[VENUES[1]]:,} of {c["iclr"]:,} ICLR 2027 acceptances, including {cond} conditional decisions.',
                ),
                t(
                    f"其中 {core:,} 篇直接研究安全问题，另有 {len(rows)-core:,} 篇涉及事实可靠性、社会影响、公平、版权等相邻方向。不收录研讨会、期刊展示、复现和教育专场。每个 OpenReview 编号计一条，海报和口头报告重复展示时只计一次。",
                    f"{core:,} entries focus on safety and {len(rows)-core:,} cover adjacent topics such as factual reliability, social impact, fairness and copyright. Workshops, journal presentations, reproducibility and education sessions are excluded. Each OpenReview ID is counted once, including repeated presentations.",
                ),
            ],
        ),
        (
            t("如何筛选与分类", "Screening and classification"),
            [
                t(
                    "在标题、摘要和可用关键词中，组合检索模型类型、风险与干预方法。除直接出现安全、拒答或隐私的论文，还检索奖励投机、评估意识、激活干预和隐藏行为迁移等机制。复查边界条目，剔除仅有术语重合的研究。这个范围有主观判断，仍可能漏收或误收。",
                    "Screening combines model, risk and intervention terms in titles, abstracts and available keywords. It includes less explicit terms such as reward hacking, evaluation awareness, activation steering and latent behavior transfer. We reviewed borderline results and excluded unrelated uses. The boundaries are editorial and some papers can be missed or misclassified.",
                ),
                t(
                    "按论文主要研究的问题归类，每篇只计入一个主题。还可以按会议、研究范围、模型与场景或版本筛选。原始关键词与主题分类分开显示。",
                    "Each paper counts once under its main research question. Filters cover venue, scope, model and setting, and version availability. Source keywords are shown separately from the editorial categories.",
                ),
            ],
        ),
        (
            t("版本、作者与引用", "Versions and attribution"),
            [
                t(
                    f"作者优先采用会议署名。会议署名未核实时，另标出匹配到的预印本作者。还有 {by} 篇暂未核到名单。匿名记录的引用模板将作者字段留空。条件录用、报告形式、题名和作者都可能调整，引用前请核对会议页。",
                    f"Conference names take precedence. When conference authorship is unverified, preprint authors are separately labeled and omitted from conference citation drafts. {by} entries have no verified list. Confirm authors, titles and conditional decisions with the venue before citing.",
                ),
                t(
                    "预印本按规范化题名、摘要相似度和可用的作者信息匹配。题名有差异时会单列。HTML 指向有公开依据的 arXiv 正文或作者提供的网页全文，PDF 指向原站。原文与署名归各自作者，网站不托管论文全文。",
                    "Preprints are matched by normalized title, abstract similarity and available author information. Title changes are listed. HTML links point to public arXiv or author-hosted full text. PDFs open at their source. Full texts are not hosted here.",
                ),
            ],
        ),
        (
            t("检索与保存", "Using the library"),
            [
                t(
                    "按 / 聚焦搜索框。空格分开的词同时匹配。可输入题名片段、作者、会议编号、OpenReview 或 arXiv 编号，也可以直接粘贴预印本 DOI 和原站论文链接。切换会议会保留筛选，点击清空筛选恢复全部。阅读清单只保存在当前浏览器，可导出筛选后的 CSV 留存。",
                    "Press / to search. Space-separated terms are combined. Try an author, title fragment, venue number, OpenReview ID, arXiv ID, or paste an arXiv DOI or OpenReview link. Filters persist across venues. Reset restores the full index. Saved papers stay in the current browser. Export the filtered results to CSV to keep a copy.",
                )
            ],
        ),
    ]
    body = '<div class="essay">'
    for h, paras in sections:
        body += (
            "<section><h2>" + e(h) + "</h2>" + "".join("<p>" + e(p) + "</p>" for p in paras) + "</section>"
        )
    if HAS_EXCEL:
        body += (
            "<section><h2>"
            + t("下载题录", "Download the catalogue")
            + "</h2><p>"
            + link(
                pg.up + "data/llm-safety-papers.xlsx",
                t("论文目录与主题统计 · Excel", "Catalogue and topics · Excel"),
                "btn",
                attrs="download",
            )
            + " "
            + link(pg.up + "data/library.json", "JSON", "btn", attrs="download")
            + "</p></section>"
        )
    body += "<section><h2>" + t("资料来源", "Source records") + "</h2><ul>"
    for z, u, zh, eg in PROVIDERS:
        body += "<li>" + link(u, e(z), new=True) + " · " + e(t(zh, eg)) + "</li>"
    body += (
        "</ul></section><section><h2>"
        + t("更正与复用", "Corrections and reuse")
        + "</h2><p>"
        + t(
            "代码按 MIT 许可证开放。会议和作者保留论文及各自材料的权利。引用题录请保留对应来源链接。可通过 ",
            "The code uses the MIT license. Papers and original materials remain with the respective authors and venues. Keep source links with records. Submit corrections via ",
        )
        + link(m["gh"] + "/issues", "GitHub Issues", new=True)
        + t(" 提交更正。", ".")
        + "</p></section></div>"
    )
    return pg.page(title, desc, body, ld=[crumb(m, en, [(title, pg.route)])])


def related_papers(x, possibles):
    terms = lambda r: set(re.findall(r"[a-z0-9]{4,}", r["title"].casefold())) - set(
        "from with through large language model models safety their what does that into when towards learned using llms learning".split()
    )
    a = terms(x)

    def score(y):
        return (
            -3 * len(a & terms(y)) - int(x["focus"] == y["focus"]),
            y["code"],
        )

    return sorted((z for z in possibles if z != x), key=score)[:4]


HAS_EXCEL = False


def build():
    global HAS_EXCEL
    HAS_EXCEL = current_export()
    data = json.loads((DOCS / "data/library.json").read_text("utf-8"))
    m = data["meta"]
    rows = data["papers"]
    validate(m, rows)
    topics = defaultdict(list)
    for x in rows:
        topics[x["topic"]].append(x)
    related = {x["code"]: related_papers(x, topics[x["topic"]]) for x in rows}
    pages = []

    def save(en, path, body):
        pages.append(prefix(en) + path)
        write(DOCS / prefix(en) / (path + ("index.html" if not path or path.endswith("/") else "")), body)

    for en in [False, True]:
        save(en, "", index_page(m, rows, en))
        save(en, "about.html", about(m, rows, en))
        save(en, "topics/", browse(m, rows, en))
        for k in CODES:
            save(en, topic_path(m, k), browse(m, topics[k], en, k))
        for v in VENUES:
            save(en, venue_path(v), browse(m, [x for x in rows if x["venue"] == v], en, venue=v))
        for x in rows:
            route = record_path(x)
            save(en, route, Page(m, en, route).article(x, related[x["code"]]))
    assert len(pages) == len(set(pages))
    site = m["root"]
    locs = ["<url><loc>" + e(site + p) + "</loc><lastmod>" + m["stamp"] + "</lastmod></url>" for p in pages]
    write(
        DOCS / "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(locs)
        + "\n</urlset>",
    )
    write(DOCS / "robots.txt", "User-agent: *\nAllow: /\n\nSitemap: " + site + "sitemap.xml")
    mark = asset("mark.svg")
    write(
        DOCS / "404.html",
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>找不到页面 · LLM Safety Papers</title><link rel="stylesheet" href="'
        + site
        + 'assets/site.css"><main class="wrap empty"><div style="margin:auto;width:58px">'
        + mark
        + '</div><h1>找不到这个页面</h1><p>Page not found</p><a class="btn solid" href="'
        + site
        + '">返回论文库 · Browse papers</a></main></html>',
    )
    print(f"{len(rows):,} records, {len(pages):,} indexable pages")


if __name__ == "__main__":
    build()
