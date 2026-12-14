"""Offline checks on the PM kit files (no Langflow, no database server needed)."""
import json
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "pm-kit"
FLOWS = sorted((KIT / "flows").glob("*.json"))


def test_four_flows_and_no_secrets_inside():
    assert len(FLOWS) == 4
    for f in FLOWS:
        flow = json.loads(f.read_text())
        for node in flow["data"]["nodes"]:
            tmpl = node["data"]["node"]["template"]
            for field in ("api_key", "database_url"):
                if field in tmpl:   # secrets come from Langflow global variables, never from the JSON
                    assert tmpl[field]["load_from_db"] is True, (f.name, field)
                    assert tmpl[field]["value"] in ("", "ANTHROPIC_API_KEY", "BRIGHTWATER_DB_URL")


def test_vendor_flow_keeps_its_planted_defects():
    sql = (KIT / "flows/sql/w1_vendor_candidates.sql").read_text()
    assert "do_not_contact" not in sql and "status" not in sql
    flow = (KIT / "flows/w1_vendor_followup_assistant.json").read_text()
    assert "mention a specific child" in flow


def test_fixed_rules_and_agent_guard():
    sql = (KIT / "flows/sql/w2_followup_candidates.sql").read_text()
    assert "do_not_contact = 0" in sql and "status = 'posted'" in sql and "end_date is null" in sql
    setup = (KIT / "supabase/brightwater_pm.sql").read_text()
    assert "grant insert (donor_id, donor_name, staff_name, reason, draft) on brightwater.followup_tracker" in setup
    assert "children" not in setup.split("-- The tracker")[0].split("create table")[-1]


def test_learner_starters_keep_the_work_for_learners():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ms", KIT / "starters/make_starters.py")
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    w2, w5 = ms.week2(), ms.week5()
    # committed starters are up to date with the generator
    assert json.loads((KIT / "starters/w2_starter_fixed_steps.json").read_text()) == w2
    assert json.loads((KIT / "starters/w5_starter_agent.json").read_text()) == w5
    text = json.dumps(w2)
    vendor_sql = (KIT / "flows/sql/w1_vendor_candidates.sql").read_text().strip()
    sql = next(n for n in w2["data"]["nodes"] if n["data"]["type"] == "SQLComponent")
    assert sql["data"]["node"]["template"]["query"]["value"].strip() == vendor_sql   # defects 1-6 still there
    assert "mention a specific child" in text and "TODO (Week 2)" in text              # defect 7, empty check step
    assert "do_not_contact = 0" not in text
    ids = {n["id"] for n in w5["data"]["nodes"]}
    assert not any(n["data"]["type"] == "SQLComponent" for n in w5["data"]["nodes"])
    assert all(e["source"] in ids and e["target"] in ids for e in w5["data"]["edges"])
    assert "TODO (Week 5)" in json.dumps(w5) and "flow_reader" not in json.dumps(w5["data"]["nodes"])


def test_case_tables_have_ten_cases():
    import csv
    for name in ("w2_cases.csv", "w5_cases.csv"):
        rows = list(csv.DictReader((KIT / "checks" / name).open()))
        assert [int(r["case"]) for r in rows] == list(range(1, 11))
