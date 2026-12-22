import streamlit as st

from core.ui import persona_interview, screenshot, setup, table
from core.teaching import how_taught

setup("Test the vendor's flow", "PM track · Week 1 · Becoming an FDE",
      "PM learners open the vendor's FollowUp Assistant in Langflow and use it the way Brightwater staff would. "
      "They don't read code. They judge the system by how it behaves and write a defect list in business terms.")
how_taught("pm1")

persona_interview()

st.subheader("Then use the vendor's tool")
screenshot("pm_w1_canvas.png", "The vendor's flow: chat in, a database query, a formatter, one prompt, Claude, chat out.")

st.subheader("What staff see")
st.write('Asked "Who should I follow up with this week?", the flow returns a dozen friendly letters. They look fine '
         "until you read them closely.")
screenshot("pm_w1_playground_open.png", "Stored output from the 15 Dec reference run (Claude replaced by a stand-in "
           "that follows the vendor's prompt).")

st.subheader("What a good defect list finds")
table([
    {"What you can see": "Karen Ridley gets a letter", "Why it matters": "She asked not to be contacted"},
    {"What you can see": "Every letter says \"little Sipho now has new shoes\"",
     "Why it matters": "The prompt tells the model to invent a child: fabrication and a safeguarding risk"},
    {"What you can see": "\"Pat Hale\" has no signer", "Why it matters": "A duplicate of Patricia Hale's record, so her giving is split"},
    {"What you can see": "Lapsed major donors are missing", "Why it matters": "A November mass email reset everyone's outreach clock"},
    {"What you can see": "Totals look too high", "Why it matters": "Failed gifts and double-keyed fund grants are counted"},
    {"What you can see": "\"Thank you for your recent gift\" for a payment that bounced", "Why it matters": "Embarrassing and erodes trust"},
    {"What you can see": "Every letter asks the donor to double their gift", "Why it matters": "No rules, no check, no review"},
    {"What you can see": "Ask twice, get different letters", "Why it matters": "Temperature 0.9: nothing is repeatable"},
])
st.caption("The vendor flow has 8 planted defects. The same defects are planted in the Full Stack track's vendor app.")
