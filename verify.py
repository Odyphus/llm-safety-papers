"""Check the published data, article metadata and HTML link graph, without external requests."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from xml.etree import ElementTree
import json
import re
import struct
from build import DOCS, CODES, VENUES, record_path, validate, current_export, topic_path, venue_path


class PageAudit(HTMLParser):
    def __init__(self, src):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.assets = []
        self.metadata = {}
        self.authors = []
        self.hreflang = {}
        self.canonical = []
        self.h1 = []
        self.title = []
        self.active = None
        self.graph = []
        self.jsonld = ""
        self.inld = False
        self.ids = set()
        self.lang = ""
        self.feed(src)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            assert a["id"] not in self.ids, ("repeated element id", a["id"])
            self.ids.add(a["id"])
        if tag == "html":
            self.lang = a["lang"]
        if tag == "meta":
            name = a.get("name", a.get("property"))
            if name == "citation_author":
                self.authors.append(a["content"])
            elif name:
                self.metadata[name] = a["content"]
        if tag == "link":
            if a["rel"] == "canonical":
                self.canonical.append(a["href"])
            if a["rel"] == "alternate" and "hreflang" in a:
                self.hreflang[a["hreflang"]] = a["href"]
            if a["rel"] in ("stylesheet", "icon", "preload"):
                self.assets.append(a["href"])
        if tag == "a":
            assert a.get("href")
            if a.get("target") == "_blank":
                assert "noopener" in a.get("rel", "") or "noreferrer" in a.get("rel", "")
            self.links.append(a["href"])
        if tag in ("img", "script") and "src" in a:
            self.assets.append(a["src"])
        if tag in ("title", "h1"):
            self.active = getattr(self, tag)
            self.active.append("")
        if tag == "script" and a.get("type") == "application/ld+json":
            self.inld = True
            self.jsonld = ""

    def handle_endtag(self, tag):
        if tag in ("title", "h1"):
            self.active = None
        if tag == "script" and self.inld:
            self.graph += json.loads(self.jsonld)["@graph"]
            self.inld = False

    def handle_data(self, data):
        if self.active is not None:
            self.active[-1] += data
        if self.inld:
            self.jsonld += data


def local_path(url, site):
    assert url.startswith(site)
    return unquote(url[len(site) :].partition("#")[0].partition("?")[0])


def canonical(rel):
    return rel.removesuffix("index.html") if rel == "index.html" or rel.endswith("/index.html") else rel


def run():
    data = json.loads((DOCS / "data/library.json").read_text("utf8"))
    m = data["meta"]
    papers = data["papers"]
    site = m["root"]
    validate(m, papers)
    if (DOCS / "data/llm-safety-papers.xlsx").exists():
        assert (
            current_export()
        ), "Spreadsheet snapshot is stale. Replace it with a matching export or remove the old file."
    assert len(papers) == m["total"] and site.startswith("https://") and site.endswith("/")
    assert all(r["code"].isupper() and r["title"].strip() for r in papers)
    assert all(isinstance(x, str) for row in papers for k in ("pa", "by", "keywords") for x in row[k])
    assert all(
        row["status"]
        in (
            ("Accept", "Conditional Accept")
            if row["venue"].startswith("I")
            else ("Oral", "Spotlight", "Poster")
        )
        for row in papers
    )
    assert not any(
        p.suffix.lower() in (".pdf", ".xlsx", ".xls", ".zip", ".rar", ".doc", ".docx", ".jsonl")
        for p in DOCS.rglob("*")
        if p != DOCS / "data/llm-safety-papers.xlsx"
    )
    for language in ["en", "zh"]:
        img = (DOCS / "assets" / ("cover-" + language + ".png")).read_bytes()
        assert img.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", img[16:24]) == (1200, 630)
    assert "Sitemap: " + site + "sitemap.xml" in (DOCS / "robots.txt").read_text("utf8")
    locs = [x.text for x in ElementTree.parse(DOCS / "sitemap.xml").findall(".//{*}loc")]
    assert len(locs) == len(set(locs)) == 2 * (len(papers) + len(CODES) + len(VENUES) + 3)
    paths = set(local_path(url, site) for url in locs)
    files = {p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*") if p.is_file()}
    html = {canonical(p) for p in files if p.endswith(".html") and p != "404.html"}
    assert html == paths, (html - paths, paths - html)
    records = {record_path(r): r for r in papers}
    graph = {}
    tot = Counter()
    descs = Counter()
    for path in sorted(paths):
        rel = path + ("index.html" if not path or path.endswith("/") else "")
        text = (DOCS / rel).read_text("utf8")
        p = PageAudit(text)
        if path == "" and (DOCS / "data/llm-safety-papers.xlsx").exists():
            assert "data/llm-safety-papers.xlsx" in p.links
        url = site + path
        en = path.startswith("en/")
        original = path.removeprefix("en/")
        lang = "en" if en else "zh-CN"
        md = p.metadata
        assert p.canonical == [url] and p.lang == lang, path
        assert p.hreflang == {
            "zh-Hans": site + original,
            "en": site + "en/" + original,
            "x-default": site + original,
        }, path
        assert len(p.title) == len(p.h1) == 1 and p.title[0] and p.h1[0], path
        assert (
            md["og:title"] == p.title[0]
            and md["description"] == md["og:description"]
            and md["og:url"] == url
        ), path
        assert md["og:image"] == site + "assets/cover-" + ("en" if en else "zh") + ".png"
        assert "noindex" not in md["robots"] and "index" in md["robots"] and p.graph, path
        descs[md["description"]] += 1
        graph[path] = set()
        for href in p.links + p.assets:
            dest = urljoin(url, href)
            target = urlsplit(dest)
            assert target.scheme == "https" and target.netloc, (path, href)
            if not dest.startswith(site):
                assert target.netloc != urlsplit(site).netloc, (path, href)
                tot["external links"] += 1
                continue
            rel2 = local_path(dest, site)
            if rel2 in files and not rel2.endswith(".html"):
                tot["asset links"] += 1
                continue
            dest_path = canonical(rel2)
            assert dest_path in paths, (path, href, dest_path)
            graph[path].add(dest_path)
            if href in ("#main", "#list"):
                assert href[1:] in p.ids, (path, href)
            tot["internal links"] += 1
        if original.startswith(("venues/", "topics/")) and original != "topics/":
            expected = {
                record_path(r)
                for r in papers
                if original in (topic_path(m, r["topic"]), venue_path(r["venue"]))
            }
            actual = {p.removeprefix("en/") for p in graph[path] if p.removeprefix("en/") in records}
            assert expected and expected == actual, (path, expected - actual, actual - expected)
        if original not in records:
            continue
        r = records[original]
        assert md.get("citation_title") == p.h1[0] == r["title"] and p.authors == r["by"], path
        assert md["citation_pdf_url"] == r["paper"] and md["citation_abstract_html_url"] == r["forum"]
        assert (r["status"] == "Conditional Accept") == ("citation_conference_title" not in md)
        assert "citation_doi" not in md
        (article,) = [obj for obj in p.graph if obj["@type"] == "ScholarlyArticle"]
        assert (
            article["headline"] == r["title"]
            and article["url"] == url
            and article["identifier"]["value"] == r["id"]
        ), path
        assert [a["name"] for a in article.get("author", [])] == r["by"], path
        assert any(obj["@type"] == "BreadcrumbList" for obj in p.graph)
        for dest in [
            r["record"],
            r["forum"],
            r["paper"],
            r["html"],
            "https://doi.org/" + r["doi"] if r["doi"] else "",
        ]:
            if dest:
                assert dest in p.links, (path, dest)
        tot["article pages"] += 1
    seen = set()
    todo = [""]
    while todo:
        path = todo.pop()
        if path not in seen:
            seen.add(path)
            todo.extend(graph[path] - seen)
    assert paths == seen, ("not reachable from homepage", paths - seen)
    assert max(descs.values()) == 1, descs.most_common(3)
    print(f"{len(papers):,} papers, {len(seen):,} discoverable pages, {len(descs):,} descriptions")
    print(dict(tot))
    print("All checks passed. External URLs were compared with the catalogue, not requested.")


if __name__ == "__main__":
    run()
