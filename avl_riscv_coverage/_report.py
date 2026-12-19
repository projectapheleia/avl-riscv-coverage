"""
Hierarchical coverage report

The name of a covergroup is its place in the hierarchy of the coverage, levels separated by /
(``ISA/M/division/div``). The report of avl-core (avl-coverage-analysis) lists covergroups one after
another. This one shows them as the tree their names describe, with the coverage of every level :
that of all the bins beneath it.

It carries the Apheleia logo and colours of the avl-core reports, and reads the coverage.json avl-core writes, which
is not changed - avl-coverage-analysis can still be
used on the same files, to rank tests for example.

The bins excluded from a coverage.json (:any:`_exclusions`), in the coverage.excluded beside it, and those
excluded by the exclusion files given to the report, are not counted : each covergroup lists them apart,
with the reason each is excluded and its hits.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from ._exclusions import Exclusion, exclude, read_excluded, read_exclusions, warnings

SEPARATOR = "/"
DESCRIPTIONS_SUFFIX = ".descriptions"


def _logo_() -> str:
    """
    The Apheleia logo, as the reports of avl-core show it

    :return: html of the logo, empty if this version of avl-core does not provide it
    """
    try:
        from avl.tools.coverage_analysis import logo
    except Exception:
        return ""
    return logo if isinstance(logo, str) else ""


def read_coverage(files : list[tuple[str, str]], exclusions : list[Exclusion] | None = None) -> dict:
    """
    Read coverage.json files into the data of a report

    :param files: (label, path) of each file - a test
    :type files: list[tuple[str, str]]
    :param exclusions: Bins to leave out (:any:`read_exclusions`), with those of the coverage.excluded beside each file
    :return: Tests, for each covergroup its coverpoints and the count of each bin in each test, and the bins excluded
    :rtype: dict
    """
    groups, excluded = {}, {}

    for i, (_, path) in enumerate(files):
        with open(path) as f:
            rows, out = exclude(json.load(f), exclusions or [])

        for row in rows:
            points = groups.setdefault(str(row["covergroup"]), {})
            bins = points.setdefault(str(row["name"]), {})
            at_least, counts = bins.setdefault(str(row["bin"]), (int(row.get("at_least", 1) or 1), [0] * len(files)))
            counts[i] += int(row.get("count", 0) or 0)

        for row in read_excluded(path) + out:
            group = str(row["covergroup"])
            groups.setdefault(group, {})
            reason, counts = excluded.setdefault(group, {}).setdefault((str(row["name"]), str(row["bin"])), (str(row.get("reason", "")), [0] * len(files)))
            counts[i] += int(row.get("count", 0) or 0)

    # A bin excluded from one test is excluded from all : its hits in the others are listed with it
    for group, bins in excluded.items():
        for (point, b), (_, counts) in bins.items():
            kept = groups[group].get(point, {}).pop(b, None)
            if kept is not None:
                counts[:] = [x + y for x, y in zip(counts, kept[1], strict=True)]
        groups[group] = {point: kept for point, kept in groups[group].items() if kept}

    return {
        "tests": [label for label, _ in files],
        "groups": [
            {"p": path, "c": [{"n": name, "b": [[b, at_least, counts] for b, (at_least, counts) in bins.items()]} for name, bins in points.items()],
             "x": [[point, b, reason, counts] for (point, b), (reason, counts) in excluded.get(path, {}).items()]}
            for path, points in groups.items()
        ],
    }


def read_descriptions(files : list[tuple[str, str]]) -> dict:
    """
    Read the descriptions written beside coverage.json files : <name>.descriptions beside <name>.json

    A file with no descriptions beside it is not an error : its coverage is reported without them.

    :param files: (label, path) of each coverage.json
    :type files: list[tuple[str, str]]
    :return: Description of each level and covergroup ("levels"), and of each coverpoint of each covergroup ("points")
    :rtype: dict
    """
    about = {"levels": {}, "points": {}}

    for _, path in files:
        sidecar = Path(path).with_suffix(DESCRIPTIONS_SUFFIX)
        if not sidecar.is_file():
            continue
        with open(sidecar) as f:
            found = json.load(f)
        about["levels"].update(found.get("levels", {}))
        for group, points in found.get("points", {}).items():
            about["points"].setdefault(group, {}).update(points)

    return about


def summary(data : dict) -> tuple[int, int]:
    """
    Bins covered by all the tests of a report together

    :param data: Data of the report (:any:`read_coverage`)
    :return: (covered, total)
    """
    bins = [b for g in data["groups"] for c in g["c"] for b in c["b"]]
    return sum(1 for _, at_least, counts in bins if sum(counts) >= at_least), len(bins)


def write_report(files : list[tuple[str, str]], output : str, title : str = "Coverage", exclusions : list[Exclusion] | None = None) -> str:
    """
    Write the report of one or more coverage.json files : a single html file, with no other files needed

    With more than one file the report shows the coverage of all of them merged, and of each alone.

    :param files: (label, path) of each coverage.json
    :type files: list[tuple[str, str]]
    :param output: Directory to write index.html to
    :type output: str
    :param title: Title of the report
    :type title: str
    :param exclusions: Bins to leave out (:any:`read_exclusions`), with those of the coverage.excluded beside each file
    :return: Path of the report
    :rtype: str
    """
    data = read_coverage(files, exclusions)
    data["about"] = read_descriptions(files)
    data["title"] = title
    data["separator"] = SEPARATOR

    os.makedirs(output, exist_ok=True)
    path = os.path.join(output, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(_TEMPLATE_.replace("__LOGO__", _logo_()).replace("__TITLE__", title.replace("<", "&lt;")).replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/")))
    return path


def main() -> None:
    """Command line : avl-riscv-coverage-report"""
    parser = argparse.ArgumentParser(
        description="Hierarchical html report of avl coverage.json files. Several files are reported merged, and each alone.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("coverage", nargs="+", help="coverage.json files, or directories of them (every *.json in the directory)")
    parser.add_argument("--output", default="html", help="Output directory for the report")
    parser.add_argument("--title", default="Coverage", help="Title of the report")
    parser.add_argument("--exclude", nargs="*", action="extend", default=[], help="Exclusion files : bins left out of the coverage, with those of the coverage.excluded "
                        "beside each file. A file provided is given by its name : spike, qemu, rvfi or rvfi_no_csrs")
    args = parser.parse_args()

    try:
        exclusions = read_exclusions(args.exclude)
    except (OSError, ValueError) as e:
        print(f"ERROR : {e}", file=sys.stderr)
        sys.exit(1)

    paths = []
    for p in map(Path, args.coverage):
        found = sorted(p.glob("*.json")) if p.is_dir() else [p]
        if not found or not all(f.is_file() for f in found):
            print(f"ERROR : no coverage found : {p}", file=sys.stderr)
            sys.exit(1)
        paths.extend(found)

    # A file is named after itself, unless they are all coverage.json : then after its directory
    labels = [p.stem for p in paths]
    if len(set(labels)) != len(labels):
        labels = [p.parent.name or p.stem for p in paths]

    try:
        report = write_report([(label, str(p)) for label, p in zip(labels, paths, strict=True)], args.output, args.title, exclusions)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"ERROR : failed to write the report : {e}", file=sys.stderr)
        sys.exit(1)

    for w in warnings(exclusions):
        print(f"WARNING : {w}")
    print(f"Report written to {report}")


_TEMPLATE_ = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root {
  /* Apheleia : the colours of the avl-core reports */
  --navy: #0b2c52; --blue: #4a82c4; --blue-bright: #5b93d8; --blue-light: #cfe3ff; --blue-pale: #eef4fc;
  --page: #eef1f5; --surface: #ffffff; --line: #dde3ea; --text: #26313d; --muted: #5d6875;
  --hover: #eef4fc; --focus: #5b93d8; --track: #e3e8ee;
  --hits: #4a82c4; --good: #2e8b57; --warning: #c98a1f; --critical: #c0392b;
}
* { box-sizing: border-box; }
html, body { height: 100%; margin: 0; }
body { font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; background: var(--page); color: var(--text); display: flex; flex-direction: column; }
header { display: flex; align-items: center; gap: 1.2rem; min-height: 60px; padding: 0.4rem 1.25rem; background: var(--surface); border-bottom: 1px solid var(--line);
         box-shadow: 0 1px 4px rgba(20, 30, 50, 0.06); flex-wrap: wrap; z-index: 2; }
header .brand { display: flex; align-items: center; gap: 0.75rem; min-width: 0; }
header .brand img { height: 34px; width: auto; display: block; }
header h1 { font-size: 1.05rem; margin: 0; font-weight: 600; color: var(--navy); }
.overall { display: flex; align-items: center; gap: 0.6rem; background: var(--blue-pale); border: 1px solid var(--blue-light); border-radius: 999px;
           padding: 0.3rem 0.9rem 0.3rem 0.3rem; font-size: 0.85rem; color: var(--navy); white-space: nowrap; }
.overall b { background: var(--navy); color: #fff; border-radius: 999px; padding: 0.15rem 0.6rem; font-variant-numeric: tabular-nums; }
header .spacer { flex: 1; }
header label { color: var(--muted); display: flex; align-items: center; gap: 0.4rem; }
select, input[type=search] { font: inherit; color: var(--text); background: var(--surface); border: 1px solid var(--line); border-radius: 4px; padding: 0.3rem 0.5rem; }
main { flex: 1; min-height: 0; display: flex; }
nav { width: 380px; min-width: 240px; max-width: 60vw; resize: horizontal; overflow: auto; background: var(--navy); color: #d9e4f5; }
nav .search { padding: 0.85rem 0.85rem 0.5rem; position: sticky; top: 0; background: var(--navy); z-index: 1; }
nav .search input { width: 100%; border: 1px solid rgba(255, 255, 255, 0.18); background: rgba(255, 255, 255, 0.08); color: #fff; border-radius: 6px; outline: none; }
nav .search input::placeholder { color: rgba(255, 255, 255, 0.5); }
nav .search input:focus { border-color: var(--blue-bright); background: rgba(255, 255, 255, 0.13); }
nav .meter { background: rgba(255, 255, 255, 0.18); }
#tree { padding: 0.3rem 0 1rem; }
.row { display: flex; align-items: center; gap: 0.4rem; padding: 0.17rem 0.7rem 0.17rem 0; cursor: pointer; white-space: nowrap; }
.row:hover { background: rgba(255, 255, 255, 0.08); }
.row.selected { background: var(--blue); color: #fff; font-weight: 600; }
.row:focus-visible, a:focus-visible, tr:focus-visible { outline: 2px solid var(--focus); outline-offset: -2px; }
.caret { width: 1rem; text-align: center; color: rgba(255, 255, 255, 0.6); font-size: 0.65rem; flex: none; user-select: none; }
.name { overflow: hidden; text-overflow: ellipsis; flex: 1; }
.leaf > .name, td.mono, td .mono, h3.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.86rem; }
.row .meter { width: 44px; flex: none; }
.row .pct { font-variant-numeric: tabular-nums; font-size: 0.8rem; flex: none; width: 3.3rem; text-align: right; color: inherit; }
section { flex: 1; min-width: 0; overflow: auto; padding: 1rem 1.5rem 3rem; }
.crumbs { color: var(--muted); margin-bottom: 0.4rem; overflow-wrap: anywhere; }
.crumbs a { color: inherit; text-decoration: underline; cursor: pointer; }
h2 { margin: 0 0 0.7rem; font-size: 1.3rem; overflow-wrap: anywhere; color: var(--navy); }
h3 { margin: 1.6rem 0 0.5rem; font-size: 1rem; display: flex; gap: 0.8rem; align-items: baseline; flex-wrap: wrap; }
h3 small { color: var(--muted); font-weight: 400; font-size: 0.85rem; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
.headline { display: flex; align-items: center; gap: 1rem; margin-bottom: 1.2rem; flex-wrap: wrap; }
.headline .big { font-size: 1.8rem; font-weight: 650; font-variant-numeric: tabular-nums; }
.headline .of { color: var(--muted); }
.headline .meter { flex: 1; max-width: 420px; height: 10px; }

/* Coverage : a meter. The fill is the share covered, its colour the state, which the status column also names */
.meter { height: 8px; background: var(--track); border-radius: 0 4px 4px 0; overflow: hidden; }
.meter > i { display: block; height: 100%; border-radius: 0 4px 4px 0; }
.meter .full { background: var(--good); } .meter .some { background: var(--warning); } .meter .zero { background: var(--critical); }

/* Hits : a bar chart, one hue, from a common baseline, the value at the tip */
.hits { display: flex; align-items: center; gap: 0.5rem; }
.hits > i { display: block; height: 12px; background: var(--hits); border-radius: 0 4px 4px 0; flex: none; }
.hits > span { font-variant-numeric: tabular-nums; }

table { border-collapse: collapse; width: 100%; background: var(--surface); border: 1px solid var(--line); }
th, td { text-align: left; padding: 0.32rem 0.75rem; border-bottom: 1px solid var(--line); vertical-align: middle; }
th { color: var(--navy); font-weight: 600; font-size: 0.8rem; background: var(--blue-pale); position: sticky; top: -1rem; }
tr:last-child td { border-bottom: none; }
tbody tr.link { cursor: pointer; }
tbody tr:hover { background: var(--hover); }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; width: 1%; }
td.chart { width: 30%; min-width: 120px; }
td.status, th.status { white-space: nowrap; width: 1%; }
.state { display: inline-flex; align-items: center; gap: 0.4rem; }
.state > i { width: 9px; height: 9px; border-radius: 50%; flex: none; }
.state .full { background: var(--good); } .state .some { background: var(--warning); } .state .zero { background: var(--critical); }
tr.miss td { color: var(--text); }
tr.miss td.mono { font-weight: 600; }
.empty { color: var(--muted); padding: 1rem 0; }
tr.excluded td { color: var(--muted); }
tr.hit-excluded td { color: var(--warning); font-weight: 600; }
td.reason { white-space: normal; font-size: 0.85rem; }

/* Descriptions : what a level, covergroup or coverpoint is for. In full where it is the subject, one line (the rest on hover) in a table */
p.about { margin: -0.2rem 0 1rem; max-width: 62rem; color: var(--text); }
h3 + p.about { margin: -0.2rem 0 0.6rem; color: var(--muted); }
td .what { display: block; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 0.8rem; font-weight: 400; color: var(--muted);
           overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
td.named { width: 46%; max-width: 0; overflow: hidden; text-overflow: ellipsis; }
[title] { cursor: help; } .row[title], tr.link[title] { cursor: pointer; }
</style>
</head>
<body>
<header>
  <div class="brand">
    __LOGO__
    <h1 id="title"></h1>
  </div>
  <span class="spacer"></span>
  <label id="scope-label">Test <select id="scope"></select></label>
  <label><input type="checkbox" id="holes"> Only what is not covered</label>
  <div class="overall" id="overall"></div>
</header>
<main>
  <nav aria-label="Coverage hierarchy">
    <div class="search"><input type="search" id="filter" placeholder="Filter by name ..." aria-label="Filter the hierarchy"></div>
    <div id="tree" role="tree"></div>
  </nav>
  <section id="detail" aria-live="polite"></section>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
var DATA = JSON.parse(document.getElementById("data").textContent);
var SEP = DATA.separator;
var scope = DATA.tests.length > 1 ? -1 : 0;     // -1 : all the tests merged
var holes = false, filter = "", selected = null;

/* ---- Hierarchy, from the names of the covergroups ---- */
function node(name, path, parent) { return { name: name, path: path, parent: parent, kids: [], byName: {}, group: null, open: false, stats: null, show: true }; }
var root = node(DATA.title, "", null);
root.open = true;
var byPath = { "": root };
DATA.groups.forEach(function (g) {
  var at = root, path = "";
  g.p.split(SEP).forEach(function (part) {
    path = path ? path + SEP + part : part;
    if (!at.byName[part]) { at.byName[part] = node(part, path, at); at.kids.push(at.byName[part]); byPath[path] = at.byName[part]; }
    at = at.byName[part];
  });
  at.group = g;
});
root.kids.forEach(function (k) { k.open = true; });

/* ---- Coverage of a bin, a coverpoint and every level ---- */
function count(bin) { return scope < 0 ? bin[2].reduce(function (a, b) { return a + b; }, 0) : bin[2][scope]; }
function hit(bin) { return count(bin) >= bin[1]; }
function pointStats(p) { var c = 0; p.b.forEach(function (b) { if (hit(b)) c++; }); return { covered: c, total: p.b.length }; }
function compute(n) {
  var s = { covered: 0, total: 0, groups: 0, excluded: 0 };
  if (n.group) {
    s.groups = 1;
    s.excluded = (n.group.x || []).length;
    n.group.c.forEach(function (p) { var ps = pointStats(p); s.covered += ps.covered; s.total += ps.total; });
  }
  n.kids.forEach(function (k) { var ks = compute(k); s.covered += ks.covered; s.total += ks.total; s.groups += ks.groups; s.excluded += ks.excluded; });
  n.stats = s;
  return s;
}
function pct(s) { return s.total ? Math.floor(1000 * s.covered / s.total) / 10 : 100; }
function level(s) { return s.covered >= s.total ? "full" : s.covered === 0 ? "zero" : "some"; }
function pctText(s) { return pct(s).toFixed(1) + "%"; }
function excludedText(s) { return s.excluded ? ", " + s.excluded + " excluded" : ""; }
var STATE = { full: "Covered", some: "Partly covered", zero: "Not covered" };

/* ---- Elements ---- */
function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
/* Descriptions */
var ABOUT = DATA.about || { levels: {}, points: {} };
function about(path) { return ABOUT.levels[path] || ""; }
function aboutPoint(group, point) { return (ABOUT.points[group] || {})[point] || ""; }
function named(tr, mono, name, text) {
  var td = el("td", "named"), b = el("span", mono ? "mono" : "", name);
  td.appendChild(b);
  if (text) { td.appendChild(el("span", "what", text)); tr.title = text; }
  tr.appendChild(td);
}
function meter(s) {
  var m = el("div", "meter"), i = el("i", level(s));
  i.style.width = pct(s) + "%";
  m.appendChild(i);
  m.setAttribute("role", "img");
  m.setAttribute("aria-label", pctText(s) + " covered");
  return m;
}
function state(lv, text) { var s = el("span", "state"); s.appendChild(el("i", lv)); s.appendChild(document.createTextNode(text || STATE[lv])); return s; }
function cell(tr, cls, content) {
  var td = el("td", cls);
  if (typeof content === "string") td.textContent = content; else if (content !== undefined) td.appendChild(content);
  tr.appendChild(td);
  return td;
}
function table(headers) {
  var t = el("table"), head = el("thead"), tr = el("tr");
  headers.forEach(function (h) { var th = el("th", h[1] || "", h[0]); th.scope = "col"; tr.appendChild(th); });
  head.appendChild(tr); t.appendChild(head);
  t.body = el("tbody"); t.appendChild(t.body);
  return t;
}
function link(tr, fn) { tr.className += " link"; tr.tabIndex = 0; tr.addEventListener("click", fn); tr.addEventListener("keydown", function (e) { if (e.key === "Enter") fn(); }); }

/* ---- Tree ---- */
function visible(n) {
  var self = !filter || n.path.toLowerCase().indexOf(filter) !== -1;
  var any = false;
  n.kids.forEach(function (k) { if (visible(k)) any = true; });
  n.show = (self || any || n === root) && !(holes && n !== root && n.stats.covered >= n.stats.total);
  n.match = any && !!filter;
  return n.show;
}

function renderTree() {
  visible(root);
  var tree = document.getElementById("tree");
  tree.textContent = "";
  tree.appendChild(renderNode(root, 0));
}

function renderNode(n, depth) {
  var wrap = el("div");
  var open = n.open || n.match;
  var row = el("div", "row" + (n.kids.length ? "" : " leaf") + (n === selected ? " selected" : ""));
  row.style.paddingLeft = (0.4 + depth * 0.9) + "rem";
  row.tabIndex = 0;
  row.setAttribute("role", "treeitem");
  if (n.kids.length) row.setAttribute("aria-expanded", open ? "true" : "false");
  var caret = el("span", "caret", n.kids.length ? (open ? "▼" : "▶") : "");
  row.appendChild(caret);
  row.appendChild(el("span", "name", n.name));
  row.appendChild(meter(n.stats));
  row.appendChild(el("span", "pct", pctText(n.stats)));
  row.title = (about(n.path) ? about(n.path) + "\n\n" : "") + (n.path || n.name) + " : " + n.stats.covered + " of " + n.stats.total + " bins covered";
  caret.addEventListener("click", function (e) { e.stopPropagation(); n.open = !open; renderTree(); });
  row.addEventListener("click", function () { if (n.kids.length && n === selected) n.open = !open; else if (n.kids.length) n.open = true; select(n); });
  row.addEventListener("keydown", function (e) {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); row.click(); }
    else if (e.key === "ArrowRight" && n.kids.length) { n.open = true; renderTree(); focusRow(n); }
    else if (e.key === "ArrowLeft") { if (n.kids.length && open) { n.open = false; renderTree(); focusRow(n); } else if (n.parent) { select(n.parent); focusRow(n.parent); } }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      var rows = Array.prototype.slice.call(document.querySelectorAll("#tree .row")), i = rows.indexOf(row) + (e.key === "ArrowDown" ? 1 : -1);
      if (rows[i]) rows[i].focus();
    }
  });
  row.dataset.path = n.path;
  wrap.appendChild(row);
  if (n.kids.length && open) {
    var kids = el("div", "kids");
    n.kids.forEach(function (k) { if (k.show) kids.appendChild(renderNode(k, depth + 1)); });
    wrap.appendChild(kids);
  }
  return wrap;
}

function focusRow(n) {
  var rows = document.querySelectorAll("#tree .row");
  for (var i = 0; i < rows.length; i++) if (rows[i].dataset.path === n.path) { rows[i].focus(); return; }
}

function select(n) {
  selected = n;
  for (var p = n.parent; p; p = p.parent) p.open = true;
  if (location.hash.slice(1) !== encodeURIComponent(n.path)) history.replaceState(null, "", "#" + encodeURIComponent(n.path));
  renderTree();
  renderDetail();
  var row = document.querySelector("#tree .row.selected");
  if (row && row.scrollIntoView) row.scrollIntoView({ block: "nearest" });
}

/* ---- Detail ---- */
function renderDetail() {
  var n = selected, d = document.getElementById("detail");
  d.textContent = "";

  var crumbs = el("div", "crumbs"), chain = [];
  for (var p = n; p; p = p.parent) chain.unshift(p);
  chain.forEach(function (c, i) {
    if (i) crumbs.appendChild(document.createTextNode(" " + SEP + " "));
    if (c === n) crumbs.appendChild(document.createTextNode(c.name));
    else {
      var a = el("a", "", c.name);
      a.tabIndex = 0;
      a.addEventListener("click", function () { select(c); });
      a.addEventListener("keydown", function (e) { if (e.key === "Enter") select(c); });
      crumbs.appendChild(a);
    }
  });
  d.appendChild(crumbs);
  d.appendChild(el("h2", "", n.name));
  if (about(n.path)) d.appendChild(el("p", "about", about(n.path)));

  var head = el("div", "headline");
  head.appendChild(el("span", "big", pctText(n.stats)));
  head.appendChild(meter(n.stats));
  var groups = n.kids.length ? ", in " + n.stats.groups + " covergroup" + (n.stats.groups === 1 ? "" : "s") : "";
  head.appendChild(el("span", "of", n.stats.covered + " of " + n.stats.total + " bins covered" + groups + excludedText(n.stats)));
  d.appendChild(head);

  if (n.kids.length) d.appendChild(levelTable(n));
  if (n.group) renderGroup(n, d);
  if (n.group) renderExcluded(n, d);
}

/* The levels beneath a level */
function levelTable(n) {
  var kids = n.kids.filter(function (k) { return !(holes && k.stats.covered >= k.stats.total); });
  if (!kids.length) return el("div", "empty", "Everything beneath this level is covered.");
  var t = table([["Name"], ["Coverage"], ["", "num"], ["Bins covered", "num"], ["Covergroups", "num"], ["Status", "status"]]);
  kids.forEach(function (k) {
    var r = el("tr");
    named(r, !k.kids.length, k.name, about(k.path));
    cell(r, "chart", meter(k.stats));
    cell(r, "num", pctText(k.stats));
    cell(r, "num", k.stats.covered + " / " + k.stats.total);
    cell(r, "num", k.kids.length ? String(k.stats.groups) : "—");
    cell(r, "status", state(level(k.stats)));
    link(r, function () { select(k); });
    t.body.appendChild(r);
  });
  return t;
}

/* A covergroup : its coverpoints, then the bins of each with the hits of each bin as a bar chart */
function renderGroup(n, d) {
  var points = n.group.c.filter(function (p) { var s = pointStats(p); return !(holes && s.covered >= s.total); });
  if (!points.length) { if (n.group.c.length || !(n.group.x || []).length) d.appendChild(el("div", "empty", "Every bin of this covergroup is covered.")); return; }

  var anchors = [];
  var summary = table([["Coverpoint"], ["Coverage"], ["", "num"], ["Bins covered", "num"], ["Status", "status"]]);
  points.forEach(function (p, i) {
    var s = pointStats(p), r = el("tr");
    named(r, true, p.n, aboutPoint(n.path, p.n));
    cell(r, "chart", meter(s));
    cell(r, "num", pctText(s));
    cell(r, "num", s.covered + " / " + s.total);
    cell(r, "status", state(level(s)));
    link(r, function () { if (anchors[i].scrollIntoView) anchors[i].scrollIntoView({ block: "start", behavior: "smooth" }); });
    summary.body.appendChild(r);
  });
  d.appendChild(summary);

  points.forEach(function (p) {
    var s = pointStats(p), most = 1;
    p.b.forEach(function (b) { most = Math.max(most, count(b)); });

    var h = el("h3", "mono", p.n);
    h.appendChild(el("small", "", s.covered + " of " + s.total + " bins covered"));
    anchors.push(h);
    d.appendChild(h);
    if (aboutPoint(n.path, p.n)) d.appendChild(el("p", "about", aboutPoint(n.path, p.n)));

    var goal = p.b.some(function (b) { return b[1] > 1; });
    var t = table([["Bin"], ["Hits"]].concat(goal ? [["Needed", "num"]] : []).concat([["Status", "status"]]));
    p.b.forEach(function (b) {
      var c = count(b), ok = hit(b);
      if (holes && ok) return;
      var r = el("tr", ok ? "" : "miss");
      cell(r, "mono", b[0]);
      var bar = el("div", "hits"), fill = el("i");
      fill.style.width = (c ? Math.max(0.5, 88 * c / most) : 0) + "%";
      if (c) bar.appendChild(fill);
      bar.appendChild(el("span", "", String(c)));
      cell(r, "chart", bar);
      if (goal) cell(r, "num", String(b[1]));
      cell(r, "status", state(ok ? "full" : "zero"));
      r.title = p.n + " : " + b[0] + " : " + c + " hit" + (c === 1 ? "" : "s") + (ok ? "" : ", needs " + b[1]);
      t.body.appendChild(r);
    });
    d.appendChild(t);
  });
}

/* The bins of a covergroup which are excluded : not counted, each with the reason it is excluded. A bin hit is an exclusion to look at again */
function renderExcluded(n, d) {
  var x = n.group.x || [];
  if (!x.length || holes) return;
  var h = el("h3", "", "Excluded");
  h.appendChild(el("small", "", x.length + " bin" + (x.length === 1 ? "" : "s") + ", not counted"));
  d.appendChild(h);
  var t = table([["Coverpoint"], ["Bin"], ["Hits", "num"], ["Reason"]]);
  x.forEach(function (b) {
    var c = scope < 0 ? b[3].reduce(function (a, v) { return a + v; }, 0) : b[3][scope];
    var r = el("tr", c ? "hit-excluded" : "excluded");
    cell(r, "mono", b[0]);
    cell(r, "mono", b[1]);
    cell(r, "num", String(c));
    cell(r, "reason", b[2]);
    r.title = b[0] + " : " + b[1] + (c ? " : excluded, but hit " + c + " time" + (c === 1 ? "" : "s") : " : excluded");
    t.body.appendChild(r);
  });
  d.appendChild(t);
}

/* ---- Controls ---- */
function overall() {
  var o = document.getElementById("overall");
  o.textContent = "";
  o.appendChild(el("b", "", pctText(root.stats)));
  o.appendChild(document.createTextNode(root.stats.covered + " of " + root.stats.total + " bins covered" + excludedText(root.stats)));
}
function refresh() { compute(root); overall(); renderTree(); renderDetail(); }

document.getElementById("title").textContent = DATA.title;
document.title = DATA.title;
var scopeSelect = document.getElementById("scope");
if (DATA.tests.length > 1) scopeSelect.appendChild(new Option("All tests merged (" + DATA.tests.length + ")", "-1"));
DATA.tests.forEach(function (t, i) { scopeSelect.appendChild(new Option(t, String(i))); });
if (DATA.tests.length < 2) document.getElementById("scope-label").style.display = "none";
scopeSelect.addEventListener("change", function () { scope = parseInt(scopeSelect.value, 10); refresh(); });
document.getElementById("holes").addEventListener("change", function (e) { holes = e.target.checked; refresh(); });
document.getElementById("filter").addEventListener("input", function (e) { filter = e.target.value.trim().toLowerCase(); renderTree(); });
window.addEventListener("hashchange", function () { var n = byPath[decodeURIComponent(location.hash.slice(1))]; if (n && n !== selected) select(n); });

compute(root);
overall();
/* Start at the first level with a choice to make */
var start = root;
while (start.kids.length === 1 && !start.group) start = start.kids[0];
select(byPath[decodeURIComponent(location.hash.slice(1))] || start);
</script>
</body>
</html>
"""


__all__ = [
    "read_coverage",
    "summary",
    "write_report",
]


if __name__ == "__main__":
    main()
