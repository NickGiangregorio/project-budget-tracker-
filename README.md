# Project Budget Tracker

## The Plan

A project manager at BabsonAI Labs will use this to check whether a project is on budget; outside this course, I'll have a friend who manages a small team's budget at their own job try it. They pick a project from a dropdown and see its budget, what's been spent so far by category, and how much is left, plus a short written summary of whether it's on track. One table holds real data: `gpu_price`, the hourly GPU rental rates (GPU type, VRAM, price per GPU-hour) from Lambda Cloud's public pricing page (https://lambda.com/instances). `db/make_gpu_prices.py` downloads this table itself (it does not use pasted-in numbers); I last ran it on December 7, 2026, and it keeps only the "1x GPU per instance" tab, since that's the smallest instance a small team would rent and it has one row per GPU type. The answer comes from at least two tables: `project` (budget) and `expense` (actual spending), joined on `project_id`, so I can compare budget to spend per project; `expense` rows in the "GPU cloud" category are also compared against `gpu_price` to show how many GPU-hours that spending equals at today's market rates. After the query totals the budget, spend and GPU-hours, the AI reads just those numbers and writes a short plain-English paragraph saying whether the project is on or off track and what's driving it.

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. Copy `.env.example` to `.env` and add your own `OPENROUTER_API_KEY` (needed for the AI summary in `app.py`; the dropdown, budget and spend tables all work without it).
4. `uv run marimo run app.py`
