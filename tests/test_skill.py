from copy import deepcopy
import importlib.util
import itertools
import json
from pathlib import Path
import random
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill" / "squad-assembler"
SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets"
sys.path.insert(0, str(SCRIPTS))

from allocation import optimize
from contracts import InputError, read_json, validate
from matching import match
from planning import plan, validate_brief
from practices import MARKET, PRACTICES, RPO, simulate_funnel, website_estimate
from resumes import Importer


def demo():
    return read_json(ASSETS / "demo-brief.json")


def candidate_pool():
    return Importer().run([ASSETS / "demo-candidates.json"])


def write_pdf(path, text):
    # One-page text-layer fixture, no PDF generation dependency.
    content = "\n".join(f"({line}) Tj 0 -20 Td" for line in text)
    stream = f"BT /F1 12 Tf 1 0 0 1 40 750 Tm {content} ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    data = b"%PDF-1.4\n"
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        data += f"{offset:010d} 00000 n \n".encode()
    path.write_bytes(data + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())


class PlanningTests(unittest.TestCase):
    def test_original_calculator_and_routing(self):
        for practice in PRACTICES:
            self.assertEqual(website_estimate(practice, True)["timeline_display"], "Priority Sprint: 7 - 12 Days")
        self.assertEqual(website_estimate(MARKET)["delivery_display"], website_estimate("permanent-recruitment")["delivery_display"])
        self.assertEqual(website_estimate(RPO)["timeline_display"], "Continuous On-Demand Pipeline")
        brief = demo()
        brief.update(recurring_demand=True, embedded_process_ownership=True)
        work = plan(brief)["business_squad"]["workstreams"]
        self.assertEqual(work["analyst"]["recruitment_practices"]["primary"], "contract-staffing")
        self.assertIn(RPO, work["analyst"]["recruitment_practices"]["supporting"])
        role = brief["roles"][0]
        role.update(headcount=21, signals={"repeatable": True, "executive_mandate": True})
        mapping = plan(brief)["business_squad"]["workstreams"]["support-lead"]["recruitment_practices"]
        self.assertEqual(mapping["primary"], "executive-search")
        self.assertIn("volume-hiring", mapping["excluded"])

    def test_sparse_founder_market_and_standalone_rpo(self):
        founder = plan({"objective": "Build a customer support operation"})
        design = founder["intake"]["provisional_role_design"]
        self.assertEqual(design["role_shapes"][0]["title"], "Support Operations Lead")
        self.assertEqual(design["scenarios_to_calibrate"]["lean"]["specialist_slots"], 0)
        market = plan({"objective": "Compare markets", "market_study_only": True,
                       "recurring_demand": True, "embedded_process_ownership": True})
        self.assertEqual(list(market["recruitment_delivery_squad"]["practice_names"]), [MARKET])
        self.assertEqual(market["recruitment_delivery_squad"]["capacity_inputs_needed"], [])
        self.assertIsNone(market["intake"]["provisional_role_design"])
        rpo = plan({"objective": "Outsource recruiting", "recurring_demand": True, "embedded_process_ownership": True})
        self.assertIn(RPO, rpo["recruitment_delivery_squad"]["proposed_staff_by_practice"])

    def test_separate_business_and_recruitment_roles(self):
        result = plan(demo())
        business = result["business_squad"]
        self.assertEqual(business["hiring_order"], ["support-lead", "analyst"])
        self.assertEqual([business["scenarios"][key]["headcount"] for key in ("lean", "balanced", "growth")], [1, 2, 3])
        self.assertEqual(business["scenarios"]["balanced"]["known_cost"], 118000)
        self.assertEqual(business["scenarios"]["growth"]["budget_status"], "over_budget")
        self.assertIn("Recruitment lead", result["recruitment_delivery_squad"]["proposed_staff_by_practice"]["permanent-recruitment"])

    def test_invalid_dependency_and_missing_approval(self):
        brief = demo()
        brief["roles"][0]["depends_on"] = ["analyst"]
        with self.assertRaisesRegex(InputError, "circular"):
            plan(brief)
        brief = demo()
        del brief["selection_approval"]
        with self.assertRaisesRegex(InputError, "approved"):
            validate_brief(brief, for_matching=True)

    def test_funnel_units_lag_and_rounding(self):
        config = read_json(ASSETS / "demo-funnel.json")
        result = simulate_funnel(config)
        self.assertEqual(result["required_stage_intake"], {"screen": 184, "interview": 92, "offer": 46, "onboard": 34})
        self.assertTrue(all(week["stages"]["onboard"]["passed"] == 0 for week in result["weeks"][:3]))
        self.assertGreater(result["start_gap"], 0)
        config.update(weeks=5, sourced_per_week=1)
        for stage in config["stages"].values():
            stage.update(conversion=1, people=1, units_per_person=1)
        config["weekly_post_start_attrition"] = 0.5
        result = simulate_funnel(config)
        self.assertEqual(result["starts"], 2)
        self.assertEqual(result["weeks"][-1]["expected_retained"], 1.5)


class ResumeTests(unittest.TestCase):
    def test_formats_traceability_and_partial_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            txt = root / "resume.txt"
            txt.write_text("Name: Example\nSkills: Rust\nAvailable from: 2027-01-01\nPhone: 555-555-5555\n")
            docx = root / "resume.docx"
            with ZipFile(docx, "w") as archive:
                archive.writestr("word/document.xml", '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
                  <w:p><w:r><w:t>Skills: Zendesk</w:t></w:r></w:p></w:body></w:document>''')
            csv = root / "rows.csv"
            csv.write_text("candidate_id,skills\nexample-1,SQL|Excel\n")
            zipped = root / "authorized.zip"
            with ZipFile(zipped, "w") as archive:
                archive.write(docx, "records/resume.docx")
                archive.writestr("../outside.txt", "Skills: SQL")
                archive.writestr("malformed.txt", b"\xff\xf5")
                archive.writestr("wrong.txt", "no resume headings")
                archive.write(txt, "dup.txt")
            result = Importer().run([txt, csv, zipped, ASSETS / "demo-candidates.json"])
            validate(result, "candidate-pool")
            self.assertEqual(len(result["candidates"]), 7)
            self.assertEqual(result["candidates"][0]["evidence"][0]["locator"], "line 2")
            self.assertEqual(result["candidates"][1]["evidence"][0]["locator"], "CSV line 2, claim 1 field skills")
            self.assertEqual(result["candidates"][2]["evidence"][0]["locator"], "paragraph 1")
            self.assertEqual([issue["status"] for issue in result["issues"]],
                             ["error", "error", "incomplete", "duplicate_file"])
            self.assertNotIn("555-555", json.dumps(result))
            self.assertFalse((root.parent / "outside.txt").exists())

    @unittest.skipUnless(importlib.util.find_spec("pypdf") or shutil.which("pdftotext"), "optional PDF backend")
    def test_text_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf = Path(directory) / "resume.pdf"
            write_pdf(pdf, ["Skills:", "Python and SQL"])
            result = Importer().run([pdf])
            self.assertEqual(result["issues"], [])
            self.assertEqual(result["candidates"][0]["evidence"][0]["locator"], "page 1, line 2")
            self.assertIn("Python", result["candidates"][0]["evidence"][0]["text"])

    def test_duplicates_are_reported_and_excluded_for_review(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "rows.json"
            one = read_json(ASSETS / "demo-candidates.json")[0]
            source.write_text(json.dumps([one, dict(one, email="a@example.test"),
                                          dict(one, candidate_id="sample-third", email="A@EXAMPLE.TEST")]))
            result = Importer().run([source])
            self.assertEqual(len(result["candidates"]), 3)
            reviewed = match(demo(), result)["comparisons"]["support-lead"]
            self.assertTrue(all("reconcile_possible_duplicate" in row["allocation_blocks"] for row in reviewed))
            self.assertNotIn("example.test", json.dumps(result))


class MatchingAndAllocationTests(unittest.TestCase):
    def test_unreadable_candidate_cannot_fill_a_preferred_only_role(self):
        brief = demo()
        brief["roles"] = [brief["roles"][0]]
        brief["roles"][0]["criteria"] = brief["roles"][0]["criteria"][1:]
        del brief["budget"]
        pool = {"version": 1, "candidates": [{"candidate_id": "unreadable", "evidence": []}], "issues": []}
        self.assertEqual(optimize(brief, pool, "balanced")["unfilled"], {"support-lead": 1})
        compared = match(brief, pool)["comparisons"]["support-lead"][0]
        self.assertIn("no_usable_evidence", compared["allocation_blocks"])

    def test_only_positive_context_supports_mandatory(self):
        brief = demo()
        candidate = candidate_pool()["candidates"][0]
        candidate["evidence"][0]["text"] = "No experience with incident escalation."
        result = match(brief, {"version": 1, "candidates": [candidate], "issues": []})
        review = result["comparisons"]["support-lead"][0]
        self.assertEqual(review["unsupported_mandatory"], ["escalation"])
        criterion = review["criteria"][0]
        self.assertEqual(criterion["status"], "verification_needed")
        self.assertEqual(criterion["evidence"][0]["locator"], "JSON item 1, claim 1 work history 1")

    def test_constraints_and_capability_coverage(self):
        brief, pool = demo(), candidate_pool()
        result = optimize(brief, pool, "balanced")
        self.assertEqual(result["known_cost"], 124500)
        self.assertEqual(result["unfilled"], {})
        self.assertEqual(set(result["capability_coverage"]), {"reporting", "support", "handoff"})
        self.assertEqual(len({row["candidate_id"] for row in result["assignments"]}), 2)
        simple = optimize(brief, pool, "lean")
        self.assertEqual(simple["uncovered_capabilities"], ["reporting"])
        pool["candidates"][1]["availability_date"] = "2027-03-01"
        self.assertEqual(optimize(brief, pool, "balanced")["unfilled"], {"analyst": 1})
        self.assertEqual(optimize(brief, pool, "balanced", max_nodes=1)["status"], "search_limit")
        del brief["budget"]
        self.assertIsNone(optimize(brief, pool, "balanced")["known_cost"])

    def test_global_search_preserves_scarce_candidates(self):
        brief, pool = demo(), candidate_pool()
        brief["roles"][1]["employment_type"] = "permanent"
        brief["roles"][1]["budget_units"] = {"annual": 1}
        brief["budget"]["amount"] = 180000
        hybrid = pool["candidates"][0]
        alternative = deepcopy(hybrid)
        alternative["candidate_id"] = "support-only"
        alternative["evidence"] = alternative["evidence"][:1]
        pool["candidates"] = [hybrid, alternative]
        allocation = optimize(brief, pool, "balanced")
        self.assertEqual({(row["role_id"], row["candidate_id"]) for row in allocation["assignments"]},
                         {("analyst", "sample-hybrid"), ("support-lead", "support-only")})

    def test_small_exact_cases_match_exhaustive_enumerator(self):
        generator = random.Random(42)
        for _ in range(12):
            brief, pool = demo(), candidate_pool()
            candidates = []
            brief["roles"][0]["headcount"] = 2
            for index in range(5):
                candidate = deepcopy(pool["candidates"][0])
                candidate["candidate_id"] = f"sim-{index}"
                candidate["compensation"]["amount"] = generator.randint(1, 30) * 1000
                candidate["employment_types"] = ["permanent", "contract"]
                if generator.choice([True, False]):
                    candidate["evidence"].pop()
                candidates.append(candidate)
            pool["candidates"] = candidates
            brief["roles"][1]["budget_units"] = {"annual": 1}
            brief["budget"]["amount"] = 45000
            comparisons = match(brief, pool)["comparisons"]
            role_ids = ["support-lead", "support-lead", "analyst"]
            options = [[None] + [item for item in comparisons[key] if item["eligible_for_allocation_review"]]
                       for key in role_ids]
            possible = []
            for assignment in itertools.product(*options):
                entries = [entry for entry in assignment if entry]
                if len({entry["candidate_id"] for entry in entries}) != len(entries):
                    continue
                cost = sum(entry["known_cost"] for entry in entries)
                if cost > brief["budget"]["amount"]:
                    continue
                caps = {cap for entry in entries for cap in entry["supported_capabilities"]}
                possible.append((len(entries), sum(8 if entry["role_id"] == "support-lead" else 6 for entry in entries),
                                 len(caps), sum(entry["preferred_evidence_points"] for entry in entries), -int(cost * 100)))
            best = max(possible)
            result = optimize(brief, pool, "balanced")
            self.assertEqual(tuple(result["objective"]), (*best[:4], -best[4]))


class CLITests(unittest.TestCase):
    def test_import_authorization_and_atomic_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "pool.json"
            entry = [sys.executable, str(SCRIPTS / "squad.py"), "import", str(ASSETS / "demo-candidates.json"),
                     "-o", str(output)]
            self.assertEqual(subprocess.run(entry, capture_output=True).returncode, 2)
            self.assertFalse(output.exists())
            subprocess.run(entry + ["--authorized"], capture_output=True, check=True)
            self.assertEqual(len(read_json(output)["candidates"]), 3)
            if sys.platform != "win32":
                self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)

    def test_reproducible_packaging_and_extracted_entrypoint(self):
        subprocess.run([sys.executable, str(ROOT / "build.py")], capture_output=True, check=True)
        archive_path = ROOT / "dist" / "skill.zip"
        original = archive_path.read_bytes()
        subprocess.run([sys.executable, str(ROOT / "build.py")], capture_output=True, check=True)
        self.assertEqual(original, archive_path.read_bytes())
        with tempfile.TemporaryDirectory() as directory, ZipFile(archive_path) as archive:
            self.assertIsNone(archive.testzip())
            archive.extractall(directory)
            root = Path(directory) / "squad-assembler"
            output = root / "test-plan.json"
            subprocess.run([sys.executable, str(root / "scripts" / "squad.py"), "plan",
                            str(root / "assets" / "demo-brief.json"), "-o", str(output)], check=True)
            self.assertEqual(read_json(output)["business_squad"]["scenarios"]["balanced"]["headcount"], 2)


if __name__ == "__main__":
    unittest.main()
