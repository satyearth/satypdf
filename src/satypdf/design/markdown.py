"""Block-level presentation of saved Markdown, with notebook math and attachments."""

import re
from dataclasses import dataclass, replace
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock
from markdown_it.tree import SyntaxTreeNode

from satypdf.design.markup import References

ATTACHMENT = re.compile(r"!\[([^\]]*)\]\(<?attachment:([^)>]+)>?\)")
INLINE_CODE = re.compile(r"(`+)(.*?)\1")


@dataclass(frozen=True)
class MarkdownBlock:
    kind: str
    content: str | list[str] | list[list[str]]
    level: int = 0
    language: str | None = None
    alt_text: str | None = None
    indent: int = 0
    alignments: tuple[str | None, ...] | None = None
    ordered: bool = False
    references: References | None = None


def _display_math(state: StateBlock, start: int, end: int, silent: bool) -> bool:
    first = state.src[state.bMarks[start] + state.tShift[start] : state.eMarks[start]]
    if not first.startswith("$$"):
        return False
    parts = [first[2:].strip()]
    line = start + 1
    while not parts[-1].endswith("$$") and line < end:
        parts.append(state.src[state.bMarks[line] : state.eMarks[line]].strip())
        line += 1
    if not parts[-1].endswith("$$"):
        return False
    if not silent:
        parts[-1] = parts[-1][:-2]
        token = state.push("notebook_math", "", 0)
        token.content = "\n".join(parts).strip()
        token.map = [start, line]
        state.line = line
    return True


_MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")
_MARKDOWN.block.ruler.before(
    "fence", "notebook_math", _display_math, {"alt": ["paragraph"]}
)


def parse_markdown(source: str) -> list[MarkdownBlock]:
    lines = source.splitlines()
    env: dict = {}
    nodes = SyntaxTreeNode(_MARKDOWN.parse(source, env)).children
    blocks = [block for node in nodes for block in _node_blocks(node, lines)]
    references = env.get("references")
    return [replace(block, references=references) for block in blocks] if references else blocks


def _node_blocks(
    node: SyntaxTreeNode, lines: list[str], indent: int = 0,
) -> list[MarkdownBlock]:
    if node.type == "paragraph":
        return [
            replace(block, indent=indent)
            for block in _paragraph_blocks(node.children[0].content)
        ]
    if node.type == "heading":
        return [MarkdownBlock(
            "heading", node.children[0].content, int(node.tag[1]), indent=indent,
        )]
    if node.type in {"fence", "code_block"}:
        language = node.info.split(maxsplit=1)[0] if node.info.strip() else "text"
        return [MarkdownBlock("code", node.content, language=language, indent=indent)]
    if node.type == "notebook_math":
        return [MarkdownBlock("math", node.content, indent=indent)]
    if node.type == "hr":
        return [MarkdownBlock("rule", "", indent=indent)]
    if node.type == "blockquote":
        if all(child.type == "paragraph" for child in node.children):
            content = "\n\n".join(child.children[0].content for child in node.children)
            blocks = _paragraph_blocks(content)
        else:
            blocks = [
                block for child in node.children for block in _node_blocks(child, lines)
            ]
        return [
            replace(block, kind="quote" if block.kind == "paragraph" else block.kind,
                    indent=block.indent + indent)
            for block in blocks
        ]
    if node.type in {"bullet_list", "ordered_list"}:
        return _list_blocks(node, lines, indent)
    if node.type == "table":
        rows = [
            [cell.children[0].content for cell in row.children]
            for section in node.children for row in section.children
        ]
        header = node.children[0].children[0].children
        start, end = node.map
        # Keep authored lines when the table parser truncates surplus cells.
        if not any(_pipe_count(line) > len(rows[0]) - 1 for line in lines[start:end]):
            return [MarkdownBlock(
                "table", rows, alignments=tuple(_cell_alignment(cell) for cell in header),
                indent=indent,
            )]
    start, end = node.map
    return [MarkdownBlock("literal", "\n".join(lines[start:end]), indent=indent)]


def _cell_alignment(cell: SyntaxTreeNode) -> str | None:
    style = str(cell.attrs.get("style", "")).lower()
    for alignment in ("left", "center", "right"):
        if f"text-align:{alignment}" in style.replace(" ", ""):
            return alignment
    return None


def _list_blocks(
    node: SyntaxTreeNode, lines: list[str], indent: int,
) -> list[MarkdownBlock]:
    ordered = node.type == "ordered_list"
    start = int(node.attrs.get("start", 1)) if ordered else 0
    blocks: list[MarkdownBlock] = []
    pending: list[str] = []
    pending_start = start

    def add_marker(text: str, number: int) -> None:
        nonlocal pending_start
        if not pending:
            pending_start = number
        pending.append(text)

    def flush() -> None:
        if pending:
            blocks.append(MarkdownBlock(
                "list", pending.copy(), level=pending_start if ordered else 0,
                indent=indent, ordered=ordered,
            ))
            pending.clear()

    for number, item in enumerate(node.children, start=start):
        for index, child in enumerate(item.children):
            parts = _node_blocks(child, lines, indent + 1)
            if index == 0 and child.type == "paragraph":
                lead = ""
                if parts and parts[0].kind == "paragraph":
                    lead = str(parts.pop(0).content)
                elif parts and parts[0].kind == "attachment":
                    lead = parts[0].alt_text or ""
                add_marker(lead, number)
            elif index == 0 and parts and parts[0].kind in {"heading", "quote"}:
                bullet = "◦" if indent % 2 else "•"
                prefix = f"{number}. " if ordered else f"{bullet} "
                parts[0] = replace(parts[0], content=prefix + str(parts[0].content))
            elif index == 0:
                add_marker("", number)
            if parts:
                flush()
                blocks.extend(parts)
        if not item.children:
            add_marker("", number)
    flush()
    return blocks


def _paragraph_blocks(source: str) -> list[MarkdownBlock]:
    blocks = []
    previous = 0
    code_spans = [match.span() for match in INLINE_CODE.finditer(source)]
    for image in ATTACHMENT.finditer(source):
        start = image.start()
        while start and source[start - 1] == "\\":
            start -= 1
        escaped = (image.start() - start) % 2
        if escaped or any(start <= image.start() < end for start, end in code_spans):
            continue
        if before := source[previous:image.start()].strip():
            blocks.append(MarkdownBlock("paragraph", before))
        blocks.append(
            MarkdownBlock("attachment", unquote(image[2]), alt_text=image[1] or None)
        )
        previous = image.end()
    if after := source[previous:].strip():
        blocks.append(MarkdownBlock("paragraph", after))
    return blocks


def _pipe_count(line: str) -> int:
    return len(re.findall(r"(?<!\\)\|", line.strip().removeprefix("|").removesuffix("|")))


def title_text(source: str, references: References | None = None) -> str:
    return "".join(
        token.content
        for token in _MARKDOWN.parseInline(source, {"references": references or {}})[0].children
        if token.type in {"text", "code_inline", "image"}
    )


def promote_document_title(blocks: list[MarkdownBlock], title: str) -> bool:
    """Style the original title in place when it supplies the displayed title."""
    for index, block in enumerate(blocks):
        if (
            block.kind == "heading"
            and block.level == 1
            and block.indent == 0
            and title_text(str(block.content), block.references).casefold() == title.casefold()
        ):
            blocks[index] = replace(block, kind="title")
            return True
    return False
