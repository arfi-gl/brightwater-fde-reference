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
