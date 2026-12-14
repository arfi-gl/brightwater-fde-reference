# Board view: numbers and forecast method (given to learners in Week 6)

Learners build the LangGraph graph and the MCP wiring; this method and `tests/test_board_numbers.py` are supplied, so the week is about the agent, not about inventing a forecast. As of date: 30 Nov 2026.

**Year to date.** Sum each `rev_*` ledger line from January to the as-of month, for actuals, budget and the same months last year. Variance vs budget = actual − budget; vs last year = actual ÷ last year − 1.

**Portfolios.** Posted receipts by current portfolio owner (open assignment), January to the as-of month, this year and last year, with capital gifts shown separately. Report the change with and without capital gifts, because one-off capital gifts distort a portfolio's trend.

**30/60/90-day receipts forecast.** For each window starting the day after the as-of date:

- *Recurring* = active monthly recurring total × days ÷ 30
- *Pipeline* = Σ amount × probability for open planned asks expected in the window
- *Baseline one-off* = last year's posted one-off receipts (not recurring, not capital) in the same window × growth, where growth = this year's YTD receipts excluding capital ÷ last year's
- **Expected** = recurring + pipeline + baseline
- **Low** = 0.95 × recurring + 0.5 × pipeline + 0.85 × baseline
- **High** = recurring + full amount of asks with probability ≥ 0.5 + 1.1 × baseline

Compare each window with finance's spreadsheet (cumulative receipts from its first month).

**Checks (in code, before Claude sees anything).** Block the report if the current year has no actuals, or if the as-of date is a month end and that month's actuals are missing (month-end close not done). Flag: budgeted capital with none received; any portfolio down more than 15%; finance's 30-day figure more than 10% above this model's high case; failing monthly sponsorships.

**Claude's part.** One bounded decision (the explain node): choose up to 3 drill-down tool calls to explain the flagged variances. Then a narrative that may only use the numbers it was given (checked by the Week 8 accuracy eval).
