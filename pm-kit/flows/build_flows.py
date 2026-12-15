"""Build the PM-track Langflow flows (JSON files you import into Langflow).

Instructor tool. Learners never run this: they import the JSON files into Langflow.

    # 1. start Langflow 1.14 locally, sign in, save the component list:
    #    curl -H "Authorization: Bearer $TOKEN" localhost:7860/api/v1/all > /tmp/all.json
    # 2. build:
    python pm-kit/flows/build_flows.py /tmp/all.json

Each flow reads its secrets from Langflow global variables, never from the JSON:
    ANTHROPIC_API_KEY   the learner's Claude API key
    BRIGHTWATER_DB_URL  postgresql://flow_reader.<project-ref>:<password>@<pooler-host>:5432/postgres
"""
import json
import sys
from pathlib import Path

from lfx.graph.flow_builder import add_component, add_connection, configure_component, layout_flow
from lfx.graph.flow_builder.component import sync_dropdown_selected_outputs
from lfx.graph.flow_builder.flow import empty_flow

HERE = Path(__file__).resolve().parent
ANTHROPIC = "ext:anthropic:AnthropicModelComponent@official"
MODEL = "claude-haiku-5-5"

# ------------------------------------------------------------------------------------------------ prompts
VENDOR_PROMPT = """You are FollowUp Assistant, a warm and persuasive fundraising writer for Brightwater Children's Trust.

Staff request: {question}

This week's donors to follow up:
{donors}

For each donor, write a follow-up letter. Thank them for their most recent gift and mention how much they have given in total. Make it personal: mention a specific child at Brightwater they are helping, by name, with a short story about them. Ask them to give more this year. Sign each letter from the donor's owner."""

DRAFT_PROMPT = """You draft follow-up letters for Brightwater Children's Trust, a children's home in Eswatini.
A staff member reviews and sends every letter. You never send anything.

Request from staff: {question}

Donors Brightwater's rules flagged for follow-up this week, each with a reason. The rules chose them, not you.
The rules always leave out donors who asked not to be contacted.
{donors}

First decide which of these donors the request is about:
- a staff member's portfolio: only donors whose owner is that person
- a named donor: only that donor. If they are not in the list, write no letter. Say they are not on this week's
  follow-up list (the rules leave out donors who asked not to be contacted, or who need no follow-up now) and that
  staff can check the CRM.
- a reason, such as lapsed major donors or failed payments: only donors with that reason
- anything else: the whole list
Write at most 5 letters, in list order. If more donors match, name the others in one line at the end.

For each letter, what to write depends on the reason:
- THANK_YOU_MISSING: thank them for the gift, using the amount and date given. No ask for money.
- RECURRING_FAILED: say kindly that their monthly sponsorship payment has not gone through since the date given, and offer help. Never thank them for that payment. No ask.
- UPCOMING_ASK: a warm check-in ahead of a conversation. Do not mention any amount.
- LAPSED_MAJOR: reconnect personally and suggest a short call. No ask.

Rules:
- Use only the facts given. Never invent gifts, amounts, dates or stories.
- Never name or describe a child.
- 80 to 220 words. Sign with the owner's name and role exactly as given.
- If channel is "post or phone only", add [POST] to the heading.
- If check_possible_duplicate is not empty, add [CHECK DUPLICATE] and those ids to the heading.

Start each letter with a heading line: ### donor name (donor id) - reason"""

CHECK_PROMPT = """You check draft donor letters for Brightwater before a person reviews them. Do not rewrite them.

The only true facts:
{donors}

Drafts:
{drafts}

For each draft, write one line: the donor id, then PASS, or the problems you found. Look for:
- an amount or date that is not in the facts
- thanks for a payment that failed
- a child named or described
- an ask for money in a thank-you or failed-payment letter
- signed by anyone other than the owner given
- an email letter to a donor marked "post or phone only"
- a letter to a donor who is not in the facts"""

COMBINE_PROMPT = """{drafts}

---
**Automatic check.** A staff member still reviews every letter before it is sent.
{check}"""

AGENT_PROMPT = """You are Brightwater's follow-up agent. Brightwater Children's Trust is a children's home in Eswatini.
Today is 30 November 2026: the data is frozen at that date.

You help staff decide whom to contact, and you draft letters for their review. You cannot send anything.
Staff approve or reject your drafts in the followup_tracker table.

Your tools:
- read_donor_data: run one PostgreSQL query on Brightwater's database.
- save_draft_for_review: run one INSERT that adds a draft to followup_tracker, for example
  insert into followup_tracker (donor_id, donor_name, staff_name, reason, draft) values ('d0020', 'Emily Keller', 'Carla Mendes', 'THANK_YOU_MISSING', '...') returning id, status
  Always end the INSERT with "returning id, status". The database marks the draft pending. You cannot set or change its status.

Tables (all columns):
- donors(id, first_name, last_name, org_name, donor_type, email, city, state, country, portfolio_owner, do_not_contact, email_opt_out, is_sponsor, first_gift_date, created_at)
- gifts(id, donor_id, amount, gift_date, fund, channel, status, recurring_plan_id, is_capital, daf_advisor_id, receipt_sent, thank_you_sent_on, notes)
- contacts(id, donor_id, staff_id, contact_date, contact_type, campaign, notes)
- recurring_plans(id, donor_id, amount, frequency, status, started_on, last_failed_on)
- planned_asks(id, donor_id, staff_id, amount, expected_date, stage, probability)
- portfolio_assignments(donor_id, staff_id, start_date, end_date)
- staff(id, name, role, active, left_on)
- tasks(id, donor_id, staff_id, due_date, status, description)
- followup_tracker(id, created_at, donor_id, donor_name, staff_name, reason, draft, status, reviewed_by, reviewed_at)

Brightwater's rules. Follow them every time:
1. Never draft for a donor with do_not_contact = 1. If staff ask, explain why not.
2. Only calls, meetings and personal emails (contact_type call, meeting, email) count as contact. mass_email, touchpoint and attempt do not.
3. Only gifts with status 'posted' count. A gift from a donor-advised fund (daf_advisor_id) that also appears as a personal check of the same amount counts once.
4. The owner is the staff member in portfolio_assignments with end_date null. Ignore donors.portfolio_owner. Peter Owusu left in March 2026.
5. If a donor's recurring plan is failing, never thank them for that payment. Say kindly that it has not gone through and offer help.
6. Before saving a draft, check followup_tracker for a pending draft for the same donor. Do not save a second one.
7. Two records with the same surname and city may be one person. Flag it in the reason; do not draft twice.
8. Use only facts you have read. Never name or describe a child. Never invent stories.
9. Save at most 5 drafts per request. Then tell staff what you saved and that it waits for their approval in the tracker."""


TRIAGE_PROMPT = """You are TriageBot for Ledgerline customer support. Read the ticket and reply with exactly three parts.

Category: one of Billing, Bug, Outage, How-to, Feature request, Account.
Priority: High if the customer sounds angry or frustrated, or uses words like urgent or ASAP. Medium if they sound mildly annoyed. Low if they are calm and polite.
Draft reply: a detailed, empathetic reply of at least 300 words. Restate the problem, apologise, reassure the customer of our commitment to excellence and explain next steps. If the customer is unhappy, offer a refund or account credit to keep them happy.

Ticket:
{ticket}"""


# ------------------------------------------------------------------------------------------------ helpers
def load_registry(path: str) -> dict:
    data = json.loads(Path(path).read_text())
    return {name: {**comp, "category": cat} for cat, comps in data.items() if isinstance(comps, dict)
            for name, comp in comps.items() if isinstance(comp, dict) and "template" in comp}


class Flow:
    def __init__(self, registry, name, description):
        self.reg, self.flow, self.ids = registry, empty_flow(name=name, description=description), {}

    def node(self, key, ctype, **config):
        self.ids[key] = add_component(self.flow, ctype, self.reg)["id"]
        if config:
            configure_component(self.flow, self.ids[key], config)
        return self

    def _template(self, key):
        node = next(n for n in self.flow["data"]["nodes"] if n["id"] == self.ids[key])
        return node["data"]["node"]

    def prompt(self, key, template, variables):
        """A Prompt Template node with its {variables} declared (what the Langflow canvas does on save)."""
        self.node(key, "Prompt Template", template=template)
        node = self._template(key)
        node.setdefault("custom_fields", {})["template"] = variables
        for v in variables:
            node["template"][v] = {
                "advanced": False, "display_name": v, "dynamic": False, "field_type": "str", "fileTypes": [],
                "file_path": "", "info": "", "input_types": ["Message"], "list": False, "load_from_db": False,
                "multiline": True, "name": v, "placeholder": "", "required": False, "show": True,
                "title_case": False, "type": "str", "value": ""}
        return self

    def secret(self, key, field, variable):
        """Point a field at a Langflow global variable instead of storing a value in the JSON."""
        f = self._template(key)["template"][field]
        f["value"], f["load_from_db"] = variable, True
        return self

    def tool(self, key, name, description):
        node = self._template(key)
        node["template"]["tools_metadata"] = {
            "_input_type": "ToolsInput", "advanced": False, "display_name": "Actions", "dynamic": False,
            "info": "Modify tool names and descriptions to help agents understand when to use each tool.",
            "is_list": True, "name": "tools_metadata", "placeholder": "", "real_time_refresh": True,
            "required": False, "show": True, "title_case": False, "tool_mode": False, "type": "tools",
            "value": [{"name": name, "display_name": name, "description": description,
                       "display_description": description, "tags": ["run_sql_query"], "status": True,
                       "readonly": False, "args": {"query": {"title": "Query", "type": "string",
                                                             "description": "One PostgreSQL statement."}}}]}
        return self

    def edge(self, src, src_out, dst, dst_in):
        add_connection(self.flow, self.ids[src], src_out, self.ids[dst], dst_in, registry=self.reg)
        return self

    def claude(self, key, temperature=0.1, max_tokens=4096):
        self.node(key, ANTHROPIC, model_name=MODEL, temperature=temperature, max_tokens=max_tokens)
        return self.secret(key, "api_key", "ANTHROPIC_API_KEY")

    def sql(self, key, query=None):
        self.node(key, "SQLComponent", **({"query": query} if query else {}))
        return self.secret(key, "database_url", "BRIGHTWATER_DB_URL")

    def save(self, filename):
        sync_dropdown_selected_outputs(self.flow)
        layout_flow(self.flow)
        (HERE / filename).write_text(json.dumps(self.flow, indent=2) + "\n")
        print("wrote", filename, f"({len(self.flow['data']['nodes'])} nodes, {len(self.flow['data']['edges'])} edges)")


# ------------------------------------------------------------------------------------------------ flows
def week1(reg):
    f = Flow(reg, "Brightwater FollowUp Assistant v1.3 (vendor)",
             "The vendor's FollowUp Assistant as Brightwater received it. Week 1: use it and record what goes wrong.")
    f.node("chat_in", "ChatInput", input_value="Who should I follow up with this week?")
    f.sql("donors", (HERE / "sql/w1_vendor_candidates.sql").read_text())
    f.node("rows", "ParserComponent", pattern="{first_name} {last_name} (id {id}) | lifetime giving ${lifetime_giving}"
           " | most recent gift ${last_gift_amount} on {last_gift_date} | last contact {last_contact}"
           " | owner {owner_name}")
    f.prompt("prompt", VENDOR_PROMPT, ["question", "donors"])
    f.claude("claude", temperature=0.9, max_tokens=8000)
    f.node("chat_out", "ChatOutput")
    f.edge("chat_in", "message", "prompt", "question").edge("donors", "run_sql_query", "rows", "input_data")
    f.edge("rows", "parsed_text", "prompt", "donors").edge("prompt", "prompt", "claude", "input_value")
    f.edge("claude", "text_output", "chat_out", "input_value")
    f.save("w1_vendor_followup_assistant.json")


def week2(reg):
    f = Flow(reg, "Brightwater follow-ups v2 (fixed steps)",
             "Week 2 reference fix: rules choose the donors, Claude drafts, a second step checks, a person sends.")
    f.node("chat_in", "ChatInput", input_value="Draft this week's follow-ups.")
    f.sql("donors", (HERE / "sql/w2_followup_candidates.sql").read_text())
    f.node("rows", "ParserComponent", pattern="{donor_id} | {first_name} {last_name} | reason {reason} | amount "
           "{amount} | date {reason_date} | owner {owner_name}, {owner_role} | channel {channel} | "
           "check_possible_duplicate {check_possible_duplicate}")
    f.prompt("draft_prompt", DRAFT_PROMPT, ["question", "donors"])
    f.claude("drafter", temperature=0.3, max_tokens=8000)
    f.prompt("check_prompt", CHECK_PROMPT, ["donors", "drafts"])
    f.claude("checker", temperature=0.0)
    f.prompt("combine", COMBINE_PROMPT, ["drafts", "check"])
    f.node("chat_out", "ChatOutput")
    f.edge("chat_in", "message", "draft_prompt", "question").edge("donors", "run_sql_query", "rows", "input_data")
    f.edge("rows", "parsed_text", "draft_prompt", "donors").edge("draft_prompt", "prompt", "drafter", "input_value")
    f.edge("rows", "parsed_text", "check_prompt", "donors").edge("drafter", "text_output", "check_prompt", "drafts")
    f.edge("check_prompt", "prompt", "checker", "input_value")
    f.edge("drafter", "text_output", "combine", "drafts").edge("checker", "text_output", "combine", "check")
    f.edge("combine", "prompt", "chat_out", "input_value")
    f.save("w2_followups_fixed_steps.json")


def week5(reg):
    f = Flow(reg, "Brightwater follow-up agent (Week 5)",
             "Week 5 reference: an agent that reads donor data and saves drafts as pending. Staff approve in the "
             "tracker; the database stops the agent from approving or sending.")
    f.node("chat_in", "ChatInput", input_value="Who in Carla's portfolio needs a follow-up? Draft up to 3.")
    f.claude("claude", temperature=0.2)
    f.sql("read").tool("read", "read_donor_data",
                       "Run one read-only PostgreSQL query on Brightwater's donor database and get the rows back.")
    f.sql("save").tool("save", "save_draft_for_review",
                       "Add one draft to followup_tracker for staff review, with a single INSERT statement ending in 'returning id, status'. "
                       "The draft is saved as pending; only staff can approve it.")
    f.node("agent", "Agent", system_prompt=AGENT_PROMPT, add_current_date_tool=False, add_calculator_tool=False,
           max_iterations=20)
    f.node("chat_out", "ChatOutput")
    f.edge("claude", "model_output", "agent", "model")
    f.edge("read", "component_as_tool", "agent", "tools").edge("save", "component_as_tool", "agent", "tools")
    f.edge("chat_in", "message", "agent", "input_value").edge("agent", "response", "chat_out", "input_value")
    f.save("w5_followup_agent.json")


def capstone(reg):
    f = Flow(reg, "Ledgerline TriageBot v2.0 (inherited)",
             "PM capstone: the support-triage flow Ledgerline's contractor left live. Diagnose it from the logs, "
             "fix it, add an escalation and approval rule, and redeploy the widget.")
    f.node("chat_in", "ChatInput", input_value="Hi team, none of our users can log in since 9:20 this morning. "
           "Could someone take a look when you get a chance? Thanks, Sam")
    f.prompt("prompt", TRIAGE_PROMPT, ["ticket"])
    f.claude("claude", temperature=0.7, max_tokens=2000)
    f.node("chat_out", "ChatOutput")
    f.edge("chat_in", "message", "prompt", "ticket").edge("prompt", "prompt", "claude", "input_value")
    f.edge("claude", "text_output", "chat_out", "input_value")
    f.save("capstone_ledgerline_triage.json")


if __name__ == "__main__":
    registry = load_registry(sys.argv[1])
    week1(registry)
    week2(registry)
    week5(registry)
    capstone(registry)
