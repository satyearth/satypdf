"""Build the local analytics and machine learning showcases from saved fixtures."""

import base64
from html import escape
from io import BytesIO
from pathlib import Path

import nbformat
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from satypdf.extraction import extract_notebook
from satypdf.render.docx import render_docx
from satypdf.render.pdf import render_pdf

EXAMPLES = Path(__file__).resolve().parent
V4 = nbformat.v4
FOREST = "#193E32"
TERRACOTTA = "#B56B4D"
SAGE = "#EDEFE7"
INK = "#28382E"


def table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(value))}</{tag}>" for value in values)

    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    html = f"<table><thead><tr>{cells('th', headers)}</tr></thead><tbody>{body}</tbody></table>"
    return V4.new_output("display_data", data={"text/html": html})


def chart(title, xlabel, ylabel, draw, *, file_format="png"):
    figure = Figure(figsize=(9.2, 3.3), layout="constrained", facecolor="#F5F6F0")
    figure.get_layout_engine().set(h_pad=0.14, w_pad=0.17)
    FigureCanvasAgg(figure)
    axes = figure.subplots()
    axes.set_facecolor(figure.get_facecolor())
    axes.set_title(title, fontsize=15, color=FOREST, loc="left", pad=12, weight="bold")
    axes.set(xlabel=xlabel, ylabel=ylabel)
    axes.xaxis.label.set_color(INK)
    axes.yaxis.label.set_color(INK)
    axes.tick_params(length=0, labelcolor=INK)
    axes.grid(axis="y", color="#CCD5CA", linewidth=0.65)
    axes.set_axisbelow(True)
    for spine in axes.spines.values():
        spine.set_visible(False)
    draw(axes)
    buffer = BytesIO()
    figure.savefig(buffer, format=file_format, dpi=180)
    if file_format == "svg":
        data = {"image/svg+xml": buffer.getvalue().decode("utf-8")}
    else:
        data = {"image/png": base64.b64encode(buffer.getvalue()).decode("ascii")}
    return V4.new_output("display_data", data=data)


def stream(text, name="stdout"):
    return V4.new_output("stream", name=name, text=text)


def analytics_cells():
    months = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ]
    referrals = np.array([315, 328, 402, 392, 440, 451, 470, 509, 528, 531, 546, 566])
    within_target = np.array([223, 240, 303, 305, 348, 365, 389, 425, 438, 456, 464, 493])
    weekly_target = 0.85
    rate = within_target / referrals

    def monthly_rate(axes):
        axes.axhline(weekly_target, linestyle="--", color=TERRACOTTA, linewidth=1.25)
        axes.plot(months, rate, color=FOREST, marker="o", linewidth=2, markersize=4.5)
        axes.fill_between(months, rate, weekly_target, color="#B7C9BA", alpha=0.35)
        axes.set_ylim(0.65, 0.91)
        axes.yaxis.set_major_formatter(PercentFormatter(1))

    return [
        V4.new_markdown_cell(
            "# Referral turnaround review\n\n"
            "The service team reviewed how often clinic referrals received a first response "
            "within five working days. The sample covers one calendar year and excludes "
            "duplicates. January and December had different referral volumes, so the annual "
            "rate uses all referrals as its denominator.\n\n"
            "## Measure and denominator\n\n"
            "The target is 85%. Each month contributes the referrals received that month.\n\n"
            "$$\\text{On-time rate} = \\frac{\\text{on-time referrals}}{\\text{total referrals}}$$"
        ),
        V4.new_code_cell(
            """import numpy as np

rate = within_target / referrals
annual_rate = within_target.sum() / referrals.sum()
print(f"Annual on-time rate: {annual_rate:.1%}")
print(f"Total referrals: {referrals.sum():,}")""",
            execution_count=4,
            outputs=[
                stream(
                    f"Annual on-time rate: {within_target.sum() / referrals.sum():.1%}\n"
                    f"Total referrals: {referrals.sum():,}\n"
                ),
                table(("Month", "Referrals", "Within five days", "On-time rate"), [
                    (month, f"{total:,}", f"{on_time:,}", f"{share:.1%}")
                    for month, total, on_time, share in zip(months, referrals, within_target, rate)
                ]),
            ],
        ),
        V4.new_markdown_cell(
            "## Month-to-month performance\n\n"
            "The gap narrowed as volume increased. The dashed line is the service target. "
            "October was the first month above 85%."
        ),
        V4.new_code_cell(
            """ax.plot(months, rate, marker="o")
ax.axhline(0.85, linestyle="--")
ax.yaxis.set_major_formatter(PercentFormatter(1))
display(fig)""",
            execution_count=5,
            outputs=[
                chart("First response within five days", "Month", "Share of referrals",
                      monthly_rate, file_format="svg"),
            ],
        ),
        V4.new_markdown_cell(
            "## Quarterly rollup\n\n"
            "The quarterly rate weights each month by its referral volume."
        ),
        V4.new_code_cell(
            """quarter_total = referrals.reshape(4, 3).sum(axis=1)
quarter_on_time = within_target.reshape(4, 3).sum(axis=1)
quarter_rate = quarter_on_time / quarter_total""",
            execution_count=6,
            outputs=[
                table(("Quarter", "Referrals", "Within five days", "On-time rate"), [
                    (f"Q{index}", f"{total:,}", f"{on_time:,}", f"{on_time / total:.1%}")
                    for index, (total, on_time) in enumerate(
                        zip(referrals.reshape(4, 3).sum(axis=1),
                            within_target.reshape(4, 3).sum(axis=1)),
                        start=1,
                    )
                ]),
            ],
        ),
    ]


def learning_cells():
    rng = np.random.default_rng(127)
    area = rng.uniform(62, 210, 132)
    age = rng.uniform(2, 45, 132)
    features = np.column_stack([np.ones(area.size), area, age])
    consumption = 6.2 + 0.18 * area + 0.14 * age + rng.normal(0, 3.6, area.size)
    train, test = np.arange(100), np.arange(100, area.size)
    coef, *_ = np.linalg.lstsq(features[train], consumption[train], rcond=None)
    observed = consumption[test]
    predicted = features[test] @ coef
    baseline = np.full(test.size, consumption[train].mean())
    errors = predicted - observed

    def model_errors(prediction):
        differences = prediction - observed
        return (np.abs(differences).mean(), np.sqrt(np.mean(differences**2)))

    def calibration(axes):
        axes.scatter(observed, predicted, color=FOREST, alpha=0.75, s=23)
        low = min(observed.min(), predicted.min()) - 1
        high = max(observed.max(), predicted.max()) + 1
        axes.plot([low, high], [low, high], color=TERRACOTTA, linestyle="--", linewidth=1.3)
        axes.set(xlim=(low, high), ylim=(low, high))

    def residuals(axes):
        axes.hist(errors, bins=12, color=FOREST, edgecolor=SAGE, linewidth=1.2)
        axes.axvline(0, color=TERRACOTTA, linestyle="--", linewidth=1.3)

    return [
        V4.new_markdown_cell(
            "# Building energy model\n\n"
            "A linear model estimates weekday electricity consumption from floor area and building age "
            "for a simulated building portfolio. The mean of the training outcomes is the baseline. "
            "The final 32 observations were held out from fitting.\n\n"
            "## Model fit and validation\n\n"
            "Both models are scored in kWh. RMSE gives more weight to larger errors.\n\n"
            "$$\\mathrm{RMSE} = \\sqrt{\\frac{1}{n}\\sum_{i=1}^n (y_i - \\hat{y}_i)^2}$$"
        ),
        V4.new_code_cell(
            """coef, *_ = np.linalg.lstsq(features[train], consumption[train], rcond=None)
predicted = features[test] @ coef
observed = consumption[test]
baseline = np.full(test.size, consumption[train].mean())

scores = []
for name, estimate in (("Mean baseline", baseline), ("Linear model", predicted)):
    error = estimate - observed
    scores.append((name, np.abs(error).mean(), np.sqrt(np.mean(error**2))))
print(f"Training: {len(train)} buildings")
print(f"Holdout: {len(test)} buildings")""",
            execution_count=7,
            outputs=[
                stream(f"Training: {train.size} buildings\nHoldout: {test.size} buildings\n"),
                table(("Model", "MAE (kWh)", "RMSE (kWh)"), [
                    (name, *(f"{value:.2f}" for value in model_errors(estimate)))
                    for name, estimate in (("Mean baseline", baseline), ("Linear model", predicted))
                ]),
                chart("Observed and predicted holdout consumption",
                      "Observed (kWh)", "Predicted (kWh)", calibration),
            ],
        ),
        V4.new_markdown_cell(
            "## Residual inspection\n\n"
            "A positive residual means the model overpredicted consumption. The holdout is "
            "small, so the histogram is descriptive."
        ),
        V4.new_code_cell(
            """residual = predicted - observed
center = np.median(residual)
print(f"Median prediction error: {center:+.2f} kWh")
ax.hist(residual, bins=12)
display(fig)""",
            execution_count=8,
            outputs=[
                stream(f"Median prediction error: {np.median(errors):+.2f} kWh\n"),
                chart("Holdout prediction errors", "Predicted − observed (kWh)", "Buildings",
                      residuals),
                stream("Warning: only 32 observations were available for validation.\n", "stderr"),
            ],
        ),
        V4.new_markdown_cell(
            "## Holdout summary\n\n"
            f"The linear model reduced RMSE from {model_errors(baseline)[1]:.2f} kWh "
            f"to {model_errors(predicted)[1]:.2f} kWh on this split. "
            "The positive median residual indicates a small tendency to overpredict."
        ),
    ]


def main():
    for name, cells in (
        ("data-analytics-showcase", analytics_cells()),
        ("machine-learning-showcase", learning_cells()),
    ):
        source = EXAMPLES / f"{name}.ipynb"
        nbformat.write(V4.new_notebook(cells=cells), source)
        notebook = extract_notebook(source)
        render_pdf(notebook, EXAMPLES / f"{name}.pdf")
        render_docx(notebook, EXAMPLES / f"{name}.docx")


if __name__ == "__main__":
    main()
