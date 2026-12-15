# PM hands-on demos (GL video production)

Each week's GL hands-on is a set of short technique demos placed between the faculty chunks (see the
master sheet's Hands-on column). **A demo never touches a graded defect, the child-update logs' planted
problems, or the full deliverable.**

| Week | Demo | Material |
|---|---|---|
| 1 | D1 Preparing a stakeholder interview | Persona chat (`personas/` in the Full Stack reference build); shared with Full Stack |
| 1 | D2 Logging a defect | The demo defect: the vendor flow's temperature is 0.9, so the same request gives a different letter every run. This is the temperature part of defect 8; the structural part (one prompt, no check step) stays graded |
| 2 | D1 Deploying your own Langflow | `deploy/cloud-run-supabase.md` |
| 2 | D2 Fixing a defect with Claude's help | Same demo defect: Claude explains the vendor flow, the temperature goes down, re-run |
| 2 | D3 A rule as a fixed step | A major-donor threshold as a SQL filter instead of a prompt instruction, on the starter flow's query |
| 2 | D4, D5 Testing on cases; publishing safely | `checks/w2_cases.csv` (cases 1-2 only); `widget-proxy/` |
| 5 | D1, D2 A read tool; the approval pattern | `demo_notes.sql`: a demo table and a `demo_reader` login that can read and add pending rows but cannot approve. Not the follow-up tracker |
| 5 | D3 Testing an agent on cases | `checks/w5_cases.csv` (cases 1-2 only) |
| 5 | D4 Reading run logs | One healthy run from `week5-child-updates/child_update_runs.csv`, not an incident |
