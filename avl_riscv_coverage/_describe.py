"""
Descriptions of the coverage, for the report

A report is easier to read when each level, covergroup and coverpoint says what it is for. The
descriptions are not written twice : they are taken from the documentation of the coverage
package, which is already the plan of the coverage and the reference to it.

The documentation of a package (the docstring of its file) is read if it is written in this form::

    Title
    =====

    What the file covers, in a paragraph.

    Coverage
    --------

    ``ISA/M/division/<mnemonic>``
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    What the covergroup is for, in a paragraph.

    :Section: The section of the specification
    :Instructions: div divu rem remu

    .. list-table::

       * - Coverpoint
         - Applies to
         - Bins
         - Purpose
       * - case
         - All
         - normal, divide_by_zero, overflow
         - Each row of the table of division by zero and overflow

A heading can name several covergroups, separated by commas, and ``<...>`` in a name stands for any
one level. The paragraph describes each covergroup the name matches and the level above it, the
Purpose of a row describes the coverpoint, and the title and first paragraph of the file describe the
level of the extension. :any:`describe` gives a description directly, and takes precedence.
"""

import re

from ._semantics import what

DESCRIPTIONS = {}
"""Descriptions given directly : of a level or covergroup by its name, of a coverpoint by (covergroup, coverpoint)"""

_PLANS_ = []
_DEFAULTS_ = {}

_HEADING_ = re.compile(r"``[^`]+``(\s*,\s*``[^`]+``)*")


def describe(path : str, text : str, coverpoint : str | None = None, default : bool = False) -> None:
    """
    Describe a level of the hierarchy, a covergroup or a coverpoint

    :param path: Name of the level or covergroup (ISA/M, ISA/M/division/div)
    :type path: str
    :param text: Description
    :type text: str
    :param coverpoint: Coverpoint of the covergroup, to describe the coverpoint
    :type coverpoint: str | None
    :param default: The description of a level to use only if no documentation describes it
    :type default: bool
    """
    if default:
        _DEFAULTS_[path] = text
    else:
        DESCRIPTIONS[path if coverpoint is None else (path, coverpoint)] = text


def _plain_(text : str) -> str:
    """Text without the markup of the documentation"""
    text = re.sub(r":\w+:`~?([^`]+)`", r"\1", text)
    text = re.sub(r"``([^`]+)``", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    return " ".join(text.split())


def _paragraph_(lines : list[str], i : int) -> tuple[str, int]:
    """The paragraph starting at or after a line : its text, and the line after it"""
    while i < len(lines) and not lines[i].strip():
        i += 1
    start = i
    while i < len(lines) and lines[i].strip() and not lines[i].startswith((":", "..")):
        i += 1
    return _plain_(" ".join(lines[start:i])), i


def document(doc : str | None) -> None:
    """
    Read the documentation of a coverage package for its descriptions. Documentation which is not in
    the form above describes nothing, and is ignored.

    The tool does this for every package file it loads.

    :param doc: Docstring of the file
    :type doc: str | None
    """
    if not doc:
        return

    lines = doc.strip("\n").splitlines()
    if len(lines) < 2 or not lines[1].startswith("==="):
        return

    plan = {"title": _plain_(lines[0]), "intent": _paragraph_(lines, 2)[0], "groups": []}

    i = 2
    while i < len(lines) - 1:
        if not (_HEADING_.fullmatch(lines[i].strip()) and lines[i + 1].startswith("~~~")):
            i += 1
            continue

        group = {"patterns": re.findall(r"``([^`]+)``", lines[i]), "fields": {}, "rows": []}
        group["about"], i = _paragraph_(lines, i + 2)

        # Fields and the table, up to the next heading
        cells = None
        while i < len(lines) and not (i + 1 < len(lines) and _HEADING_.fullmatch(lines[i].strip()) and lines[i + 1].startswith("~~~")):
            line = lines[i]
            field = re.match(r":(\w+):\s*(.*)", line)
            if field:
                value = [field.group(2)]
                while i + 1 < len(lines) and lines[i + 1].startswith(" ") and lines[i + 1].strip():
                    i += 1
                    value.append(lines[i])
                group["fields"][field.group(1).lower()] = _plain_(" ".join(value))
            elif re.match(r"\s+\* - ", line):
                cells = [line.split("* - ", 1)[1]]
                group["rows"].append(cells)
            elif cells is not None and re.match(r"\s+- ", line):
                cells.append(line.split("- ", 1)[1])
            elif cells is not None and line.startswith("       ") and line.strip():
                cells[-1] += " " + line.strip()
            elif line.strip() and not line.startswith(" "):
                cells = None
            i += 1

        # The first row is the heading of the table
        group["rows"] = [[_plain_(c) for c in row] for row in group["rows"][1:] if len(row) >= 4]
        plan["groups"].append(group)

    if plan["groups"]:
        _PLANS_.append(plan)


def _match_(pattern : str, path : str, depth : int | None = None) -> bool:
    """Does a name of the documentation, or its first levels, match a name of the coverage"""
    parts = pattern.split("/")
    if depth is not None:
        if len(parts) <= depth:
            return False
        parts = parts[:depth]
    return re.fullmatch("/".join("[^/]+" if p.startswith("<") else re.escape(p) for p in parts), path) is not None


def _coverpoint_(group : dict, mnemonic : str, coverpoint : str) -> str | None:
    """Description of a coverpoint, from the rows of the table which name it"""
    rows = [r for r in group["rows"] if coverpoint in [n.strip() for n in r[0].split(",")]]

    # Several rows : the one for this instruction
    if len(rows) > 1:
        named = [r for r in rows if {mnemonic, mnemonic.split(".")[0]} & set(re.split(r"[\s,;()]+", r[1]))]
        rows = named or rows

    if not rows:
        return None
    if len(rows) == 1:
        return rows[0][3]
    return " ".join(f"{r[1]} : {r[3]}." for r in rows)


def _sentence_(text : str) -> str:
    """
    A description, ended as a sentence

    :param text: Description
    :return: Description, with a full stop if it has no ending
    """
    text = text.strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def descriptions(groups : dict[str, list[str]]) -> dict:
    """
    Descriptions of coverage : of every covergroup, each of its coverpoints and each level above it

    :param groups: Coverpoints of each covergroup, by its name
    :type groups: dict[str, list[str]]
    :return: {"levels": {name: description}, "points": {covergroup: {coverpoint: description}}}
    :rtype: dict
    """
    levels, points = {}, {}

    for path, coverpoints in groups.items():
        found = next(((plan, g) for plan in _PLANS_ for g in plan["groups"] if any(_match_(p, path) for p in g["patterns"])), None)
        group = found[1] if found else None

        # The covergroup
        text = DESCRIPTIONS.get(path, None)
        if text:
            levels[path] = text
        elif group:
            # One covergroup for each instruction : first what the instruction does, as the rest is the same for them all
            pattern = next(p for p in group["patterns"] if _match_(p, path))
            leaf = path.rsplit("/", 1)[-1]
            section = group["fields"].get("section", None)
            lead = ""
            if pattern.rsplit("/", 1)[-1].startswith("<"):
                lead = _sentence_(what(leaf)) + " " if what(leaf) else f"{leaf} : "
            levels[path] = lead + _sentence_(group["about"]) + (f" Specification : {section}." if section else "")

        # Its coverpoints
        for coverpoint in coverpoints:
            text = DESCRIPTIONS.get((path, coverpoint), _coverpoint_(group, path.rsplit("/", 1)[-1], coverpoint) if group else None)
            if text:
                points.setdefault(path, {})[coverpoint] = _sentence_(text)

        # The levels above it
        parts = path.split("/")
        for depth in range(1, len(parts)):
            level = "/".join(parts[:depth])
            if level in levels:
                continue
            if level in DESCRIPTIONS:
                levels[level] = DESCRIPTIONS[level]
                continue

            for plan in _PLANS_:
                for g in plan["groups"]:
                    for pattern in g["patterns"]:
                        if level in levels or not _match_(pattern, level, depth):
                            continue
                        names = pattern.split("/")
                        if depth >= 3 and depth == len(names) - 1:
                            # The level of a section : what its covergroups are for
                            levels[level] = g["about"]
                        elif depth == 2 and not names[1].startswith("<"):
                            # The level of an extension, which the file names : what the file covers
                            levels[level] = f"{plan['title']}. {plan['intent']}"

            if level not in levels and level in _DEFAULTS_:
                levels[level] = _DEFAULTS_[level]

    return {"levels": levels, "points": points}


__all__ = [
    "DESCRIPTIONS",
    "describe",
    "document",
    "descriptions",
]
