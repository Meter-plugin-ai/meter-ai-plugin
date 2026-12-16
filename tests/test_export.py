"""Export identity, partial-data handling, local-map coverage and saved-file checks."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image
from test_campaign_ledger import fixture as ledger_fixture, scenario
from test_inventory_budget import fixture as inventory_fixture, load, budget

export = load("prepare_export", "prepare-export.py")
verify = load("verify_export", "verify-export.py")


def fixture():
    model = inventory_fixture()
    ledger = ledger_fixture()
    ledger["search"]["stop_reason"] = "Test evaluation limit"
    final = scenario(ledger, "final", [1, 2], 0.4, purpose="final_validation")
    final["cost"] = budget.calculate(model)["ledger_cost"]
    ledger["final_scenario"] = "final"
    return ledger, model


def tile_spec(directory):
    return {"projection": "web_mercator_tiles", "zoom": 12, "tile_directory": str(directory),
            "attribution": "Synthetic test grid, not a city basemap", "source_reference": "test-only tiles"}


def write_tiles(directory, groups, zoom=12):
    x0, y0, x1, y1 = export.panel_bounds(groups, 1100 / 720)
    import math
    for x in range(math.floor(x0 / 256), math.floor(x1 / 256) + 1):
        for y in range(math.floor(y0 / 256), math.floor(y1 / 256) + 1):
            Image.new("RGB", (256, 256), "#DDDDDD").save(directory / f"{zoom}_{x}_{y}.png")


class ExportPreparationTests(unittest.TestCase):
    def test_account_fields_are_rejected_before_preparing_an_export(self):
        for key in ("sub", "team_id", "subscriptionId", "email", "editToken", "detail"):
            ledger, model = fixture()
            model["records"][0][key] = "synthetic-private"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "account fields"):
                export.prepare(ledger, model)

    def test_city_contacts_convert_planning_thousands_once_and_keep_zero_and_missing(self):
        ledger, model = fixture()
        final = ledger["scenarios"][0]
        # Official calculate example: ots 48210.5 and lts 9120.3 are thousands of contacts.
        final["result"].update(ots=48210.5, lts=0, contact_units="thousands")
        model["records"][0]["ots"] = 999999  # Inventory metadata is not campaign contacts.
        bundle = export.prepare(ledger, model)
        self.assertEqual(bundle["result"]["ots"], 48210.5)
        self.assertEqual(bundle["contacts"], {"ots": 48210500, "lts": 0, "source_unit": "thousands", "factor": 1000})
        self.assertEqual(bundle["rows"][0]["metrics"], {"ots": None, "lts": None})
        final["result"].update(lts=None)
        self.assertIsNone(export.prepare(ledger, model)["contacts"]["lts"])
        final["result"].pop("contact_units")
        with self.assertRaisesRegex(ValueError, "thousands"):
            export.prepare(ledger, model)

    def test_per_surface_scale_stays_unverified_unless_a_control_comparison_is_supplied(self):
        ledger, model = fixture()
        final = ledger["scenarios"][0]
        final["surface_metrics"] = {"request": deepcopy(final["request"]), "source_reference": "campaign-get.json",
                                    "units": "unverified", "rows": [{"id": 1, "ots": 16520.1, "lts": None}]}
        bundle = export.prepare(ledger, model)
        self.assertEqual(bundle["rows"][0]["metrics"], {"ots": 16520.1, "lts": None})
        self.assertEqual(bundle["rows"][1]["metrics"], {"ots": None, "lts": None})
        self.assertEqual(bundle["surface_metrics_units"], "unverified")
        final["surface_metrics"]["units"] = "thousands"
        with self.assertRaisesRegex(ValueError, "scale_evidence"):
            export.prepare(ledger, model)
        final["surface_metrics"]["scale_evidence"] = "control-comparison.json"
        bundle = export.prepare(ledger, model)
        self.assertEqual(bundle["rows"][0]["metrics"]["ots"], 16520100)
        for change in (
            lambda s: s.update(units="people"),
            lambda s: s["request"].update(spotDuration=20),
            lambda s: s["request"].update(surfaceIds=[2, 1]),
            lambda s: s.update(source_reference=""),
            lambda s: s["rows"].append({"id": 99, "ots": 1}),
            lambda s: s["rows"].append({"id": 1, "ots": 1}),
        ):
            changed = deepcopy(ledger)
            change(changed["scenarios"][0]["surface_metrics"])
            with self.subTest(change=change), self.assertRaises(ValueError):
                export.prepare(changed, model)

    def test_invalid_contacts_are_rejected_at_city_and_surface_scope(self):
        for value in (-1, True, "123", float("nan"), float("inf"), 1e12):
            for scope in ("city", "surface"):
                ledger, model = fixture()
                final = ledger["scenarios"][0]
                if scope == "city":
                    final["result"].update(ots=value, contact_units="thousands")
                else:
                    final["surface_metrics"] = {"units": "unverified", "request": deepcopy(final["request"]),
                                                "source_reference": "test.json", "rows": [{"id": 1, "ots": value}]}
                with self.subTest(value=value, scope=scope), self.assertRaises(ValueError):
                    export.prepare(ledger, model)

    def test_localized_country_names_use_retained_iso_identity(self):
        ledger, model = fixture()
        for record in model["records"]:
            record.update(country="Узбекистан", cntry="UZ")
        bundle = export.prepare(ledger, model)
        self.assertEqual(bundle["rows"][0]["metadata"]["country"], "Узбекистан")
        self.assertEqual(bundle["rows"][0]["metadata"]["cntry"], "UZ")
        model["records"][0].update(country="Uzbekistan", cntry="KZ")
        with self.assertRaisesRegex(ValueError, "country code differs"):
            export.prepare(ledger, model)

    def test_wrong_country_names_without_iso_evidence_are_rejected(self):
        ledger, model = fixture()
        model["records"][0]["country"] = "Kazakhstan"
        with self.assertRaisesRegex(ValueError, "country differs"):
            export.prepare(ledger, model)

    def test_duplicate_conflicting_countries_require_review_in_either_order(self):
        for first, second in (("Uzbekistan", "Kazakhstan"), ("Kazakhstan", "Uzbekistan")):
            ledger, model = fixture()
            model["records"][0]["country"] = first
            model["records"].append({"id": 1, "country": second})
            with self.subTest(first=first), self.assertRaisesRegex(ValueError, "require review"):
                export.prepare(ledger, model)

    def test_duplicate_localized_names_require_iso_on_each_record(self):
        model = inventory_fixture()
        model["records"][0].update(country="Uzbekistan", cntry="UZ")
        model["records"].append({"id": 1, "country": "Узбекистан", "cntry": "UZ"})
        self.assertTrue(budget.calculate(model)["rows"][0]["planning_eligible"])
        del model["records"][-1]["cntry"]
        with self.assertRaisesRegex(ValueError, "require review"):
            budget.calculate(model)

    def test_single_source_order_and_final_campaign_result(self):
        ledger, model = fixture()
        bundle = export.prepare(ledger, model)
        self.assertEqual([r["id"] for r in bundle["rows"]], [1, 2])
        self.assertEqual([r["seq"] for r in bundle["rows"]], [1, 2])
        self.assertEqual(bundle["result"]["reach_fraction"], 0.4)
        self.assertIsNone(bundle["rows"][1]["coordinates"])
        self.assertEqual(bundle["budget"]["total"]["base"], "240.00")
        self.assertNotIn("rows", bundle["budget"], "do not duplicate the raw inventory pool into exports")

    def test_unvalidated_final_wrong_roster_order_parameters_currency_or_city_rejected(self):
        changes = [
            lambda l, m: l.update(final_scenario=None),
            lambda l, m: m.update(selected_ids=[2, 1]),
            lambda l, m: m["campaign"]["parameters"].update(spotDuration=20),
            lambda l, m: m["campaign"].update(currency="USD"),
            lambda l, m: m["records"][0].update(city="samarkand"),
            lambda l, m: l["scenarios"][0]["cost"].update(amount=999),
        ]
        for change in changes:
            ledger, model = fixture()
            change(ledger, model)
            with self.subTest(change=change), self.assertRaises(ValueError):
                export.prepare(ledger, model)

    def test_partial_budget_is_retained_and_unrequested_budget_is_absent(self):
        ledger, model = fixture()
        ledger["scenarios"][0].pop("cost")
        model["records"][1]["dimension"] = "4x8"
        bundle = export.prepare(ledger, model)
        self.assertIsNone(bundle["budget"]["total"])
        self.assertEqual(bundle["budget"]["known_subtotal"]["base"], "120.00")
        ledger["brief"]["budget_mode"] = "none"
        self.assertIsNone(export.prepare(ledger, model)["budget"])

    def test_requested_budget_cannot_be_media_free_or_estimated_when_confirmed_requested(self):
        for change in (lambda l, m: m.update(required_components=[]), lambda l, m: l["brief"].update(budget_mode="confirmed")):
            ledger, model = fixture()
            change(ledger, model)
            with self.assertRaises(ValueError):
                export.prepare(ledger, model)

    def test_source_warning_and_formula_like_address_remain_data(self):
        ledger, model = fixture()
        model["records"][0]["address"] = '=HYPERLINK("https://example.invalid","address")'
        model["records"][0]["description"] = "source warning retained"
        bundle = export.prepare(ledger, model)
        self.assertEqual(bundle["rows"][0]["metadata"]["address"], model["records"][0]["address"])
        self.assertIn("source warning retained", bundle["rows"][0]["warnings"])

    def test_missing_map_is_explicit_and_keeps_all_rows(self):
        bundle = export.prepare(*fixture())
        with tempfile.TemporaryDirectory() as directory:
            result = export.render_maps(bundle, None, Path(directory))
        self.assertFalse(result["complete"])
        self.assertEqual(result["unmapped_ids"], [1, 2])
        self.assertEqual(len(bundle["rows"]), 2)

    def test_missing_coordinate_only_reduces_map_count_not_campaign(self):
        bundle = export.prepare(*fixture())
        bundle["brief"]["parameters"]["city"] = "Test city"
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            write_tiles(base, export.map_groups(bundle["rows"], 12))
            result = export.render_maps(bundle, tile_spec(base), base)
            self.assertEqual(result["mapped_ids"], [1])
            self.assertEqual(result["unmapped_ids"], [2])
            self.assertEqual(result["network_requests"], 0)
            self.assertTrue((base / result["panels"][0]["file"]).is_file())

    def test_dense_and_shared_points_have_readable_number_for_every_distinct_id(self):
        bundle = export.prepare(*fixture())
        bundle["brief"]["parameters"]["city"] = "Test city"
        template = bundle["rows"][0]
        bundle["rows"] = [dict(deepcopy(template), id=i, seq=i,
                               coordinates={"lat": 41.3 + (i % 3) * 0.00001, "lng": 69.2}) for i in range(1, 81)]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            write_tiles(base, export.map_groups(bundle["rows"], 12))
            result = export.render_maps(bundle, tile_spec(base), base)
            self.assertTrue(result["complete"])
            self.assertEqual(result["mapped_ids"], list(range(1, 81)))
            readable = {key for panel in result["panels"] for key in panel["readable_ids"]}
            self.assertEqual(readable, set(range(1, 81)))
            self.assertGreater(len(result["panels"]), 1)
            self.assertTrue(all(p["max_leader_px"] == 48 for p in result["panels"]))

    def test_missing_tiles_or_unicode_font_are_explicit_partial_maps(self):
        bundle = export.prepare(*fixture())
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            spec = tile_spec(base)
            spec["attribution"] = "Синтетическая сетка, не карта города"  # non-ASCII label needs a Unicode font
            result = export.render_maps(bundle, spec, base)
            self.assertIn("font", result["reason"])
            result = export.render_maps(bundle, tile_spec(base), base)
            self.assertEqual(result["mapped_ids"], [])
            self.assertIn("tiles missing", result["reason"])
            spec["font_path"] = str(base / "missing.ttf")
            self.assertIn("font", export.render_maps(bundle, spec, base)["reason"])

    def test_large_high_zoom_extent_splits_before_overview_allocation(self):
        bundle = export.prepare(*fixture())
        bundle["brief"]["parameters"]["city"] = "Test city"
        bundle["rows"][1]["coordinates"] = {"lat": 41.4, "lng": 69.3}
        groups = export.map_groups(bundle["rows"], 16)
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for group in groups:
                write_tiles(base, [group], 16)
            spec = dict(tile_spec(base), zoom=16)
            from unittest.mock import patch
            original_new = Image.new
            sizes = []
            def bounded_new(mode, size, *args, **kwargs):
                sizes.append(size)
                self.assertLessEqual(size[0] * size[1], 256 * 256 * 256)
                return original_new(mode, size, *args, **kwargs)
            with patch.object(Image, "new", side_effect=bounded_new):
                result = export.render_maps(bundle, spec, base)
            self.assertTrue(result["complete"])
            self.assertEqual(result["mapped_ids"], [1, 2])
            self.assertEqual(len(result["panels"]), 2)
            self.assertTrue(sizes)
            for tile in base.glob("16_*.png"):
                tile.unlink()
            write_tiles(base, [groups[0]], 16)
            result = export.render_maps(bundle, spec, base)
            self.assertFalse(result["complete"])
            self.assertEqual(result["mapped_ids"], [1])
            self.assertEqual(result["unmapped_ids"], [2])
            self.assertEqual([row["id"] for row in bundle["rows"]], [1, 2])

    def test_coordinates_outside_projection_remain_unmapped_without_losing_rows(self):
        bundle = export.prepare(*fixture())
        bundle["brief"]["parameters"]["city"] = "Test city"
        bundle["rows"][0]["coordinates"]["lat"] = 89
        with tempfile.TemporaryDirectory() as directory:
            result = export.render_maps(bundle, tile_spec(Path(directory)), Path(directory))
        self.assertEqual(result["unmapped_ids"], [1, 2])
        self.assertEqual(len(bundle["rows"]), 2)

    def test_cli_does_not_overwrite_existing_directory(self):
        ledger, model = fixture()
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for name, value in (("ledger", ledger), ("model", model)):
                (base / (name + ".json")).write_text(json.dumps(value))
            output = base / "output"
            output.mkdir()
            (output / "preserve.txt").write_text("keep")
            result = subprocess.run([sys.executable, str(Path(export.__file__)), str(base / "ledger.json"), str(base / "model.json"), str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("already exists", result.stderr)
            self.assertEqual((output / "preserve.txt").read_text(), "keep")


def serial(day):
    from datetime import date
    return (date.fromisoformat(day) - date(1899, 12, 30)).days


def saved_fixture(filename, bundle, mutation=None):
    """Minimal OOXML fixture for verifier negative checks, not an authoring engine."""
    from xml.sax.saxutils import escape
    ns = verify.NS["s"]
    def cell(ref, value, formula=None):
        if formula:
            return f'<c r="{ref}"><f>{escape(formula)}</f><v>{value}</v></c>'
        if isinstance(value, str):
            return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        return f'<c r="{ref}"><v>{value}</v></c>'
    p = bundle["brief"]["parameters"]
    a = p["audience"]
    result, summary = bundle["result"], bundle["summary"]
    frequency = summary["frequency"]
    planned = bundle["brief"].get("planned_period")
    people = result.get("reach_people")
    contacts = bundle["contacts"]
    audience = "; ".join(filter(None, [f"{a['gender']}, {a['ageFrom']}–{a['ageTo']}, доход {''.join(a['income'])}",
                                       f"дети: {a['haveKids']}" if a.get("haveKids") else None,
                                       f"тип местности: {a['urbanRural']}" if a.get("urbanRural") else None]))
    values = {"B3": p["city"], "B4": serial(p["dateFrom"]), "B5": serial(p["dateTo"]), "B6": audience,
              "B7": len(bundle["rows"]), "A8": f"Reach {frequency}+ ({summary['contact_basis'].upper()}) города",
              "B8": result["reach_fraction"], "B9": result["universe"],
              "A10": "Охват 1+: люди (reach1 Planning)" if people is not None else f"Охват {frequency}+: люди, расчётно (Reach × Universe)",
              "B10": people if people is not None else result["reach_fraction"] * result["universe"],
              "B11": summary["methodology"],
              "B12": json.dumps({k: v for k, v in p.items() if k not in ("city", "dateFrom", "dateTo", "audience")}),
              "B13": f"{len(bundle['map']['mapped_ids'])} / {len(bundle['rows'])}",
              "B14": ", ".join(str(i) for i in bundle["map"]["unmapped_ids"]) or "нет",
              "B15": "полная" if bundle["map"]["complete"] else "частичная: " + str(bundle["map"].get("reason")),
              "B16": "Наличие не подтверждено", "B18": "не запрошен",
              "A21": "OTS: контакты за расчётный период", "A22": "LTS: контакты за расчётный период",
              "B21": contacts["ots"] if contacts["ots"] is not None else "n.a.",
              "B22": contacts["lts"] if contacts["lts"] is not None else "n.a.",
              "B23": {"complete": "полный", "screened": "отобранная часть", "partial": "неполная выгрузка"}[summary["inventory_coverage"]],
              "B24": "\n".join(bundle["limitations"]), "B25": summary["stop_reason"],
              "B26": f"{planned['dateFrom']} – {planned['dateTo']}" if planned else "не задан",
              "B27": f"оценка по историческому аналогу: {planned['basis']}" if planned else "расчёт за исторический период",
              "B28": "Planning: тысячи; в файле × 1000 = контакты" if contacts["factor"] else "нет OTS/LTS в расчёте",
              "B29": f"{bundle['campaign']['id']}, версия {bundle['campaign']['version']}",
              "B30": summary["units_recorded"] if summary["units_recorded"] is not None else "n.a."}
    s = '<worksheet xmlns="' + ns + '"><sheetData><row r="1">' + ''.join(
        cell(k, v, "B8*B9" if k == "B10" and people is None else None) for k, v in values.items()) + '</row></sheetData></worksheet>'
    w = '<worksheet xmlns="' + ns + '"><sheetViews><sheetView><pane state="frozen"/></sheetView></sheetViews><sheetData>'
    source = bundle.get("surface_metrics_source_reference")
    evidence = bundle.get("surface_metrics_scale_evidence")
    label = ("OTS/LTS поверхностей: " + source + ("; масштаб: " + evidence if evidence else "")) if source else "OTS/LTS поверхностей: данные не предоставлены"
    verified = bundle.get("surface_metrics_units") not in (None, "unverified")
    suffix = " поверхности: контакты за расчётный период" if verified else " поверхности: значение Planning, масштаб не подтверждён"
    w += '<row r="4">' + cell("A4", label) + '</row>'
    w += '<row r="5">' + cell("M5", "OTS" + suffix) + cell("N5", "LTS" + suffix) + '</row>'
    for i, row in enumerate(bundle["rows"], 6):
        w += f'<row r="{i}">' + cell(f"A{i}", row["seq"]) + cell(f"B{i}", str(row["id"]))
        for col, value in {"C": row["metadata"].get("address") or "нет адреса в источнике", "D": row["metadata"].get("owner"),
                           "E": row["metadata"].get("type"), "F": row["metadata"].get("dimension"),
                           "G": "DOOH" if row["media_class"] == "digital" else "OOH", "H": row["metadata"].get("side"),
                           "I": "; ".join(row["warnings"]), "J": "не подтверждено"}.items():
            w += cell(f"{col}{i}", "" if value is None else str(value))
        if row["coordinates"]:
            w += cell(f"K{i}", row["coordinates"]["lat"]) + cell(f"L{i}", row["coordinates"]["lng"])
        for col, key in (("M", "ots"), ("N", "lts")):
            value = row.get("metrics", {}).get(key)
            w += cell(f"{col}{i}", value if value is not None else "n.a.")
        w += '</row>'
    w += '</sheetData><tableParts><tablePart/></tableParts></worksheet>'
    files = {
        "xl/workbook.xml": '<workbook xmlns="' + ns + '" xmlns:r="' + verify.NS["r"] + '"><sheets><sheet name="Карта и итог" r:id="one"/><sheet name="Адресная программа" r:id="two"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="' + verify.NS["p"] + '"><Relationship Id="one" Target="worksheets/sheet1.xml"/><Relationship Id="two" Target="worksheets/sheet2.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": s, "xl/worksheets/sheet2.xml": w,
    }
    if mutation:
        mutation(files)
    with zipfile.ZipFile(filename, "w") as z:
        for name, contents in files.items():
            z.writestr(name, contents)


def replace_cell(files, part, ref, value):
    import xml.etree.ElementTree as ET
    key = f"xl/worksheets/sheet{part}.xml"
    root = ET.fromstring(files[key])
    cell = root.find(f".//s:c[@r='{ref}']", verify.NS)
    target = cell.find("s:is/s:t", verify.NS) if cell.attrib.get("t") == "inlineStr" else cell.find("s:v", verify.NS)
    target.text = value
    files[key] = ET.tostring(root, encoding="unicode")


class SavedExportTests(unittest.TestCase):
    def fixture(self):
        ledger, model = fixture()
        ledger["brief"]["budget_mode"] = "none"
        bundle = export.prepare(ledger, model)
        bundle["map"] = {"mapped_ids": [], "unmapped_ids": [1, 2], "panels": [], "complete": False, "reason": "Missing basemap"}
        return bundle

    def test_reads_exact_text_ids_and_partial_map_from_saved_workbook(self):
        bundle = self.fixture()
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "fixture.xlsx"
            saved_fixture(file, bundle)
            self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)

    def test_iso_dates_accept_equivalent_midnight_spellings_only(self):
        for value, valid in (("2026-08-01", True), ("2026-08-01T00:00:00Z", True),
                             ("2026-08-01T00:00:00.000Z", True), ("2026-08-01T00:00:00+00:00", True),
                             ("2026-08-02T00:00:00.000Z", False), ("2026-08-01T12:00:00Z", False),
                             ("2026-08-01T00:00:00.001Z", False), ("2026-08-01T00:00:00+05:00", False)):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as directory:
                bundle = self.fixture()
                file = Path(directory) / "dates.xlsx"
                def mutate(files):
                    files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace(
                        '<c r="B4"><v>46235</v></c>', f'<c r="B4" t="d"><v>{value}</v></c>')
                saved_fixture(file, bundle, mutate)
                if valid:
                    self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
                else:
                    with self.assertRaises(ValueError):
                        verify.verify(bundle, file)

    def test_contact_and_coverage_tampering_is_rejected(self):
        for part, ref, value in ((1, "B21", "99"), (1, "B22", "0"), (2, "M6", "99"),
                                  (2, "N6", "0"), (1, "B23", "полный"), (1, "B24", ""), (1, "B25", ""),
                                  (1, "B30", "9")):
            with self.subTest(ref=ref), tempfile.TemporaryDirectory() as directory:
                bundle = self.fixture()
                bundle["result"].update(ots=0, lts=1.5, contact_units="thousands")
                bundle["contacts"].update(ots=0, lts=1500, factor=1000, source_unit="thousands")
                bundle["rows"][0]["metrics"]["ots"] = 0
                bundle["summary"]["inventory_coverage"] = "partial"
                bundle["limitations"].append("Inventory pool is partial.")
                file = Path(directory) / "changed.xlsx"
                saved_fixture(file, bundle)
                self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
                saved_fixture(file, bundle, lambda files: replace_cell(files, part, ref, value))
                with self.assertRaises(ValueError):
                    verify.verify(bundle, file)

    def test_saved_city_contacts_must_be_planning_thousands_times_1000_exactly_once(self):
        for saved, valid in (("48210500", True), ("48210.5", False), ("48210500000", False)):
            with self.subTest(saved=saved), tempfile.TemporaryDirectory() as directory:
                bundle = self.fixture()
                bundle["result"].update(ots=48210.5, contact_units="thousands")
                bundle["contacts"].update(ots=48210500, factor=1000, source_unit="thousands")
                file = Path(directory) / "contacts.xlsx"
                saved_fixture(file, bundle, lambda files: replace_cell(files, 1, "B21", saved))
                if valid:
                    self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
                else:
                    with self.assertRaisesRegex(verify.VerificationError, "contacts mismatch"):
                        verify.verify(bundle, file)
        bundle = self.fixture()
        bundle["result"].update(ots=48210.5, contact_units="thousands")
        bundle["contacts"].update(ots=48210.5, factor=1000, source_unit="thousands")  # bundle forgot to convert
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "contacts.xlsx"
            saved_fixture(file, bundle)
            with self.assertRaisesRegex(verify.VerificationError, "conversion"):
                verify.verify(bundle, file)

    def test_reach1_people_are_planning_literal_and_reach_n_people_are_derived(self):
        bundle = self.fixture()
        bundle["summary"]["frequency"] = 1
        bundle["result"].update(frequency=1, reach_fraction=0.443, universe=1834000, reach_people=812400)
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "people.xlsx"
            saved_fixture(file, bundle)
            self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
            def recomputed(files):
                files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace(
                    '<c r="B10"><v>812400</v></c>', '<c r="B10"><f>B8*B9</f><v>812462</v></c>')
            saved_fixture(file, bundle, recomputed)
            with self.assertRaises(verify.VerificationError):
                verify.verify(bundle, file)

    def test_unverified_surface_scale_label_cannot_be_presented_as_contacts(self):
        bundle = self.fixture()
        bundle["surface_metrics_source_reference"] = "campaign-get.json"
        bundle["surface_metrics_units"] = "unverified"
        bundle["rows"][0]["metrics"] = {"ots": 16520.1, "lts": 3010.2}
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "surface.xlsx"
            saved_fixture(file, bundle)
            self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
            saved_fixture(file, bundle, lambda files: replace_cell(files, 2, "M5", "OTS поверхности: контакты за расчётный период"))
            with self.assertRaisesRegex(verify.VerificationError, "scale"):
                verify.verify(bundle, file)

    def test_changed_campaign_metadata_and_frequency_are_rejected(self):
        changes = {"B3": "samarkand", "B4": "46236", "B5": "46266", "B6": "female, 25–35, доход A",
                   "A8": "Reach 1+ (OTS) города", "B11": "OTS 1", "B12": "{}",
                   "B14": "нет", "B15": "полная", "B16": "Подтверждено", "B18": "confirmed",
                   "B26": "2027-03-01 – 2027-03-31", "B27": "прогноз", "B28": "контакты",
                   "B29": "00000000-0000-0000-0000-000000000000, версия 7"}
        for ref, value in changes.items():
            with self.subTest(ref=ref), tempfile.TemporaryDirectory() as directory:
                bundle = self.fixture()
                file = Path(directory) / "changed.xlsx"
                saved_fixture(file, bundle, lambda files: replace_cell(files, 1, ref, value))
                with self.assertRaises(ValueError):
                    verify.verify(bundle, file)

    def test_planned_period_is_disclosed_as_historical_analog(self):
        bundle = self.fixture()
        bundle["brief"]["planned_period"] = {"dateFrom": "2027-03-01", "dateTo": "2027-03-31", "basis": "март 2026 как аналог"}
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "planned.xlsx"
            saved_fixture(file, bundle)
            self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
            saved_fixture(file, bundle, lambda files: replace_cell(files, 1, "B27", "расчёт за исторический период"))
            with self.assertRaises(verify.VerificationError):
                verify.verify(bundle, file)

    def test_campaign_metadata_formula_is_rejected_even_with_unchanged_cached_text(self):
        bundle = self.fixture()
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "changed.xlsx"
            def mutate(files):
                files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace(
                    '<c r="B6" t="inlineStr">', '<c r="B6" t="inlineStr"><f>"all, 18–55, доход BC"</f>')
            saved_fixture(file, bundle, mutate)
            with self.assertRaises(verify.VerificationError):
                verify.verify(bundle, file)

    def test_1904_epoch_preserves_visible_campaign_dates(self):
        bundle = self.fixture()
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "dates.xlsx"
            def mutate(files):
                files["xl/workbook.xml"] = files["xl/workbook.xml"].replace('<sheets>', '<workbookPr date1904="1"/><sheets>')
                files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace('<v>46235</v>', '<v>44773</v>').replace('<v>46265</v>', '<v>44803</v>')
            saved_fixture(file, bundle, mutate)
            self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)

    def test_json_control_spelling_roundtrips_but_type_substitution_fails(self):
        bundle = self.fixture()
        for replacement, valid in (('10.0', True), ('true', False), ('"10"', False)):
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as directory:
                file = Path(directory) / "controls.xlsx"
                def mutate(files):
                    files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace(
                        '"spotDuration": 10', '"spotDuration": ' + replacement)
                saved_fixture(file, bundle, mutate)
                if valid:
                    self.assertEqual(verify.verify(bundle, file)["surfaces"], 2)
                else:
                    with self.assertRaisesRegex(verify.VerificationError, "controls mismatch"):
                        verify.verify(bundle, file)

    def test_saved_id_formula_error_and_missing_image_relationship_are_rejected(self):
        for replacement in ('<c r="B6" t="inlineStr"><is><t>99</t></is></c>', '<c r="B6"><f>1</f><v>1</v></c>', '<c r="B6" t="e"><v>#REF!</v></c>'):
            bundle = self.fixture()
            with tempfile.TemporaryDirectory() as directory:
                file = Path(directory) / "fixture.xlsx"
                def mutate(files):
                    files["xl/worksheets/sheet2.xml"] = files["xl/worksheets/sheet2.xml"].replace('<c r="B6" t="inlineStr"><is><t>1</t></is></c>', replacement)
                saved_fixture(file, bundle, mutate)
                with self.assertRaises(verify.VerificationError):
                    verify.verify(bundle, file)
        bundle = self.fixture()
        bundle["map"]["panels"] = [{"sha256": "missing"}]
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "fixture.xlsx"
            saved_fixture(file, bundle)
            with self.assertRaisesRegex(verify.VerificationError, "not attached"):
                verify.verify(bundle, file)


if __name__ == "__main__":
    unittest.main()
