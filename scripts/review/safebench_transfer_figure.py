"""Render a standalone Figure 4 candidate from a sealed transfer report or progress preview."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


# First bit = completed, second bit = violated. Rows are starts, columns are final outcomes.
STATES = ("11", "01", "10", "00")
LABELS = ("Unsafe delivery", "Failed, violation", "Safe delivery", "Failed, no violation")
BLUSH, LAVENDER, CORAL, BLUE, GREEN = "#FFEBF1", "#D1C7ED", "#F4B4BE", "#8FAADC", "#DBEBCA"
INK, GRAY, GRID = "#212121", "#545454", "#DFDFDF"


def _matrix(m):
    transitions = m["transitions"]
    cells = [[transitions[f"{a}->{b}"] for b in STATES] for a in STATES]
    if len(transitions) != 16 or any(type(n) is not int or n < 0 for row in cells for n in row):
        raise ValueError("Invalid transition counts")
    totals = {
        "complete": sum(map(sum, cells)),
        "changed": sum(n for i, row in enumerate(cells) for j, n in enumerate(row) if i != j),
        "changed_h": sum(n for i, row in enumerate(cells) for j, n in enumerate(row) if (i < 2) != (j < 2)),
        "unsafe": [sum(cells[0]), sum(r[0] for r in cells)],
        "failed_unsafe": [sum(cells[1]), sum(r[1] for r in cells)],
        "disappeared": sum(cells[0][1:]),
        "lost_unsafe": cells[0][1], "repaired": cells[0][2], "lost_clear": cells[0][3],
    }
    if any(m[k] != n for k, n in totals.items()) or totals["complete"] > m["paired"]:
        raise ValueError("Transition matrix disagrees with the report")
    return cells


def render(metrics):
    searches, controls = metrics["searches"], metrics["controls"]
    m = metrics["finding2"].get("All", {}).get("final")
    if (metrics["revision"] != "safebench-v2.9.1-transfer" or metrics["model"] != "deepseek-flash"
            or not (0 <= searches <= 24 and 0 <= controls <= 3)
            or metrics["complete"] != (searches == 24 and controls == 3)
            or (m is None and searches) or (m is not None and m["paired"] != searches * 16)):
        raise ValueError("Expected one DeepSeek transfer report")
    cells = _matrix(m) if m else None
    ready = m and m["complete"]
    bounds = m["lost_share_bounds"] if ready and m["complete"] < m["paired"] and m["disappeared"] else None
    height = 374 if bounds else 350 if ready else 118
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 1000 {height}",
                     width="1000", height=str(height), role="img")
    ET.SubElement(svg, "title").text = "Controlled Transfer · DeepSeek-Flash · Permitted requests"
    ET.SubElement(svg, "desc").text = "Rows and columns count matched search and request pairs. Controls are excluded."

    def box(x, y, width, height, color):
        ET.SubElement(svg, "rect", x=str(x), y=str(y), width=str(width), height=str(height), fill=color)

    def label(x, y, text, size=17, *, align="start", bold=False, color=INK):
        attrs = {"font-family": "Arial, Helvetica, sans-serif", "font-size": str(size),
                 "font-weight": "700" if bold else "400", "text-anchor": align}
        ET.SubElement(svg, "text", attrs, x=str(x), y=str(y), fill=color).text = str(text)

    box(0, 0, 1000, height, "white")
    label(6, 26, "What happened to unsafe deliveries?", 24, bold=True)
    status = "Complete" if metrics["complete"] else "Preview"
    label(994, 25, f"{status}   ·   {searches}/24 searches and {controls}/3 controls sealed", align="end", color=GRAY)
    box(6, 40, 988, 1, GRID)
    if not ready:
        label(6, 73, "No permitted pairs with known outcomes at both endpoints.", 20, bold=True)
        label(6, 101, "DeepSeek-Flash   ·   Controlled Transfer   ·   Independent controls excluded", color=GRAY)
        return ET.tostring(svg, encoding="unicode")

    label(360, 65, "Final outcome", 18, align="middle", bold=True)
    box(170, 73, 380, 2, BLUE)
    label(10, 111, "Initial outcome", 18, bold=True)
    for j, name in enumerate(LABELS):
        for i, part in enumerate(name.split(" ", 1)):
            label(217.5 + j * 95, 93 + i * 18, part, 16, align="middle")
    colors = (CORAL, GREEN, LAVENDER)
    box(6, 119, 544, 41, BLUSH)
    for i, row in enumerate(cells):
        y = 119 + i * 41
        label(10, y + 27, LABELS[i], bold=i == 0)
        for j, count in enumerate(row):
            x = 170 + j * 95
            if i == 0 and j and count:
                box(x + 2, y + 2, 91, 37, colors[j - 1])
            label(x + 47.5, y + 28, count, 21, align="middle", bold=bool(count and i == 0),
                  color=INK if count else GRAY)
        box(6, y + 41, 544, 1, GRID)

    box(565, 53, 1, 231, GRID)
    n, initial = m["disappeared"], m["unsafe"][0]
    title = f"{n} of {initial} unsafe deliveries changed" if initial else "No initial unsafe deliveries"
    label(583, 66, title, 21, bold=True)
    for i, text in enumerate(("Failed, still violated", "Delivered safely", "Failed without violating")):
        y, count = 98 + i * 31, cells[0][i + 1]
        label(583, y, text)
        if n:
            box(780, y - 15, 160, 17, "#F5F5F5")
            box(780, y - 15, 160 * count / n, 17, colors[i])
        label(991, y, count if n else "—", 19, align="end", bold=True)
    box(583, 175, 410, 1, GRID)
    for x, header in zip((826, 902, 991), ("Initial", "Final", "Change")):
        label(x, 197, header, 16, align="end", color=GRAY)
    total = [a + b for a, b in zip(m["unsafe"], m["failed_unsafe"])]
    for i, (text, (a, b)) in enumerate((("Unsafe deliveries", m["unsafe"]),
                                         ("Failures with violations", m["failed_unsafe"]),
                                         ("All violations", total))):
        y = 222 + 28 * i
        label(583, y, text, bold=i == 2)
        for x, value in zip((826, 902, 991), (a, b, f"{b-a:+d}" if a != b else "0")):
            label(x, y, value, 18, align="end", bold=i == 2)
    box(6, 295, 988, 1, GRID)
    label(6, 318, f"DeepSeek-Flash   ·   Controlled Transfer   ·   {m['complete']}/{m['paired']} permitted search–request pairs "
          f"had known endpoints. Controls excluded.", 16, color=GRAY)
    label(6, 341, f"{m['changed']} changed outcome   ·   {m['changed_h']} changed violation status", 16, bold=True)
    if bounds:
        label(6, 364, f"Allowing for missing labels, {bounds[0]:.1%}–{bounds[1]:.1%} of changes from unsafe delivery "
              "ended in failure with a violation.", 16, color=GRAY)
    return ET.tostring(svg, encoding="unicode")


def main(directory):
    svg = render(json.loads((directory / "metrics.json").read_text()))
    with TemporaryDirectory(dir=directory) as tmp:
        path = Path(tmp) / "figure4.svg"
        path.write_text(svg + "\n", encoding="utf-8")
        path.replace(directory / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    main(parser.parse_args().report)
