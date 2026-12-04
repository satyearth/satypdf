"""Generate local PDF and DOCX samples without executing notebook cells."""

import base64
import io
from pathlib import Path

import nbformat
from PIL import Image, ImageDraw, ImageFont

from satypdf.extraction import extract_notebook
from satypdf.render.docx import render_docx
from satypdf.render.pdf import render_pdf

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_FONTS = ROOT / "src" / "satypdf" / "fonts"
OUTPUTS = ROOT / "examples"


def chart_png() -> str:
    image = Image.new("RGB", (1480, 620), "#F7F3E8")
    draw = ImageDraw.Draw(image)
    title_font = ImageFont.truetype(str(PACKAGE_FONTS / "Sans-Bold.ttf"), 32)
    body_font = ImageFont.truetype(str(PACKAGE_FONTS / "Sans-Regular.ttf"), 23)
    draw.text((72, 36), "Seasonal growth by growing bed", font=title_font, fill="#183D32")

    left, top, right, bottom = 105, 118, 1390, 520
    for step, value in enumerate((0, 25, 50, 75, 100)):
        y = bottom - (bottom - top) * step / 4
        draw.line((left, y, right, y), fill="#D8D1C1", width=2)
        draw.text((32, y - 14), f"{value:>3}", font=body_font, fill="#68736B")

    beds = (
        ("Herb border", "#183D32", [12, 24, 38, 51, 65, 76, 82, 91]),
        ("Kitchen plot", "#B65E43", [8, 18, 30, 45, 50, 66, 75, 81]),
        ("Woodland bed", "#81956C", [5, 14, 21, 36, 44, 58, 64, 73]),
    )
    labels = ("Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov")
    for label, color, values in beds:
        points = [
            (
                left + index * (right - left) / (len(values) - 1),
                bottom - value * (bottom - top) / 100,
            )
            for index, value in enumerate(values)
        ]
        draw.line(points, fill=color, width=6, joint="curve")
        for x, y in points:
            draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=color)

    for index, label in enumerate(labels):
        x = left + index * (right - left) / (len(labels) - 1)
        draw.text((x - 20, bottom + 24), label, font=body_font, fill="#68736B")
    legend_y = 572
    for label, color, _ in beds:
        draw.rounded_rectangle(
            (left, legend_y + 7, left + 18, legend_y + 25),
            radius=4,
            fill=color,
        )
        draw.text((left + 28, legend_y), label, font=body_font, fill="#242923")
        left += 280

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def create_notebook(path: Path) -> None:
    chart = chart_png()
    cells = [
        nbformat.v4.new_markdown_cell(
            """# A Botanical Field Journal

An editorial showcase for **saved notebook content**: readable code, clear data,
and considered page rhythm. Variables remain editable, including `harvest_total`.

> Garden observations are most useful when their method is as clear as their result.

## A small equation

The mean yield is $\\bar{x} = \\frac{1}{n}\\sum_{i=1}^{n} x_i$.

$$
\\text{Yield index} = \\frac{\\text{harvested mass}}{\\text{bed area}}
$$

| Bed | Area (m²) | Harvest (kg) |
|:---|---:|---:|
| Herb border | 3.2 | 14.8 |
| Kitchen plot | 5.0 | 21.3 |
| Woodland bed | 4.4 | 12.6 |

- Keep the sample completely local.
- Preserve every output in its saved cell order.
- Keep the result editable as a Word document.""",
        ),
        nbformat.v4.new_markdown_cell(
            "![Saved seasonal chart](attachment:yield-curve.png)",
            attachments={
                "yield-curve.png": {
                    "image/png": chart,
                    "text/plain": "Saved seasonal growth chart",
                }
            },
        ),
        nbformat.v4.new_code_cell(
            """from collections import defaultdict

measurements = defaultdict(list)
for bed, harvest_kg in observations:
    measurements[bed].append(harvest_kg)

summary = {bed: sum(values) / len(values)
           for bed, values in measurements.items()}
print(f"Beds measured: {len(summary)}")
print("All results below come from the saved notebook output.")""",
            execution_count=8,
            outputs=[
                nbformat.v4.new_output(
                    "stream",
                    name="stdout",
                    text="Beds measured: 3\nAll results below come from the saved notebook output.\n",
                ),
                nbformat.v4.new_output(
                    "display_data",
                    data={
                        "text/html": """<table class="dataframe"><thead><tr>
                        <th>Bed</th><th>Mean harvest (kg)</th><th>Season</th>
                        </tr></thead><tbody><tr><td>Herb border</td><td>14.8</td><td>Spring</td></tr>
                        <tr><td>Kitchen plot</td><td>21.3</td><td>Summer</td></tr>
                        <tr><td>Woodland bed</td><td>12.6</td><td>Autumn</td></tr>
                        </tbody></table>""",
                        "text/plain": "        Mean harvest (kg)",
                    },
                    metadata={},
                ),
                nbformat.v4.new_output(
                    "display_data",
                    data={"image/png": chart},
                    metadata={"image/png": {"width": 1480, "height": 620}},
                ),
            ],
        ),
        nbformat.v4.new_code_cell(
            """for bed, result in summary.items():
    print(f"{bed:18} {result:5.1f} kg")
raise ValueError("Illustrative saved exception; no cells are re-run")""",
            execution_count=9,
            outputs=[
                nbformat.v4.new_output(
                    "stream",
                    name="stderr",
                    text="Warning: one bed has fewer observations than expected.\n",
                ),
                nbformat.v4.new_output(
                    "error",
                    ename="ValueError",
                    evalue="Illustrative saved exception",
                    traceback=[
                        "Traceback (most recent call last):",
                        "  Cell In[9], line 3",
                        "ValueError: Illustrative saved exception",
                    ],
                ),
            ],
        ),
        nbformat.v4.new_code_cell(
            "raise RuntimeError('export-only cell must be hidden')",
            execution_count=None,
            metadata={"tags": ["satypdf-export"]},
            outputs=[],
        ),
    ]
    notebook = nbformat.v4.new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
    )
    nbformat.write(notebook, path)


def main() -> None:
    OUTPUTS.mkdir(exist_ok=True)
    notebook_path = OUTPUTS / "botanical-showcase.ipynb"
    create_notebook(notebook_path)
    notebook = extract_notebook(notebook_path)
    render_pdf(notebook, OUTPUTS / "botanical-showcase.pdf")
    render_docx(notebook, OUTPUTS / "botanical-showcase.docx")
    print(f"Generated {OUTPUTS / 'botanical-showcase.pdf'}")
    print(f"Generated {OUTPUTS / 'botanical-showcase.docx'}")


if __name__ == "__main__":
    main()
