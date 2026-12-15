# Brightwater persona chat

A text chat where learners interview Brightwater staff. GL hosts one copy (Streamlit Community Cloud,
GL's Claude key with a spend cap). Agreed design (Dec 14): text first, voice later if budget allows;
mentors still play the high-stakes conversation live in MLS.

| Persona | Used in | Sheet |
|---|---|---|
| Luke Harmon, Executive Director | Week 1 scoping interview, both tracks (graded transcript) | `luke_harmon.md` |

Planned next, for practice time: the board treasurer (Week 3), Ben Adeyemi or Grace Liu (Week 4), and
the child-protection lead (FS Week 9, PM Week 5). Add a sheet with the same sections and it appears
in the app.

How a sheet works: "Says freely" answers any reasonable question; "Reveals only when asked" needs a
specific follow-up, which is what makes discovery a skill; "Does not know" makes the persona redirect
instead of inventing numbers. Every fact must match the seeded data.

Run locally: `streamlit run personas/app.py` (offline without a key: labelled stand-in replies).
Each call is logged to `llm_calls` with component `persona_chat`, so GL can see cost per learner.

Before the pilot: run 10 interviews (good and poor interviewers) with a live key and check that Luke
never volunteers the "only when asked" items to vague questions and never invents a number.
