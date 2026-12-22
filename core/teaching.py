"""How each milestone shown in the demo is taught: JHU lecture chunks and GL hands-on demos.

Source: the master sheet shared with JHU (Faculty Lectures and Hands-on columns), 22 Dec 2026.
C<week>.<n> = JHU core chunk, S<week>-FS / S<week>-PM = JHU track segment, D<n> = GL hands-on demo.
"""
import streamlit as st

# page key -> (milestone in one line, [(what you see on this page, JHU lecture, GL hands-on demo)])
TEACHING = {
    "fs1": ("Week 1 milestone: interview the client, deploy the vendor app unchanged, log its defects with evidence, "
            "write the discovery brief.", [
        ("The Luke Harmon interview", "C1.3 Discovery; C1.5 From vague ask to problem statement",
         "D1 Preparing a stakeholder interview (two exchanges with the Luke persona)"),
        ("The vendor app, deployed as-is", "C1.1 The FDE role and the engagement lifecycle",
         "D2 Deploying an inherited app"),
        ("Karen Ridley, \"little Sipho\" and the other defects",
         "C1.2 What agents can and can't do; C1.4 Assessing a system you inherited",
         "D3 Logging a defect with evidence (on the demo defect only)"),
        ("Duplicates and odd data behind the list", "S1-FS Reading code and data with Claude Code",
         "D4 Mapping a repo and profiling data with Claude Code"),
    ]),
    "fs2": ("Weeks 2-3 milestone: fix defects 1-8 with a test each, build the workflow (rules, drafting, schema check, "
            "review queue), deploy it, then run UAT and ship v1.1.", [
        ("Rules pick the donors and the reason", "C2.3 Workflow or agent: the lowest level of autonomy",
         "W2 D2 A business rule in code"),
        ("Defects fixed before anything new is built", "C2.4 Fix before you rebuild",
         "W2 D1 Fixing an inherited defect with a test"),
        ("Claude drafts, code checks, one retry", "S2-FS Workflow patterns in code",
         "W2 D3 Schema validation and retry"),
        ("Approve, edit or reject in the review queue", "S2-FS (a human review queue as a step); C3.5 UAT and feedback loops",
         "W2 D4 Wiring the review screen and deploying; W3 D2 In-app feedback"),
    ]),
    "fs3": ("Weeks 3-4 milestone: cost model from real token logs, value case, adoption dashboard and drop-off, "
            "handoff pack.", [
        ("Cost per letter", "C3.2 Cost modeling; S3-FS Costing and feedback in code",
         "W3 D1 Cost per draft from the token log"),
        ("Monthly projection and staff time saved", "C3.1 Value beyond savings; C4.3 Measuring value",
         "W3 D4 A value line you can defend"),
        ("Who is really using it", "C4.2 Adoption metrics and drop-off; C4.4 Trust in AI output; S4-FS Instrumenting usage",
         "W4 D1 Logging one adoption event; W4 D2 A funnel query"),
    ]),
    "fs4": ("Week 6 milestone: diagnose and fix the contractor's MCP server, connect the board view to it, build the "
            "drill-down node, deploy.", [
        ("Code fetches and computes; Claude only summarises", "C6.1 Deterministic agents",
         "D3 A bounded tool-choice node in LangGraph"),
        ("Numbers pulled from the CRM and ledger", "C6.2 MCP explained; C6.5 Tool design; S6-FS LangGraph and MCP in code",
         "D1 A minimal MCP server; D4 Deploying an MCP server"),
        ("The forecast as a low-high range", "C6.3 Connecting to client systems (simple forecasts and uncertainty)",
         "D5 Check your work (expected board numbers)"),
        ("(Course build) the contractor's server duplicates on retry", "C6.4 Permissions, retries and safe repeat calls",
         "D2 Retries and safe repeat calls"),
    ]),
    "fs5": ("Week 8 milestone: build and deploy the read-only next-best-action agent, trace it, add the eval set and "
            "release gate, fix one issue found in the traces.", [
        ("The agent picks its own tools", "C8.1 Autonomous agents and how they fail; S8-FS Agent SDK",
         "D1 A minimal Agent SDK agent"),
        ("The tool-call log", "C8.2 Observability; C8.4 Root cause and proving the fix",
         "D2 Tracing in Langfuse; D4 Finding a loop in a trace"),
        ("Evals and the release gate", "C8.3 Continuous evaluation and release gates",
         "D3 An eval with a source-of-truth check"),
    ]),
    "fs6": ("Week 9 milestone: diagnose the volunteer's pipeline, record the autonomy decision, add consent gate, "
            "redaction, photo checks, review queue and audit log; write the runbook and handover.", [
        ("The volunteer's unsafe preview", "C9.1 Choosing autonomy from evidence",
         "D1 Reading a pipeline you did not build (shown on the Week 2 workflow)"),
        ("Consent, redaction and photo rules", "C9.2 Sensitive and children's data",
         "D2 Images as input; D3 Consent gate and audit log"),
        ("Staff review and the audit log", "C9.3 Audit and compliance mapping; S9-FS Governance in code",
         "D3 Consent gate and audit log"),
        ("(Course build) runbook and handover pack", "C9.4 Incidents and handover", "D4 Runbook and handover templates"),
    ]),
    "pm1": ("Week 1 milestone: interview the client, test the vendor's agent and write the defect list in plain "
            "language, map and prioritise both asks.", [
        ("The Luke Harmon interview", "C1.3 Discovery; C1.5 From vague ask to problem statement",
         "D1 Preparing a stakeholder interview (shared with Full Stack)"),
        ("The vendor flow's letters", "C1.2 What agents can and can't do; C1.4 Assessing a system you inherited",
         "D2 Testing an agent and logging a defect (on the demo defect only)"),
        ("The defect list in business terms", "S1-PM Testing an agent's behaviour as a non-engineer",
         "D3 Synthesizing interviews with Claude; D4 Mapping a workflow"),
    ]),
    "pm2": ("Weeks 2-4 milestone: deploy your own Langflow, fix defects 1-7, rebuild as fixed steps with a check step, "
            "pass the 10 cases, publish safely; then the value case, UAT, adoption report and handoff.", [
        ("Rules choose who and why", "C2.3 Workflow or agent: the lowest level of autonomy",
         "W2 D3 A rule as a fixed step"),
        ("Vendor letter blocked, fixed letter passes", "C2.4 Fix before you rebuild; S2-PM Fixed steps in Langflow",
         "W2 D2 Fixing a defect with Claude's help; W2 D4 Testing on cases"),
        ("A person sends; a chat page for staff", "S2-PM (publishing a public chat safely)",
         "W2 D1 Deploying your own Langflow; W2 D5 Publishing safely"),
        ("Value numbers", "C3.1 Value beyond savings; C3.2 Cost modeling; S3-PM Costing from real usage",
         "W3 D1 Cost per draft; W3 D2 A value line you can defend"),
        ("(Course build) adoption and handoff", "C4.2 Adoption metrics; C4.5 Handoff; S4-PM Reading usage data",
         "W4 D1 Analyzing usage data; W4 D2 Finding drop-off; W4 D4 The handoff pack"),
    ]),
    "pm3": ("Week 5A milestone: from the starter, add the read and write tools, write the instructions, save drafts as "
            "pending, pass the 10 cases, redeploy.", [
        ("An agent with two tools", "C6.1 Deterministic agents; C6.3 Connecting to client systems (read vs. write)",
         "D1 Giving an agent a read tool"),
        ("Pending drafts; \"permission denied\" on approve", "S5-PM From workflow to agent in Langflow (the approval pattern)",
         "D2 The approval pattern (on a demo table)"),
        ("Tested on 10 cases before redeploying", "C7.1-C7.3 What engineering must prove (regression, guardrails, red-teaming)",
         "D3 Testing an agent on cases"),
    ]),
    "pm4": ("Week 5B milestone: read the live pipeline's run logs and write the production-readiness review.", [
        ("Run-log numbers and open incidents", "C8.1 How autonomous agents fail; C8.2 Observability; S5-PM (reading run logs)",
         "D4 Reading run logs (on one healthy run)"),
        ("Children's details in the updates", "C9.2 Sensitive and children's data", "D5 Review checklist"),
        ("What engineering must prove; who owns incidents", "C9.1 Choosing autonomy from evidence; C9.4 Incidents and handover",
         "D5 Review checklist"),
    ]),
    "pm5": ("Capstone: no new lectures. Learners revisit three chunks and apply everything to a new client.", [
        ("Diagnose the triage flow from its logs", "C1.4 Assessing a system you inherited (revisited)", "Capstone kit set-up (15 min)"),
        ("Value case from the log numbers", "C3.1 Value beyond savings (revisited)", "Templates from Weeks 1-5"),
        ("Refunds go to a person; autonomy recommendation", "C9.1 Choosing autonomy from evidence (revisited)",
         "Approach clinic (live mentor session)"),
    ]),
}


def how_taught(key: str):
    """Show which lectures and hands-on demos prepare learners for the milestone on this page."""
    milestone, rows = TEACHING[key]
    with st.expander("Built backwards: how this milestone is taught (JHU lectures and GL hands-on)"):
        st.write(milestone)
        st.markdown("| On this page | JHU lecture (concept) | GL hands-on demo (technique) |\n|---|---|---|\n"
                    + "".join(f"| {a} | {b} | {c} |\n" for a, b, c in rows))
        st.caption("C = JHU core chunk shared by both tracks (Weeks 1-4), S = JHU track segment, D = GL hands-on demo, "
                   "W = week. Demos teach a technique on a small slice; learners then build the milestone themselves "
                   "in project time. Source: the master sheet shared with JHU.")
