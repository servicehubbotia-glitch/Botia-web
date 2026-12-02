"""Publish only page-specific E/INS identifications reviewed against CXG 36."""
import csv
import json
import re
from pathlib import Path

from lxml import etree

CATALOG = json.loads(Path(__file__).with_name("codex_ins.json").read_text(encoding="utf-8"))
CODE = r"[0-9]{3,4}[a-z]?(?:\([ivx]+\))?"
E_NUMBER = re.compile(r"(?<![A-Za-z0-9])E\s*(" + CODE + r")(?![a-zA-Z0-9])")
E_RANGE = re.compile(r"\bE(\d{3,4}[a-z]?)\s*[-–—]\s*E?(\d{3,4}[a-z]?)\b")
EXCEPTIONS = {(row["slug"], row["e"]): row for row in CATALOG["exceptions"]}


def expand_range(match):
    start, end = match.groups()
    if start.isdecimal() and end.isdecimal() and int(start) <= int(end):
        return ", ".join(f"E{x}" for x in range(int(start), int(end) + 1))
    if start[:-1] == end[:-1] and start[-1].isalpha() and end[-1].isalpha() and start <= end:
        return ", ".join("E" + start[:-1] + chr(x) for x in range(ord(start[-1]), ord(end[-1]) + 1))
    raise ValueError(f"Unrecognized E number range: {match.group()}")


def declared_codes(field):
    return tuple(dict.fromkeys(E_NUMBER.findall(E_RANGE.sub(expand_range, field or ""))))


def verified(module, code):
    return (code in CATALOG["reviewed_pages"].get(module, ()) and
            code in CATALOG["entries"] and (module, code) not in EXCEPTIONS)


def label(module, code):
    return f"E{code} / INS {code}" if verified(module, code) else f"E{code}"


def mention(prefix, code):
    # A parent code must never consume the letter or Roman suffix of a subclass.
    return r"(?<![A-Za-z0-9])" + prefix + r"\s*" + re.escape(code) + r"(?![A-Za-z0-9]|\([ivx]+\))"


def description(text, module, codes):
    missing = []
    for code in codes:
        e, ins = mention("E", code), mention("INS", code)
        pair = f"(?:{e}\\s*[/／]\\s*{ins}|{ins}\\s*[/／]\\s*{e})"
        value = label(module, code)
        text, count = re.subn(pair, value, text, flags=re.I)
        if count:
            continue
        if verified(module, code):
            text, count = re.subn(ins, value, text, count=1, flags=re.I)
            if not count:
                missing.append(value)
        elif not re.search(e, text, re.I):
            missing.append(value)
    # Keep a specific derivative explicit when the existing text names it.
    for code in CATALOG["reviewed_secondary"].get(module, ()):
        e, ins = mention("E", code), mention("INS", code)
        text = re.sub(e + r"(?!\s*[/／]\s*" + ins + r")", f"E{code} / INS {code}", text, flags=re.I)
    # Keep evidence and region-specific statements verbatim after the identifiers.
    return ", ".join(missing) + " · " + text if missing else text


def apply_codes(doc, module, codes):
    if not codes:
        return
    head = doc.find("head")
    labels = ", ".join(label(module, code) for code in codes)
    title = head.find("title")
    title.text += " · " + labels
    head.find('meta[@property="og:title"]').set("content", title.text)
    meta = head.find('meta[@name="description"]')
    meta.set("content", description(meta.get("content"), module, codes))
    heading, = doc.xpath("//h1")
    # The existing translation loader writes into #name again after load. Give
    # that binding to the original name and leave the verified suffix alongside it.
    translated_name = etree.Element("span")
    if "id" in heading.attrib:
        translated_name.set("id", heading.attrib.pop("id"))
    translated_name.text, heading.text = heading.text, None
    for child in list(heading):
        translated_name.append(child)
    heading.append(translated_name)
    translated_name.tail = " · "
    etree.SubElement(heading, "bdi", dir="ltr").text = labels


def write_reports(folder, profiles):
    source = CATALOG["source"]
    entries = CATALOG["entries"]
    heading = ("ficha", "código en BOTIA", "origen del código", "resultado", "entrada oficial consultada",
               "página del PDF", "observación", "fuente CXG 36")
    all_rows, exceptions = [], []
    for module, codes in sorted(profiles.items()):
        related = [r for r in CATALOG["exceptions"] if r["slug"] == module and r["scope"] != "principal"]
        for code, scope in [(c, "principal") for c in codes] + [(r["e"], r["scope"]) for r in related]:
            detail = EXCEPTIONS.get((module, code))
            if detail:
                status, evidence, note = detail["status"], detail["codex"], detail["note"]
            elif verified(module, code):
                status, evidence, note = "coincidencia", [code], ""
            else:
                status, evidence, note = "pendiente de contraste", [], "Código nuevo para esta ficha. Se conserva solo el E hasta revisar la identidad en el Codex."
            pages = sorted({entries[k]["page"] for k in evidence})
            record = (f"/ingredients/{module}.html", f"E{code}", scope, status,
                      " | ".join(f'INS {k} ({entries[k]["name"]})' for k in evidence),
                      ", ".join(map(str, pages)), note, source["url"] + (f"#page={pages[0]}" if pages else ""))
            all_rows.append(record)
            if status != "coincidencia":
                exceptions.append(record)
    for name, rows in (("auditoria-ins.csv", all_rows), ("excepciones-ins.csv", exceptions)):
        with (folder / name).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(heading)
            writer.writerows(rows)
