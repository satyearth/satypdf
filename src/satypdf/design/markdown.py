"""Block-level presentation of saved Markdown, with notebook math and attachments."""

import re
from dataclasses import dataclass, replace
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock
from markdown_it.tree import SyntaxTreeNode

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
    blocks = []
    for node in SyntaxTreeNode(_MARKDOWN.parse(source)).children:
        if node.type == "heading":
            block = MarkdownBlock("heading", node.children[0].content, int(node.tag[1]))
        elif node.type == "paragraph":
            content = node.children[0].content
            blocks.extend(_paragraph_blocks(content))
            continue
        elif node.type in {"fence", "code_block"}:
            language = node.info.split(maxsplit=1)[0] if node.info.strip() else "text"
            block = MarkdownBlock("code", node.content, language=language)
        elif node.type == "notebook_math":
            block = MarkdownBlock("math", node.content)
        elif node.type == "hr":
            block = MarkdownBlock("rule", "")
        elif node.type == "blockquote" and all(
            child.type == "paragraph" for child in node.children
        ):
            block = MarkdownBlock(
                "quote", "\n\n".join(child.children[0].content for child in node.children)
            )
        elif node.type in {"bullet_list", "ordered_list"}:
            blocks.extend(_list_blocks(node))
            continue
        elif node.type == "table":
            rows = [
                [cell.children[0].content for cell in row.children]
                for section in node.children
                for row in section.children
            ]
            header_nodes = node.children[0].children[0].children if node.children else []
            alignments = tuple(_cell_alignment(cell) for cell in header_nodes)
            # CommonMark's table extension pads short rows and truncates wide rows.
            # Render the authored lines verbatim when it drops surplus values.
            start, end = node.map
            if any(_pipe_count(line) > len(rows[0]) - 1 for line in lines[start:end]):
                block = MarkdownBlock("literal", "\n".join(lines[start:end]))
            else:
                block = MarkdownBlock("table", rows, alignments=alignments)
        else:
            start, end = node.map
            block = MarkdownBlock("literal", "\n".join(lines[start:end]))
        blocks.append(block)
    return blocks


def _cell_alignment(cell: SyntaxTreeNode) -> str | None:
    style = str(cell.attrs.get("style", "")).lower()
    for alignment in ("left", "center", "right"):
        if f"text-align:{alignment}" in style.replace(" ", ""):
            return alignment
    return None


def _list_blocks(node: SyntaxTreeNode, indent: int = 0) -> list[MarkdownBlock]:
    ordered = node.type == "ordered_list"
    start = int(node.attrs.get("start", 1)) if ordered else 0
    if indent == 0 and all(
        len(item.children) == 1 and item.children[0].type == "paragraph"
        for item in node.children
    ):
        return [
            MarkdownBlock(
                "list",
                [item.children[0].children[0].content for item in node.children],
                level=start,
            )
        ]

    blocks: list[MarkdownBlock] = []
    pending: list[str] = []
    pending_start = start

    def flush() -> None:
        nonlocal pending, pending_start
        if pending:
            blocks.append(
                MarkdownBlock("list", pending, level=pending_start if ordered else 0, indent=indent)
            )
            pending = []

    counter = start
    for item in node.children:
        first_paragraph = True
        for child in item.children:
            if child.type == "paragraph":
                if first_paragraph:
                    if not pending:
                        pending_start = counter
                    pending.append(child.children[0].content)
                    first_paragraph = False
                else:
                    flush()
                    blocks.append(
                        MarkdownBlock("paragraph", child.children[0].content, indent=indent + 1)
                    )
            elif child.type in {"bullet_list", "ordered_list"}:
                flush()
                blocks.extend(_list_blocks(child, indent=indent + 1))
            elif child.type == "heading":
                flush()
                marker = (
                    f"{counter}. " if ordered else "• "
                ) if first_paragraph else ""
                blocks.append(MarkdownBlock(
                    "heading", marker + child.children[0].content, int(child.tag[1]),
                    indent=indent + 1,
                ))
                first_paragraph = False
            elif child.type == "notebook_math":
                flush()
                blocks.append(MarkdownBlock("math", child.content, indent=indent + 1))
            elif child.type in {"fence", "code_block"}:
                flush()
                language = child.info.split(maxsplit=1)[0] if child.info.strip() else "text"
                blocks.append(MarkdownBlock("code", child.content, language=language, indent=indent + 1))
            elif child.type == "blockquote":
                flush()
                quote_text = "\n\n".join(
                    descendant.content
                    for descendant in child.walk()
                    if descendant.type == "inline" and descendant.content
                )
                if quote_text:
                    blocks.append(MarkdownBlock("quote", quote_text, indent=indent + 1))
            else:
                flush()
                fallback = child.content or "\n".join(
                    descendant.content
                    for descendant in child.walk()
                    if descendant.content
                )
                if fallback:
                    blocks.append(MarkdownBlock("literal", fallback))
        if ordered:
            counter += 1
    flush()
    return blocks


def _paragraph_blocks(source: str) -> list[MarkdownBlock]:
    blocks = []
    previous = 0
    code_spans = [match.span() for match in INLINE_CODE.finditer(source)]
    for image in ATTACHMENT.finditer(source):
        if any(start <= image.start() < end for start, end in code_spans):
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


def title_text(source: str) -> str:
    return "".join(
        token.content
        for token in _MARKDOWN.parseInline(source)[0].children
        if token.type in {"text", "code_inline", "image"}
    )


def promote_document_title(blocks: list[MarkdownBlock], title: str) -> bool:
    """Style the original title in place when it supplies the displayed title."""
    for index, block in enumerate(blocks):
        if (
            block.kind == "heading"
            and block.level == 1
            and title_text(str(block.content)).casefold() == title.casefold()
        ):
            blocks[index] = replace(block, kind="title")
            return True
    return False
