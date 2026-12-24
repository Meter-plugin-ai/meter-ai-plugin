#!/usr/bin/env python3
"""Check the actual saved XLSX against its prepared METER export bundle."""
import argparse
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import posixpath
import sys
import xml.etree.ElementTree as ET
import zipfile

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}


class VerificationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def close(actual, expected, message):
    require(actual is not None and abs(Decimal(str(actual)) - Decimal(str(expected))) <= Decimal("0.00001"), message)


def same_json(actual, expected):
    # JavaScript may serialize 0.0 as 0; booleans and strings remain distinct.
    if type(actual) in (int, float) and type(expected) in (int, float):
        left, right = Decimal(str(actual)), Decimal(str(expected))
        return left.is_finite() and right.is_finite() and left == right
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(same_json(actual[k], expected[k]) for k in actual)
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(same_json(a, b) for a, b in zip(actual, expected))
    return actual == expected


def verify(bundle, filename):
    with zipfile.ZipFile(filename) as archive:
        require(archive.testzip() is None, "XLSX ZIP is corrupt")
        names = set(archive.namelist())

        def xml(name):
            return ET.fromstring(archive.read(name))

        def relationships(part):
            parent, name = posixpath.split(part)
            relfile = posixpath.join(parent, "_rels", name + ".rels")
            require(relfile in names, "missing relationships for " + part)
            return {r.attrib["Id"]: posixpath.normpath(r.attrib["Target"].lstrip("/")) if r.attrib["Target"].startswith("/")
                    else posixpath.normpath(posixpath.join(parent, r.attrib["Target"])) for r in xml(relfile)}

        for name in names:
            if name.endswith(".rels"):
                for rel in xml(name):
                    require(rel.attrib.get("TargetMode") != "External", "external relationship in workbook")
        strings = []
        if "xl/sharedStrings.xml" in names:
            strings = ["".join(node.itertext()) for node in xml("xl/sharedStrings.xml")]

        def cells(part):
            result = {}
            for cell in xml(part).findall(".//s:sheetData/s:row/s:c", NS):
                require(cell.attrib.get("t") != "e", "Excel error in " + part + ":" + cell.attrib["r"])
                value = cell.findtext("s:v", default=None, namespaces=NS)
                if cell.attrib.get("t") == "s":
                    value = strings[int(value)]
                elif cell.attrib.get("t") == "inlineStr":
                    value = "".join(cell.find("s:is", NS).itertext())
                formula = cell.findtext("s:f", default=None, namespaces=NS)
                if formula:
                    require("[" not in formula and "]" not in formula, "external or unsupported structured formula")
                result[cell.attrib["r"]] = {"value": value, "formula": formula, "type": cell.attrib.get("t", "n")}
            return result

        book_rels = relationships("xl/workbook.xml")
        sheets = {s.attrib["name"]: book_rels[s.attrib["{%s}id" % NS["r"]]] for s in xml("xl/workbook.xml").findall("s:sheets/s:sheet", NS)}
        expected = ["Карта и итог", "Адресная программа"] + (["Бюджет"] if bundle["budget"] else [])
        require(list(sheets) == expected, "unexpected or missing worksheets")
        rows = bundle["rows"]
        ids = [r["id"] for r in rows]
        require(ids == bundle["summary"]["best"]["surface_ids"], "bundle roster mismatch")
        address = cells(sheets["Адресная программа"])

        def metric(saved, ref, expected):
            cell = saved.get(ref, {})
            require(cell.get("formula") is None, "contacts must be literal at " + ref)
            if expected is None:
                require(cell.get("type") in ("s", "inlineStr", "str") and cell.get("value") == "n.a.",
                        "missing contacts must remain unavailable at " + ref)
            else:
                require(type(expected) in (int, float) and 0 <= expected < 1e15 and cell.get("type") == "n",
                        "contacts must be numeric at " + ref)
                close(cell.get("value"), expected, "projected contacts mismatch at " + ref)

        units = bundle.get("surface_metrics_units")
        for col, key in (("M", "ots"), ("N", "lts")):
            label = (key.upper() + " поверхности: контакты за расчётный период" if units and units != "unverified"
                     else key.upper() + " поверхности: значение Planning, масштаб не подтверждён")
            require(address.get(col + "5", {}).get("value") == label, "per-surface metric label/scale mismatch")
        metric_source = bundle.get("surface_metrics_source_reference")
        evidence = bundle.get("surface_metrics_scale_evidence")
        if metric_source:
            source_label = "OTS/LTS поверхностей: " + metric_source + ("; масштаб: " + evidence if evidence else "")
        else:
            source_label = "OTS/LTS поверхностей: данные не предоставлены"
        source_cell = address.get("A4", {})
        require(source_cell.get("formula") is None and source_cell.get("value") in (source_label, "'" + source_label),
                "surface metrics provenance mismatch")
        stored = []
        for i, row in enumerate(rows, 6):
            id_cell = address.get(f"B{i}", {})
            require(id_cell.get("type") in ("s", "inlineStr", "str") and id_cell.get("formula") is None, "ID is not literal text")
            stored.append(int(id_cell["value"]))
            close(address[f"A{i}"]["value"], row["seq"], "address number mismatch")
            for col in "BCDEFGHIJ":
                require(not address.get(f"{col}{i}", {}).get("formula"), "source text interpreted as formula")
            expected_text = {"C": row["metadata"].get("address") or "нет адреса в источнике",
                             "D": row["metadata"].get("owner"), "E": row["metadata"].get("type"),
                             "F": row["metadata"].get("dimension"), "G": "DOOH" if row["media_class"] == "digital" else "OOH",
                             "H": row["metadata"].get("side"), "I": "; ".join(row["warnings"]), "J": "не подтверждено"}
            for col, value in expected_text.items():
                value = "" if value is None else str(value)
                actual = address.get(f"{col}{i}", {}).get("value") or ""
                require(actual in (value, "'" + value), f"source text/warning changed at {col}{i}")
            coords = row["coordinates"]
            for col, key in (("K", "lat"), ("L", "lng")):
                actual = address.get(f"{col}{i}", {}).get("value")
                if coords:
                    close(actual, coords[key], "coordinate mismatch")
                else:
                    require(actual in (None, ""), "missing coordinate replaced with a number")
            for col, key in (("M", "ots"), ("N", "lts")):
                metric(address, f"{col}{i}", row.get("metrics", {}).get(key))
        require(stored == ids, "saved address roster/order differs from campaign")
        extra_ids = [cell["value"] for ref, cell in address.items() if ref.startswith("B") and ref[1:].isdigit() and int(ref[1:]) >= len(rows) + 6 and cell["value"] not in (None, "")]
        require(not extra_ids, "unexpected additional address records")
        require(xml(sheets["Адресная программа"]).find("s:sheetViews/s:sheetView/s:pane", NS) is not None, "address header panes missing")
        require(xml(sheets["Адресная программа"]).find("s:tableParts/s:tablePart", NS) is not None, "address filter table missing")
        summary = cells(sheets["Карта и итог"])
        parameters = bundle["brief"]["parameters"]
        audience = parameters["audience"]
        result = bundle["result"]
        frequency = bundle["summary"]["frequency"]

        def literal(ref, expected, sheet=summary):
            cell = sheet.get(ref, {})
            require(cell.get("formula") is None and cell.get("type") in ("s", "inlineStr", "str")
                    and cell.get("value") in (expected, "'" + expected),
                    "campaign metadata mismatch at " + ref)

        literal("B3", parameters["city"])
        audience_text = "; ".join(filter(None, [
            f"{audience['gender']}, {audience['ageFrom']}–{audience['ageTo']}, доход {''.join(audience['income'])}",
            f"дети: {audience['haveKids']}" if audience.get("haveKids") else None,
            f"тип местности: {audience['urbanRural']}" if audience.get("urbanRural") else None]))
        literal("B6", audience_text)
        literal("A8", f"Reach {frequency}+ ({bundle['summary']['contact_basis'].upper()}) города")
        literal("B11", bundle["summary"]["methodology"])
        controls = {k: v for k, v in parameters.items() if k not in ("city", "dateFrom", "dateTo", "audience")}
        control_cell = summary.get("B12", {})
        require(control_cell.get("formula") is None and control_cell.get("type") in ("s", "inlineStr", "str"),
                "campaign controls must be literal JSON")
        require(same_json(json.loads(control_cell.get("value", "")), controls), "campaign controls mismatch")
        book_properties = xml("xl/workbook.xml").find("s:workbookPr", NS)
        date1904 = book_properties is not None and book_properties.attrib.get("date1904") in ("1", "true")
        epoch = date(1904, 1, 1) if date1904 else date(1899, 12, 30)
        for ref, key in (("B4", "dateFrom"), ("B5", "dateTo")):
            cell = summary.get(ref, {})
            require(cell.get("formula") is None, "campaign date must be literal at " + ref)
            if cell.get("type") == "d":
                value = cell.get("value") or ""
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                require(parsed.date() == date.fromisoformat(parameters[key])
                        and parsed.time() == time(0)
                        and parsed.utcoffset() in (None, timedelta(0)),
                        "campaign date mismatch at " + ref)
            else:
                require(cell.get("type") == "n", "campaign date must be stored as an Excel date at " + ref)
                require(cell.get("value") is not None and Decimal(cell["value"])
                        == (date.fromisoformat(parameters[key]) - epoch).days,
                        "campaign date mismatch at " + ref)
        literal("B14", ", ".join(str(key) for key in bundle["map"]["unmapped_ids"]) or "нет")
        literal("B15", "полная" if bundle["map"]["complete"] else "частичная: " + str(bundle["map"].get("reason")))
        literal("B16", "Наличие не подтверждено")
        literal("B18", bundle["budget"]["budget_status"] if bundle["budget"] else "не запрошен")
        literal("A21", "OTS: контакты за расчётный период")
        literal("A22", "LTS: контакты за расчётный период")
        # City OTS/LTS arrive in thousands; the saved contacts equal the raw value times 1000, once.
        contacts = bundle["contacts"]
        for ref, key in (("B21", "ots"), ("B22", "lts")):
            raw = result.get(key)
            if raw is None:
                metric(summary, ref, None)
            else:
                require(result.get("contact_units") == "thousands" and contacts.get("factor") == 1000,
                        "city contacts must be converted from Planning thousands")
                expected_contacts = Decimal(str(raw)) * 1000
                require(Decimal(str(contacts[key])) == expected_contacts, "bundle contact conversion mismatch")
                metric(summary, ref, float(expected_contacts))
        literal("B23", {"complete": "полный", "screened": "отобранная часть", "partial": "неполная выгрузка"}[bundle["summary"]["inventory_coverage"]])
        literal("B24", "\n".join(bundle["limitations"]))
        literal("B25", bundle["summary"]["stop_reason"])
        planned = bundle["brief"].get("planned_period")
        literal("B26", f"{planned['dateFrom']} – {planned['dateTo']}" if planned else "не задан")
        literal("B27", f"оценка по историческому аналогу: {planned['basis']}" if planned else "расчёт за исторический период")
        literal("B28", "Planning: тысячи; в файле × 1000 = контакты" if contacts.get("factor") else "нет OTS/LTS в расчёте")
        literal("B29", f"{bundle['campaign']['id']}, версия {bundle['campaign']['version']}")
        units_recorded = bundle["summary"].get("units_recorded")
        if units_recorded is None:
            literal("B30", "n.a.")
        else:
            close(summary.get("B30", {}).get("value"), units_recorded, "recorded API units mismatch")
        close(summary["B7"]["value"], len(ids), "summary surface count mismatch")
        close(summary["B8"]["value"], result["reach_fraction"], "city Reach mismatch")
        close(summary["B9"]["value"], result["universe"], "city Universe mismatch")
        if result.get("reach_people") is not None:
            literal("A10", "Охват 1+: люди (reach1 Planning)")
            require(summary["B10"]["formula"] is None, "Planning reach1 must be stored literally, not recomputed")
            close(summary["B10"]["value"], result["reach_people"], "Planning reach1 people mismatch")
        else:
            literal("A10", f"Охват {frequency}+: люди, расчётно (Reach × Universe)")
            close(summary["B10"]["value"], result["reach_fraction"] * result["universe"], "derived people mismatch")
            require(summary["B10"]["formula"] == "B8*B9", "people formula is not derived from the city Universe")
        require(summary["B13"]["value"] == f"{len(bundle['map']['mapped_ids'])} / {len(ids)}", "map coverage disclosure mismatch")
        expected_hashes = Counter(panel["sha256"] for panel in bundle["map"]["panels"])
        embedded_hashes = Counter()
        drawing = xml(sheets["Карта и итог"]).find("s:drawing", NS)
        if expected_hashes:
            require(drawing is not None, "map image is not attached to summary sheet")
            drawing_part = relationships(sheets["Карта и итог"])[drawing.attrib["{%s}id" % NS["r"]]]
            image_rels = relationships(drawing_part)
            for image in xml(drawing_part).findall(".//a:blip", NS):
                part = image_rels[image.attrib["{%s}embed" % NS["r"]]]
                require(part in names, "drawing points to a missing embedded image")
                embedded_hashes[hashlib.sha256(archive.read(part)).hexdigest()] += 1
        require(embedded_hashes == expected_hashes, "embedded maps differ from prepared map panels")
        budget = bundle["budget"]
        if budget:
            saved = cells(sheets["Бюджет"])
            require(budget["campaign"].get("planned_period") == planned, "budget placement period mismatch")
            placement = planned or parameters
            literal("A5", f"Бюджет размещения с {placement['dateFrom']} по {placement['dateTo']}", saved)
            for i, line in enumerate(budget["line_items"], 7):
                for col, key in zip("JKL", ("low", "base", "high")):
                    require(saved[f"{col}{i}"]["formula"], "budget amount is not editable through a formula")
                    close(saved[f"{col}{i}"]["value"], line["amounts"][key], "line budget mismatch")
            total_row = len(budget["line_items"]) + 8
            for col, key in zip("JKL", ("low", "base", "high")):
                close(saved[f"{col}{total_row}"]["value"], budget["known_subtotal"][key], "known subtotal mismatch")
                if budget["budget_complete"]:
                    close(saved[f"{col}{total_row + 1}"]["value"], budget["total"][key], "complete total mismatch")
                else:
                    require(saved[f"{col}{total_row + 1}"]["value"] == "n.a.", "partial budget presented as a complete total")
            require(summary["B19"]["formula"] == f"'Бюджет'!K{total_row + 1}" and summary["B20"]["formula"] == f"'Бюджет'!K{total_row}", "budget headline is not linked to schedule")
        # Check errors on all sheets, including cells outside headline ranges.
        for part in sheets.values():
            cells(part)
        return {"surfaces": len(ids), "embedded_map_panels": sum(embedded_hashes.values()),
                "map_complete": bundle["map"]["complete"], "budget_status": budget["budget_status"] if budget else "not_requested"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("workbook", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(json.loads(args.bundle.read_text()), args.workbook)))
    except (VerificationError, ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile, ET.ParseError) as exc:
        print("Invalid XLSX export: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
