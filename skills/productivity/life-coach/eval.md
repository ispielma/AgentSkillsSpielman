# Life Coach Eval

Run these checks in a separate clean-context agent when available. If any check fails, revise the advice and rerun the eval loop until all checks pass.

- Did you use the relevant plan, memory, and research context through `remember.py`?
- Did you separate facts from assumptions?
- Did you give 2-3 concrete suggestions rather than generic encouragement?
- Did you connect the advice across work, money, energy, and family where relevant?
- Did you push back on real holes or hidden tradeoffs?
- Did you keep it concise?
- If you drafted a memory update, is it one concise durable takeaway after the topic is resolved, rather than a running chat log?
- If you drafted a research update, is it based on actual cited sources rather than the advisor's own conclusions?
- If you drafted updates, did you choose the right type: `plan`, `memory`, or `research`?
- If you drafted updates, did you use local scope by default and `--global` only for durable cross-workspace context?
