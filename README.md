# Project Budget Tracker

## The Plan

A project manager at BabsonAI Labs will use this to check whether a project is on budget; outside this course, I'll have a friend who manages a small team's budget at their own job try it. They pick a project from a dropdown and see its budget, what's been spent so far by category, and how much is left, plus a short written summary of whether it's on track. One table holds real data: `gpu_price`, the hourly GPU rental rates (GPU type, VRAM, price per GPU-hour) from Lambda Cloud's public pricing page (https://lambda.com/instances). `db/make_gpu_prices.py` downloads this table itself (it does not use pasted-in numbers); I last ran it on December 7, 2026, and it keeps only the "1x GPU per instance" tab, since that's the smallest instance a small team would rent and it has one row per GPU type. The answer comes from at least two tables: `project` (budget) and `expense` (actual spending), joined on `project_id`, so I can compare budget to spend per project; `expense` rows in the "GPU cloud" category are also compared against `gpu_price` to show how many GPU-hours that spending equals at today's market rates. After the query totals the budget, spend and GPU-hours, the AI reads just those numbers and writes a short plain-English paragraph saying whether the project is on or off track and what's driving it. A second, separate AI button reads the same budget/spend/category numbers and recommends what to do next: which category could take on more of the remaining budget, or which category to cut back on first if the project is at or over budget.

## How to use it

**Live link:** https://project-budget-tracker.onrender.com/ (it's on Render's free plan, so if nobody
has opened it in a while the first visit takes a few seconds to wake up).

**Repository:** https://github.com/NickGiangregorio/project-budget-tracker-

Walkthrough video: https://babson.webex.com/recordingservice/sites/babson/recording/529ac134d4fb40f0a8f6a8a3d3633681/playback

This is for a project manager who needs a quick, plain-English read on whether a project is on
budget: pick a project from the dropdown and see its budget, what's been spent by category, how
much is left, and a short AI-written paragraph on whether it's on track.

If the Render link is ever down, run it locally instead:

1. Open this folder in a terminal.
2. `uv sync`
3. Copy `.env.example` to `.env` and add your own `OPENROUTER_API_KEY` (needed for the AI summary in `app.py`; the dropdown, budget and spend tables all work without it).
4. `uv run marimo run app.py`

## The person who tried it

My siblings tried it. They went through every project in the dropdown, one at a time, and clicked
"Write the AI summary" for each one, specifically to check whether the AI's paragraph matched what
the budget, spend and category numbers on screen actually showed — for example, whether a project
the AI called "on track" really did have most of its budget left, and whether one it called
"off track" really was close to running out. Everything they checked lined up, which is itself a
form of verification: it told me the AI step isn't just writing a plausible-sounding paragraph, it's
reading the numbers it was handed correctly.

## How I know these numbers are right

The "Spent so far" number for a project comes from a SQL `sum()` inside the join (see the next
section). To check that `sum()` isn't quietly wrong, [a separate cell in `app.py`](app.py#L224)
pulls back every raw `expense.amount` row for that same project and adds them up itself with a
plain Python `for` loop. [The cell right after it](app.py#L236)
compares the loop's total to the SQL total and shows a ✅ if they match or a ❌ if they don't. This
check runs automatically every time you pick a project — it isn't something you have to run
separately.

## Your SQL join and your AI step

**The SQL join** — [`app.py`, lines 138–158](app.py#L138):

```sql
SELECT
    p.name,
    coalesce(p.client_name, 'internal') AS client_name,
    p.category,
    p.status,
    CAST(p.budget AS DOUBLE) AS budget,
    CAST(coalesce(sum(e.amount), 0) AS DOUBLE) AS total_spent
FROM project p
LEFT JOIN expense e ON e.project_id = p.project_id
WHERE p.project_id = ?
GROUP BY p.name, p.client_name, p.category, p.status, p.budget
```

`project` and `expense` only share one column, `project_id`, so that's what I join them on. I used
a `LEFT JOIN` instead of a plain `JOIN` on purpose: some projects are still "planned" and have zero
expense rows yet, and a plain `JOIN` would silently drop them from the result instead of showing
them with $0 spent. `GROUP BY` then collapses every expense row for that project back down into
one summary row, and `sum(e.amount)` is what actually adds up all the dollars. The `?` is the
project the person picked in the dropdown — it's passed in as a parameter, never pasted into the
SQL text.

**The AI step** — [`app.py`, starting at line 335](app.py#L335):

Once the budget, spend, remaining, category totals and GPU-hours are already computed from the SQL
above, this step builds a plain-text prompt containing only those numbers (never the raw database
rows) and sends it to an AI model through OpenRouter, asking for a short paragraph on whether the
project is on track and why. The product needs this step because a table of numbers doesn't say
on its own whether $244,515.68 of $258,186.25 spent is fine or alarming — the AI turns that into a
plain sentence a non-technical project manager can read in a few seconds instead of doing the
percentage math themselves. It only runs when the person clicks the "Write the AI summary" button,
not automatically, so it doesn't send a request every time the dropdown changes.

## The verification question

> Pick one piece of AI output you did not accept as-is. What did it give you, what did you change,
> and how did you know?

The first several models I tried for the AI step (OpenAI, Anthropic, Google, and a few generic
DeepSeek model names) weren't AI *output* I rejected for being wrong — they didn't give me any
output at all. OpenRouter kept returning an error saying the model or provider was "blocked by
guardrail," because this course's shared OpenRouter key only allows one specific model. Once I
switched to the right one (`deepseek/deepseek-v4.1-flash-1017`, which the Canvas page named), I
got a different bad output: the AI call would "succeed" but come back with an empty summary,
because that model spends part of its token budget "thinking" before it writes an answer, and it
was running out of tokens before it got to the actual paragraph. I knew because the raw API
response showed `"content": null` and `"finish_reason": "length"` — not a real answer, just a cut
off. I changed the request to ask for less internal "thinking" (`"reasoning": {"effort": "low"}`)
and raised `max_tokens` to 900, after which the response consistently had a real paragraph in
`content` with `"finish_reason": "stop"`. That fix is in the commit that added `app.py` (see the
`requests.post(...)` call [around line 386](app.py#L386)), and I also left a plain-English
fallback message in the code in case it ever comes back empty again.

## Going further

I added a sixth section to the notebook — ["Compare All Projects"](app.py#L531)
— that runs the same `project`/`expense` join as above, but grouped by every project instead of
filtered down to the one picked in the dropdown. It shows a sortable table and a bar chart of every
project's percent of budget spent, so instead of clicking through projects one at a time to find
the risky ones, you can see all of them ranked at once (the chart I tested locally showed one
project at roughly 480% of its budget spent, which immediately stands out next to ones still near
0%).
