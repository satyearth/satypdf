"""Botanical design tokens shared by both document renderers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BotanicalTokens:
    ivory: str = "#FCFAF5"
    forest: str = "#193E32"
    terracotta: str = "#B56B4D"
    inline_code_color: str = "#92513A"
    ink: str = "#28382E"
    muted: str = "#57645A"
    sage: str = "#EDEFE7"
    code_background: str = "#EDEFE7"
    output_background: str = "#F5F5EE"
    error_background: str = "#F5EDE8"
    warning_background: str = "#F7F2E9"
    rule: str = "#D9DED4"
    heading_font: str = "Botanical Serif"
    body_font: str = "Botanical Sans"
    code_font: str = "Botanical Mono"
    page_width_in: float = 8.27
    page_height_in: float = 11.69
    margin_left_in: float = 0.78
    margin_right_in: float = 0.78
    margin_top_in: float = 0.78
    margin_bottom_in: float = 0.76
    header_in: float = 0.43
    footer_in: float = 0.31
    title_size_pt: float = 30.0
    title_leading_pt: float = 36.0
    title_after_pt: float = 12.0
    headings: tuple[tuple[float, float, float, float], ...] = (
        (20.0, 26.0, 16.0, 5.5),
        (15.5, 21.0, 13.5, 5.0),
        (12.0, 17.0, 10.0, 4.0),
    )
    body_size_pt: float = 11.5
    inline_code_size_pt: float = 10.0
    code_size_pt: float = 9.0
    code_leading_pt: float = 11.5
    code_padding_pt: float = 5.5
    code_row_padding_pt: float = 1.0
    line_number_size_pt: float = 7.5
    label_size_pt: float = 8.0
    label_leading_pt: float = 11.0
    output_size_pt: float = 9.0
    output_leading_pt: float = 13.0
    cell_spacing_pt: float = 10.0
    paragraph_leading_pt: float = 17.0
    table_cell_padding_pt: float = 4.5
    table_cell_hpadding_pt: float = 6.0
    table_size_pt: float = 9.5
    table_leading_pt: float = 13.0
    figure_height_pt: float = 334.8
    display_math_size_pt: float = 15.0
    inline_math_size_pt: float = 10.5


BOTANICAL = BotanicalTokens()

