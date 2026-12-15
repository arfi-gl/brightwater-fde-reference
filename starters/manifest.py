"""What each week's learner starter contains.

A starter is the reference build up to the end of the previous week, plus this week's files with
the parts learners build replaced by stubs. It never contains instructor/ or later weeks' code.

Keys per week:
  include     paths copied from the reference build (files or folders)
  stubs       {file: {function: hint}}; the function keeps its signature and docstring, and its
              body becomes `raise NotImplementedError("TODO (Week N): hint")`
  blank       {file: {CONSTANT: hint}}; a module-level constant becomes a TODO string
  copy_as     {destination: source}; e.g. the fixed MCP server starts as a copy of the broken one
  templates   {destination: file in starters/templates}
  checks      test files from tests/ that become the learner's self-check (checks/)
  checks_after_diagnosis
              True where diagnosis is graded separately: GL releases the self-check only after
              the diagnosis is submitted, because the checks name what is wrong
"""

COMMON = ["bw", "data", "mock_api", ".env.example", ".gitignore", ".dockerignore", "requirements.txt"]

W2_FILES = ["week02_workflow", "service.py"]
W34_FILES = ["week03_04_value_adoption"]
W6_FILES = ["week06_board_agent"]
W7_FILES = ["week07_ship", "Dockerfile", "render.yaml", ".github"]
W8_FILES = ["week08_nba_agent", "evals"]

WEEKS = {
    1: {
        "title": "Becoming an FDE",
        "include": ["week01_vendor_followup", "render.yaml"],
        "checks": ["tests/test_vendor_defects.py"],
        "brief": "Interview Luke Harmon in the persona chat before you open the vendor app. Then deploy "
                 "week01_vendor_followup unchanged, use it, read it with Claude Code, profile the data and "
                 "log its defects with evidence. The self-check only confirms your copy runs and is seeded.",
    },
    2: {
        "title": "From Problem to Prototype",
        "include": ["week01_vendor_followup", *W2_FILES],
        "stubs": {
            "week02_workflow/selection.py": {
                "canonical_map": "map duplicate donor records onto one person",
                "current_owner": "find each donor's current portfolio owner",
                "clean_gifts": "return only gifts that should count",
                "select_candidates": "apply the selection rules (MAJOR_DONOR_MIN is already a named rule)",
            },
            "week02_workflow/drafting.py": {
                "validate": "check a draft against the verified facts; return a list of problems",
            },
            "week02_workflow/pipeline.py": {
                "run": "select -> draft -> validate (retry once with the problems as feedback) -> queue",
                "review": "approve, edit or reject a queued draft; nothing is sent before this",
            },
        },
        "templates": {"tests/test_my_fixes.py": "my_fixes_template.py"},
        "checks": ["tests/test_selection.py", "tests/test_validation.py", "tests/test_workflow_api.py"],
        "brief": "Fix the vendor defects with a test for each (tests/test_my_fixes.py), then finish the "
                 "workflow in week02_workflow/: selection rules, the schema check and retry, and the review "
                 "queue. The review screen (review_app.py) and the API (api.py) are supplied.",
    },
    3: {
        "title": "Making the Case and Shipping It",
        "include": ["week01_vendor_followup", *W2_FILES, *W34_FILES],
        "exclude": ["week03_04_value_adoption/dashboard.py", "week03_04_value_adoption/adoption.py"],
        "stubs": {
            "week03_04_value_adoption/cost_model.py": {
                "compute": "cost per sent letter from llm_calls and drafts, plus the value lines",
            },
        },
        "checks": ["tests/test_value_case.py"],
        "brief": "Build the cost model from your own usage log (cost_model.compute), run UAT with "
                 "traffic_sim.py (cost cap on), add the feedback reason to the review screen and ship v1.1.",
    },
    4: {
        "title": "Making It Stick",
        "include": ["week01_vendor_followup", *W2_FILES, *W34_FILES],
        "stubs": {
            "week03_04_value_adoption/adoption.py": {
                "adoption_summary": "headline adoption metrics and the per-staff funnel",
            },
        },
        "templates": {"week03_04_value_adoption/dashboard.py": "week04_dashboard.py"},
        "checks": ["tests/test_value_case.py", "tests/test_adoption.py"],
        "brief": "Log the adoption events, implement adoption.adoption_summary, finish dashboard.py and "
                 "deploy it to Streamlit Community Cloud. Then find who stopped using the drafts and why.",
    },
    6: {
        "title": "Agents That Act",
        "include": ["week01_vendor_followup", *W2_FILES, *W34_FILES, *W6_FILES],
        "exclude": ["week06_board_agent/finance_mcp_server.py"],
        "copy_as": {"week06_board_agent/finance_mcp_server.py": "week06_board_agent/contractor_mcp_server.py"},
        "stubs": {
            "week06_board_agent/board_agent.py": {
                "_call_all": "call several MCP tools in one session and return their results by key",
                "_drill_down_tools": "list the drill-down tools the server offers, as Claude tool definitions",
                "drill_down": "call one drill-down tool through MCP",
                "explain": "the bounded node: Claude picks at most MAX_DRILL_DOWNS drill-down calls",
            },
        },
        "checks": ["tests/test_mcp_servers.py", "tests/test_board_numbers.py"],
        "checks_after_diagnosis": True,
        "brief": "Write up your diagnosis of contractor_mcp_server.py first. Then fix it in "
                 "finance_mcp_server.py (it starts as a copy), connect the board view to it and build the "
                 "drill-down node. The graph, fetch, forecast, check and narrate nodes are supplied.",
    },
    7: {
        "title": "Break It, Then Ship It",
        "include": ["week01_vendor_followup", *W2_FILES, *W34_FILES, *W6_FILES, *W7_FILES],
        "templates": {".github/workflows/ci.yml": "week07_ci.yml"},
        "checks": ["tests/test_ci_gate.py"],
        "brief": "Write the regression suite from the Week 1-2 defects, red-team the drafting step with "
                 "Promptfoo, then extend .github/workflows/ci.yml so Render deploys only when tests pass. "
                 "Finish with the rollback drill in week07_ship/README.md.",
    },
    8: {
        "title": "Find It, Fix It",
        "include": ["week01_vendor_followup", *W2_FILES, *W34_FILES, *W6_FILES, *W7_FILES, *W8_FILES],
        "blank": {"week08_nba_agent/agent.py": {"SYSTEM": "write the agent's system prompt"}},
        "stubs": {
            "week08_nba_agent/evals.py": {"build_cases": "eval cases built from known failures"},
            "week08_nba_agent/board_evals.py": {"evaluate": "board totals vs the ledger, and every number "
                                                            "in Claude's text traced to its inputs"},
        },
        "checks": ["tests/test_agents.py"],
        "brief": "Write the next-best-action agent's system prompt (the tools and the SDK scaffold are "
                 "supplied), trace both agents, build the eval sets and extend the release gate. Then find one "
                 "issue in your traces and fix it with before-and-after numbers.",
    },
    9: {
        "title": "Autonomy, Trust and Handover",
        "include": ["week01_vendor_followup", *W2_FILES, *W34_FILES, *W6_FILES, *W7_FILES, *W8_FILES,
                    "week09_child_updates"],
        "stubs": {
            "week09_child_updates/pipeline.py": {
                "audit": "write one audit row",
                "consent_gate": "decide whether this child and sponsor may get an update at all",
                "screen_notes": "remove what must never reach a sponsor before Claude sees it",
                "check_output": "check Claude's draft after it is written",
                "strip_location": "remove location data from a photo",
                "check_photo": "ask Claude whether a photo shows other children",
                "photo_step": "pick a photo that is consented, stripped and checked, or none",
                "run": "prepare updates into a staff review queue; nothing is sent",
                "review": "a named staff member approves, edits or rejects; edits are re-checked",
            },
        },
        "checks": ["tests/test_child_updates.py"],
        "checks_after_diagnosis": True,
        "brief": "Diagnose volunteer_pipeline.py and record your autonomy decision first. Then build the safe "
                 "version in pipeline.py (the review screen is supplied) and redeploy.",
    },
}
