"""The Project Budget Tracker product.

A project manager picks a project, sees its budget, what's been spent so
far by category, and how much is left, plus an AI-written paragraph on
whether it's on track.
"""

import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium", css_file="custom.css")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _():
    import duckdb

    return (duckdb,)


@app.cell
def _():
    import altair as alt
    import polars as pl

    return alt, pl


@app.cell
def _():
    import os

    import requests
    from dotenv import load_dotenv

    # load_dotenv() reads the .env file in this folder and copies its
    # key=value lines into this process's environment variables. Assigning
    # its True/False result to "_" (instead of leaving it bare) keeps marimo
    # from displaying that value as this cell's output.
    _ = load_dotenv()
    return os, requests


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Project Budget Tracker

    Pick a project below to see its budget, what's been spent so far by category, how much is
    left, and a short AI-written paragraph on whether it's on track.
    """)
    return


@app.cell
def _(mo):
    database = mo.notebook_dir() / "db" / "database.duckdb"
    return (database,)


@app.cell
def _(database, duckdb):
    def ask(sql, params=()):
        # Opens the database for reading only, runs one query with its
        # parameters plugged in safely for the "?" placeholders, and closes
        # the file again. Nothing the person picks ever gets pasted into the
        # SQL text itself.
        with duckdb.connect(database, read_only=True) as _con:
            return _con.execute(sql, params).pl()

    return (ask,)


@app.cell
def _(ask):
    projects = ask("""
        SELECT
            project_id,
            name,
            coalesce(client_name, 'internal') AS client_name,
            status
        FROM project
        ORDER BY name, project_id
    """)
    return (projects,)


@app.cell
def _(projects):
    # Two projects can share the same name (this company reuses names across
    # clients), so each dropdown label also shows the client, status and
    # project_id to tell them apart. The dropdown's value is still the plain
    # project_id number, which is what the queries below need.
    project_options = {}
    for _row in projects.iter_rows(named=True):
        _label = (
            _row["name"]
            + " — "
            + _row["client_name"]
            + " (id "
            + str(_row["project_id"])
            + ", "
            + _row["status"]
            + ")"
        )
        project_options[_label] = _row["project_id"]
    return (project_options,)


@app.cell
def _(mo, project_options):
    project_picker = mo.ui.dropdown(
        options=project_options,
        value=list(project_options.keys())[0],
        allow_select_none=False,
        searchable=True,
        label="Project",
    )
    mo.callout(project_picker, kind="neutral", title="Pick a project")
    return (project_picker,)


@app.cell
def _(ask, project_picker):
    _pid = project_picker.value
    project_rows_before = ask("SELECT count(*) AS n FROM project WHERE project_id = ?", [_pid])["n"][0]
    expense_rows_before = ask("SELECT count(*) AS n FROM expense WHERE project_id = ?", [_pid])["n"][0]
    return expense_rows_before, project_rows_before


@app.cell
def _(ask, project_picker):
    _pid = project_picker.value
    budget_vs_spend = ask(
        """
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
        """,
        [_pid],
    )
    return (budget_vs_spend,)


@app.cell
def _(budget_vs_spend, expense_rows_before, project_rows_before):
    joined_rows_after = len(budget_vs_spend)
    row_count_note = (
        f"**Row counts for this join:** before, `project` had {project_rows_before} matching row "
        f"and `expense` had {expense_rows_before} matching rows for this project; after joining on "
        f"`project_id` and grouping, the result has {joined_rows_after} row (one budget-vs-spend "
        "summary line)."
    )
    return (row_count_note,)


@app.cell
def _(budget_vs_spend):
    project_name = budget_vs_spend["name"][0]
    project_status = budget_vs_spend["status"][0]
    budget = budget_vs_spend["budget"][0]
    total_spent = budget_vs_spend["total_spent"][0]
    remaining = budget - total_spent
    if budget > 0:
        percent_spent = total_spent / budget * 100
    else:
        percent_spent = 0
    return (
        budget,
        percent_spent,
        project_name,
        project_status,
        remaining,
        total_spent,
    )


@app.cell
def _(
    budget,
    mo,
    percent_spent,
    project_name,
    project_status,
    remaining,
    row_count_note,
    total_spent,
):
    mo.callout(
        mo.md(f"""
        This join lines up `project` (which holds the budget) and `expense` (which holds every
        dollar actually spent) on their one shared column, `project_id`, using a `LEFT JOIN` so
        projects with zero expense rows yet still show up with $0 spent instead of being dropped.

        ### {project_name} ({project_status})

        | Budget | Spent so far | Remaining |
        | --- | --- | --- |
        | ${budget:,.2f} | ${total_spent:,.2f} ({percent_spent:.1f}% of budget) | ${remaining:,.2f} |

        {row_count_note}
        """),
        kind="neutral",
        title="Budget vs. Spend",
    )
    return


@app.cell
def _(ask, project_picker):
    _pid = project_picker.value
    _raw_expense_rows = ask(
        "SELECT amount FROM expense WHERE project_id = ?", [_pid]
    )

    loop_total = 0.0
    for _r in _raw_expense_rows.iter_rows(named=True):
        loop_total = loop_total + float(_r["amount"])
    return (loop_total,)


@app.cell
def _(loop_total, mo, total_spent):
    _matches = abs(loop_total - total_spent) < 0.01
    mo.callout(
        mo.md(
            "This pulls back every raw expense row for the same project and adds up `amount` "
            "with a plain `for` loop, instead of letting SQL's `sum()` do it, as one real check "
            "that the join above isn't quietly getting the sum wrong.\n\n"
            f"Loop total: ${loop_total:,.2f}. SQL `sum()` total: ${total_spent:,.2f}. "
            f"{'✅ These agree.' if _matches else '❌ These do NOT agree — something is wrong.'}"
        ),
        kind="success" if _matches else "danger",
        title="How I know these numbers are right",
    )
    return


@app.cell
def _(ask, project_picker):
    _pid = project_picker.value
    spend_by_category = ask(
        """
        SELECT category, CAST(sum(amount) AS DOUBLE) AS spent
        FROM expense
        WHERE project_id = ?
        GROUP BY category
        ORDER BY category
        """,
        [_pid],
    )
    return (spend_by_category,)


@app.cell
def _(alt, mo, spend_by_category):
    category_chart = mo.ui.altair_chart(
        spend_by_category.plot.bar(
            x=alt.X("category", title="Category"),
            y=alt.Y("spent", title="Spent ($)"),
        ).properties(title="Spend by category")
    )
    mo.callout(category_chart, kind="neutral", title="Spend by Category")
    return


@app.cell
def _(ask, project_picker):
    _pid = project_picker.value
    gpu_cloud_spent = ask(
        """
        SELECT CAST(coalesce(sum(amount), 0) AS DOUBLE) AS spent
        FROM expense
        WHERE project_id = ? AND category = 'GPU cloud'
        """,
        [_pid],
    )["spent"][0]
    return (gpu_cloud_spent,)


@app.cell
def _(ask):
    avg_gpu_price = ask("SELECT avg(price_per_gpu_hour) AS avg_price FROM gpu_price")["avg_price"][0]
    return (avg_gpu_price,)


@app.cell
def _(avg_gpu_price, gpu_cloud_spent):
    if avg_gpu_price and avg_gpu_price > 0:
        gpu_hours_equivalent = gpu_cloud_spent / avg_gpu_price
    else:
        gpu_hours_equivalent = 0
    return (gpu_hours_equivalent,)


@app.cell
def _(avg_gpu_price, gpu_cloud_spent, gpu_hours_equivalent, mo):
    mo.callout(
        mo.md(f"""
        `gpu_price` has one row per GPU type with today's market price per GPU-hour, but
        `expense` doesn't record which GPU type each "GPU cloud" row rented, so this averages
        `price_per_gpu_hour` across every GPU type into one typical rate, then divides this
        project's total "GPU cloud" spend by that rate.

        ${gpu_cloud_spent:,.2f} spent on GPU cloud is about **{gpu_hours_equivalent:,.1f}
        GPU-hours** at today's average market rate of ${avg_gpu_price:,.2f} per GPU-hour.
        """),
        kind="neutral",
        title="GPU Cloud Spend in GPU-Hours",
    )
    return


@app.cell
def _(mo):
    ai_button = mo.ui.run_button(label="Write the AI summary")
    return (ai_button,)


@app.cell
def _(
    ai_button,
    avg_gpu_price,
    budget,
    gpu_cloud_spent,
    gpu_hours_equivalent,
    os,
    percent_spent,
    project_name,
    project_status,
    remaining,
    requests,
    spend_by_category,
    total_spent,
):
    if not ai_button.value:
        ai_summary = "Click the button below to get a written summary from the AI."
    else:
        api_key = os.getenv("OPENROUTER_API_KEY")

        if not api_key:
            ai_summary = (
                "No `OPENROUTER_API_KEY` found. Copy `.env.example` to `.env`, add your key "
                "there, and restart the notebook."
            )
        else:
            _category_lines = []
            for _row in spend_by_category.iter_rows(named=True):
                _category_lines.append(_row["category"] + ": $" + format(_row["spent"], ",.2f"))
            _category_text = "\n".join(_category_lines)

            prompt = (
                "You are helping a project manager read a budget report. Using ONLY the numbers "
                "below, write a short paragraph (3-5 sentences) in plain English saying whether "
                "the project is on track or off track, and what is driving that. Do not invent "
                "any numbers that aren't given below.\n\n"
                f"Project: {project_name}\n"
                f"Status: {project_status}\n"
                f"Budget: ${budget:,.2f}\n"
                f"Total spent so far: ${total_spent:,.2f} ({percent_spent:.1f}% of budget)\n"
                f"Remaining: ${remaining:,.2f}\n"
                f"Spend by category:\n{_category_text}\n"
                f"GPU cloud spend: ${gpu_cloud_spent:,.2f}, about {gpu_hours_equivalent:,.1f} "
                f"GPU-hours at today's average market rate of ${avg_gpu_price:,.2f} per "
                "GPU-hour.\n"
            )

            # requests.post sends the prompt to OpenRouter's API over HTTPS, which routes it to
            # the model; the key goes in a request header (never in the prompt text or a saved
            # cell output), so it's never written to a file this notebook commits.
            _response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "content-type": "application/json",
                },
                json={
                    "model": "deepseek/deepseek-v4.1-flash-1017",
                    "max_tokens": 900,
                    # This model "thinks" before answering; "low" keeps that thinking short so
                    # there are enough tokens left in max_tokens for the actual paragraph.
                    "reasoning": {"effort": "low"},
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )

            if _response.status_code == 200:
                ai_summary = _response.json()["choices"][0]["message"]["content"]
                if not ai_summary:
                    ai_summary = (
                        "The AI ran out of its token budget before writing an answer. Try "
                        "clicking the button again."
                    )
            else:
                ai_summary = (
                    f"The AI request failed (status {_response.status_code}). Check the API "
                    "key and try again."
                )
    return (ai_summary,)


@app.cell
def _(mo):
    recommend_button = mo.ui.run_button(label="Get spending recommendations")
    return (recommend_button,)


@app.cell
def _(
    budget,
    os,
    percent_spent,
    project_name,
    project_status,
    recommend_button,
    remaining,
    requests,
    spend_by_category,
    total_spent,
):
    if not recommend_button.value:
        recommendation_summary = "Click the button below for a recommendation on what to spend or cut back on."
    else:
        _api_key = os.getenv("OPENROUTER_API_KEY")

        if not _api_key:
            recommendation_summary = (
                "No `OPENROUTER_API_KEY` found. Copy `.env.example` to `.env`, add your key "
                "there, and restart the notebook."
            )
        else:
            _category_lines = []
            for _row in spend_by_category.iter_rows(named=True):
                _category_lines.append(_row["category"] + ": $" + format(_row["spent"], ",.2f"))
            _category_text = "\n".join(_category_lines)

            _prompt = (
                "You are helping a project manager decide what to do with a project's "
                "remaining budget. Using ONLY the numbers below, write a short paragraph "
                "(3-5 sentences) in plain English. If there is budget remaining, suggest which "
                "category could reasonably take on more spending and roughly how much. If the "
                "project is at or over its budget, instead say which category to cut back on "
                "first and why, based on which category is the largest share of spending. Do "
                "not invent any numbers that aren't given below.\n\n"
                f"Project: {project_name}\n"
                f"Status: {project_status}\n"
                f"Budget: ${budget:,.2f}\n"
                f"Total spent so far: ${total_spent:,.2f} ({percent_spent:.1f}% of budget)\n"
                f"Remaining: ${remaining:,.2f}\n"
                f"Spend by category:\n{_category_text}\n"
            )

            # Same OpenRouter call as the AI summary above, just with a different prompt asking
            # for a recommendation instead of an on-track/off-track read.
            _response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {_api_key}",
                    "content-type": "application/json",
                },
                json={
                    "model": "deepseek/deepseek-v4.1-flash-1017",
                    "max_tokens": 900,
                    "reasoning": {"effort": "low"},
                    "messages": [{"role": "user", "content": _prompt}],
                },
                timeout=30,
            )

            if _response.status_code == 200:
                recommendation_summary = _response.json()["choices"][0]["message"]["content"]
                if not recommendation_summary:
                    recommendation_summary = (
                        "The AI ran out of its token budget before writing an answer. Try "
                        "clicking the button again."
                    )
            else:
                recommendation_summary = (
                    f"The AI request failed (status {_response.status_code}). Check the API "
                    "key and try again."
                )
    return (recommendation_summary,)


@app.cell
def _(ai_button, ai_summary, mo, recommend_button, recommendation_summary):
    # hstack puts these two columns side by side; each pairs its own button with its own
    # AI-written text, and both sit inside one callout "card" titled AI Insights.
    mo.callout(
        mo.hstack(
            [
                mo.vstack(
                    [mo.md("**On-track summary**"), ai_button, mo.md(ai_summary)],
                    align="stretch",
                ),
                mo.vstack(
                    [
                        mo.md("**Spending recommendation**"),
                        recommend_button,
                        mo.md(recommendation_summary),
                    ],
                    align="stretch",
                ),
            ],
            widths="equal",
            align="start",
            gap=2,
        ),
        kind="info",
        title="AI Insights",
    )
    return


@app.cell
def _(ask):
    all_projects_budget_vs_spend = ask(
        """
        SELECT
            p.project_id,
            p.name,
            coalesce(p.client_name, 'internal') AS client_name,
            p.status,
            CAST(p.budget AS DOUBLE) AS budget,
            CAST(coalesce(sum(e.amount), 0) AS DOUBLE) AS total_spent
        FROM project p
        LEFT JOIN expense e ON e.project_id = p.project_id
        GROUP BY p.project_id, p.name, p.client_name, p.status, p.budget
        ORDER BY p.name
        """
    )
    return (all_projects_budget_vs_spend,)


@app.cell
def _(all_projects_budget_vs_spend, pl):
    # with_columns() adds two new columns to every row without changing how many rows there are:
    # percent_spent (how much of the budget is gone) and remaining (what's left), computed from
    # the budget and total_spent columns the join above already produced. sort() then puts the
    # project closest to running out of budget at the top.
    all_projects_compared = all_projects_budget_vs_spend.with_columns(
        (pl.col("total_spent") / pl.col("budget") * 100).alias("percent_spent"),
        (pl.col("budget") - pl.col("total_spent")).alias("remaining"),
    ).sort("percent_spent", descending=True)
    return (all_projects_compared,)


@app.cell
def _(all_projects_compared, mo):
    all_projects_table = mo.ui.table(
        all_projects_compared,
        label="All projects, highest % of budget spent first",
    )
    return (all_projects_table,)


@app.cell
def _(all_projects_compared, alt, mo):
    all_projects_chart = mo.ui.altair_chart(
        all_projects_compared.plot.bar(
            x=alt.X("percent_spent", title="% of budget spent"),
            y=alt.Y("name", sort="-x", title="Project"),
        ).properties(title="Percent of budget spent, every project")
    )
    return (all_projects_chart,)


@app.cell
def _(all_projects_chart, all_projects_table, mo):
    mo.callout(
        mo.vstack(
            [
                mo.md(
                    "Everything above is about one project at a time. This runs the same "
                    "`project`/`expense` join grouped by every project instead, so you can see "
                    "at a glance which projects are closest to running out of budget."
                ),
                all_projects_table,
                all_projects_chart,
            ]
        ),
        kind="neutral",
        title="Compare All Projects",
    )
    return


if __name__ == "__main__":
    app.run()
