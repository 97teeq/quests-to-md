#!/usr/bin/env python3
"""
FTB Quests to Markdown Converter
Converts FTB Quests SNBT files into LLM-optimized Markdown.
"""

import os
import re
import sys
import argparse
from pathlib import Path


# ---------------------------------------------------------------------------
# SNBT Parser
# ---------------------------------------------------------------------------

class SNBTParser:
    """Minimal recursive-descent parser for Minecraft SNBT."""

    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.length = len(text)

    def parse(self):
        self.skip_whitespace()
        return self.parse_value()

    # ---- helpers -----------------------------------------------------------

    def peek(self):
        if self.pos >= self.length:
            return ''
        return self.text[self.pos]

    def advance(self):
        ch = self.peek()
        self.pos += 1
        return ch

    def skip_whitespace(self):
        while self.pos < self.length and self.text[self.pos] in ' \t\n\r':
            self.pos += 1

    def expect(self, ch):
        self.skip_whitespace()
        if self.peek() != ch:
            raise ValueError(f"Expected '{ch}' at {self.pos}, got '{self.peek()}'")
        self.pos += 1

    # ---- values ------------------------------------------------------------

    def parse_value(self):
        self.skip_whitespace()
        ch = self.peek()
        if ch == '{':
            return self.parse_compound()
        if ch == '[':
            return self.parse_list()
        if ch == '"':
            return self.parse_string()
        if ch == "'":
            return self.parse_string(single=True)
        if ch.isdigit() or ch == '-' or ch == '+':
            return self.parse_number()
        if self.text[self.pos:self.pos + 4] == 'true':
            self.pos += 4
            return True
        if self.text[self.pos:self.pos + 5] == 'false':
            self.pos += 5
            return False
        # Fallback: unquoted identifier / word
        return self.parse_identifier()

    def parse_compound(self):
        self.expect('{')
        obj = {}
        while True:
            self.skip_whitespace()
            if self.peek() == '}':
                self.advance()
                break
            key = self.parse_key()
            self.skip_whitespace()
            self.expect(':')
            value = self.parse_value()
            obj[key] = value
            self.skip_whitespace()
            if self.peek() == ',':
                self.advance()
        return obj

    def parse_list(self):
        self.expect('[')
        arr = []
        while True:
            self.skip_whitespace()
            if self.peek() == ']':
                self.advance()
                break
            # Support byte arrays like [B; ...]  (not needed here, but robust)
            if self.peek() in 'BbIiLl':
                # peek ahead to see if next non-space is ;
                tmp = self.pos
                self.advance()
                self.skip_whitespace()
                if self.peek() == ';':
                    self.advance()
                    # parse remaining as normal list
                    continue
                else:
                    self.pos = tmp
            value = self.parse_value()
            arr.append(value)
            self.skip_whitespace()
            if self.peek() == ',':
                self.advance()
        return arr

    def parse_string(self, single=False):
        quote = "'" if single else '"'
        self.expect(quote)
        chars = []
        while self.peek() != quote:
            if self.pos >= self.length:
                raise ValueError("Unterminated string")
            ch = self.advance()
            if ch == '\\':
                escape = self.advance()
                if escape == 'n':
                    chars.append('\n')
                elif escape == 't':
                    chars.append('\t')
                elif escape == 'r':
                    chars.append('\r')
                else:
                    chars.append(escape)
            else:
                chars.append(ch)
        self.expect(quote)
        return ''.join(chars)

    def parse_number(self):
        start = self.pos
        if self.peek() in '+-':
            self.advance()
        while self.peek().isdigit():
            self.advance()
        if self.peek() == '.':
            self.advance()
            while self.peek().isdigit():
                self.advance()
        # optional exponent
        if self.peek() in 'eE':
            self.advance()
            if self.peek() in '+-':
                self.advance()
            while self.peek().isdigit():
                self.advance()
        # NBT suffix
        if self.peek() in 'LlBbSsDdFf':
            self.advance()
        return self.text[start:self.pos]

    def parse_identifier(self):
        start = self.pos
        while self.pos < self.length and self.text[self.pos] not in ' \t\n\r{}[]:,"\'':
            self.pos += 1
        return self.text[start:self.pos]

    def parse_key(self):
        self.skip_whitespace()
        if self.peek() == '"':
            return self.parse_string()
        if self.peek() == "'":
            return self.parse_string(single=True)
        return self.parse_identifier()


def parse_snbt(text):
    """Parse SNBT text into native Python dicts/lists."""
    parser = SNBTParser(text)
    return parser.parse()


# ---------------------------------------------------------------------------
# Text utilities
# ---------------------------------------------------------------------------

MINECRAFT_COLOR_CODES = set('0123456789abcdefkmnorABCDEFKMNOR')


def strip_minecraft_formatting(text):
    """Remove all Minecraft &X formatting codes."""
    result = []
    i = 0
    while i < len(text):
        if text[i] == '&' and i + 1 < len(text) and text[i + 1] in MINECRAFT_COLOR_CODES:
            i += 2
            continue
        result.append(text[i])
        i += 1
    return ''.join(result)


def convert_minecraft_to_md(text):
    """
    Convert Minecraft formatting codes to Markdown:
    - &l / &L  -> **  (bold toggle)
    - &o / &O  -> *   (italic toggle)
    - &r / &R  -> close all open formatting
    - colours  -> stripped
    - &k, &m, &n -> stripped
    """
    result = []
    i = 0
    bold = False
    italic = False

    def close_all():
        nonlocal bold, italic
        if italic:
            result.append('*')
            italic = False
        if bold:
            result.append('**')
            bold = False

    def open_current():
        if bold:
            result.append('**')
        if italic:
            result.append('*')

    while i < len(text):
        if text[i] == '&' and i + 1 < len(text):
            code = text[i + 1].lower()
            if code == 'r':
                close_all()
                i += 2
                continue
            elif code == 'l':
                if bold:
                    result.append('**')
                bold = not bold
                if bold:
                    result.append('**')
                i += 2
                continue
            elif code == 'o':
                if italic:
                    result.append('*')
                italic = not italic
                if italic:
                    result.append('*')
                i += 2
                continue
            elif code in '0123456789abcdefkmn':
                i += 2
                continue
        result.append(text[i])
        i += 1

    close_all()
    return ''.join(result)


def clean_text(text):
    """Remove image tags, convert formatting, collapse whitespace."""
    if not isinstance(text, str):
        text = str(text)
    # Remove {image:...} tags
    text = re.sub(r'\{image:[^}]+\}', '', text)
    # Convert Minecraft formatting
    text = convert_minecraft_to_md(text)
    # Interpret literal \n and \t as actual newlines/tabs (common in FTB SNBT)
    text = text.replace('\\n', '\n').replace('\\t', '\t')
    # Collapse multiple spaces (but keep newlines)
    text = re.sub(r'[ \t]+', ' ', text)
    # Strip leading/trailing whitespace per line
    lines = [line.strip() for line in text.split('\n')]
    # Remove empty lines caused by image removal, but keep intentional paragraphs
    text = '\n'.join(lines)
    return text.strip()


# ---------------------------------------------------------------------------
# Reward / Task helpers
# ---------------------------------------------------------------------------

def describe_task(task):
    """Return a human-readable description of a task dict."""
    ttype = task.get('type', 'unknown')
    title = task.get('title', '')
    if title:
        title = clean_text(title)

    if ttype == 'kill':
        entity = task.get('entity', '???')
        try:
            value = int(task.get('value', 1))
        except (ValueError, TypeError):
            value = 1
        return f"Kill {value}x `{entity}`" + (f" — {title}" if title else "")

    if ttype == 'item':
        item = task.get('item', '???')
        if isinstance(item, dict):
            item = item.get('id', '???')
        return f"Obtain `{item}`" + (f" — {title}" if title else "")

    if ttype == 'checkmark':
        return f"Checkmark" + (f": {title}" if title else "")

    if ttype == 'observation':
        observe = task.get('to_observe', '???')
        return f"Observe `{observe}`" + (f" — {title}" if title else "")

    if ttype == 'structure':
        struct = task.get('structure', '???')
        return f"Find structure `{struct}`" + (f" — {title}" if title else "")

    if ttype == 'command':
        cmd = task.get('command', '')
        return f"Command: `{cmd}`" + (f" — {title}" if title else "")

    # Generic fallback
    parts = [f"Type: `{ttype}`"]
    if title:
        parts.append(title)
    return " — ".join(parts)


def describe_reward(reward):
    """Return a human-readable description of a reward dict."""
    rtype = reward.get('type', 'unknown')
    title = reward.get('title', '')
    if title:
        title = clean_text(title)

    if rtype == 'xp':
        xp = reward.get('xp', 0)
        return f"{xp} XP"

    if rtype == 'xp_levels':
        levels = reward.get('xp_levels', 0)
        return f"{levels} XP Levels"

    if rtype == 'item':
        item = reward.get('item', '???')
        if isinstance(item, dict):
            item = item.get('id', '???')
        try:
            count = int(reward.get('count', 1))
        except (ValueError, TypeError):
            count = 1
        suffix = f" x{count}" if count > 1 else ""
        return f"Item: `{item}`{suffix}" + (f" — {title}" if title else "")

    if rtype == 'command':
        cmd = reward.get('command', '')
        auto = reward.get('auto', '')
        parts = []
        if title:
            parts.append(title)
        elif cmd:
            parts.append(f"Command: `{cmd}`")
        if auto:
            parts.append(f"(auto: {auto})")
        return " ".join(parts)

    if rtype == 'choice':
        table_id = reward.get('table_id', '')
        return f"Choice reward" + (f" (table: {table_id})" if table_id else "") + (f" — {title}" if title else "")

    if rtype == 'random':
        return f"Random reward" + (f" — {title}" if title else "")

    # Generic fallback
    parts = [f"Type: `{rtype}`"]
    if title:
        parts.append(title)
    return " — ".join(parts)


# ---------------------------------------------------------------------------
# Markdown generator
# ---------------------------------------------------------------------------

def get_quest_title(quest):
    """Extract the best human-readable title from a quest dict."""
    title = quest.get('title', '')
    if title:
        return title
    tasks = quest.get('tasks', [])
    if tasks:
        t = tasks[0].get('title', '')
        if t:
            return t
    subtitle = quest.get('subtitle', '')
    if subtitle:
        # Truncate long subtitles for use as title
        return subtitle.split('.')[0].split('\n')[0].strip()
    return f"Quest `{quest.get('id', '')}`"


def quest_to_markdown(quest, id_to_title):
    """Convert a single quest dict to Markdown text."""
    lines = []

    qid = quest.get('id', '')
    title = clean_text(get_quest_title(quest))

    lines.append(f"## {title}\n")
    lines.append(f"**ID:** `{qid}`\n")

    subtitle = quest.get('subtitle', '')
    if subtitle:
        lines.append(f"**Subtítulo:** {clean_text(subtitle)}\n")

    description = quest.get('description', [])
    if isinstance(description, str):
        description = [description]
    if description:
        desc_text = '\n\n'.join(clean_text(d) for d in description if clean_text(d))
        if desc_text:
            lines.append(f"**Descrição:**\n\n{desc_text}\n")

    tasks = quest.get('tasks', [])
    if tasks:
        lines.append("**Tarefas:**\n")
        for t in tasks:
            lines.append(f"- {describe_task(t)}")
        lines.append("")

    rewards = quest.get('rewards', [])
    if rewards:
        lines.append("**Recompensas:**\n")
        for r in rewards:
            lines.append(f"- {describe_reward(r)}")
        lines.append("")

    dependencies = quest.get('dependencies', [])
    if dependencies:
        lines.append("**Dependências:**\n")
        for dep in dependencies:
            dep_title = id_to_title.get(dep, None)
            if dep_title:
                lines.append(f"- [{clean_text(dep_title)}](#{make_anchor(clean_text(dep_title))})")
            else:
                lines.append(f"- `{dep}`")
        lines.append("")

    return '\n'.join(lines)


def make_anchor(text):
    """Create a GitHub-style Markdown anchor from heading text."""
    anchor = text.lower()
    anchor = re.sub(r'[^\w\s-]', '', anchor)
    anchor = re.sub(r'\s+', '-', anchor)
    anchor = anchor.strip('-')
    return anchor


def chapter_to_markdown(chapter_data, id_to_title):
    """Convert a chapter dict to a full Markdown document."""
    lines = []

    title = chapter_data.get('title', 'Untitled Chapter')
    title = clean_text(title)
    filename = chapter_data.get('filename', '')
    group = chapter_data.get('group', '')
    ch_id = chapter_data.get('id', '')

    lines.append(f"# {title}\n")
    lines.append(f"**Filename:** `{filename}`  ")
    lines.append(f"**ID:** `{ch_id}`  ")
    if group:
        lines.append(f"**Group:** `{group}`")
    lines.append("")

    quests = chapter_data.get('quests', [])
    if not quests:
        lines.append("*Nenhuma quest encontrada neste capítulo.*\n")
        return '\n'.join(lines)

    # Table of contents
    lines.append("## Índice de Quests\n")
    for q in quests:
        q_title = clean_text(get_quest_title(q))
        anchor = make_anchor(q_title)
        lines.append(f"- [{q_title}](#{anchor})")
    lines.append("")

    # Quests
    for q in quests:
        lines.append(quest_to_markdown(q, id_to_title))
        lines.append("---\n")

    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Convert FTB Quests SNBT files to Markdown."
    )
    parser.add_argument(
        '--input', '-i',
        default=r'C:\Users\win\AppData\Roaming\.minecraft\versions\d&d\config\ftbquests\quests',
        help='Path to the FTB quests root directory (contains chapters/ folder)'
    )
    parser.add_argument(
        '--output', '-o',
        default='quests_md',
        help='Output directory for Markdown files'
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"Error: Input path does not exist: {input_path}")
        sys.exit(1)

    chapters_dir = input_path / 'chapters'
    if not chapters_dir.exists():
        print(f"Error: No 'chapters' folder found in {input_path}")
        sys.exit(1)

    # Ensure output directory exists
    output_path.mkdir(parents=True, exist_ok=True)

    # First pass: collect all chapter files and build global ID→title map
    chapter_files = sorted(chapters_dir.glob('*.snbt'))
    all_chapters = []
    id_to_title = {}

    for ch_file in chapter_files:
        try:
            text = ch_file.read_text(encoding='utf-8')
            data = parse_snbt(text)
        except Exception as e:
            print(f"Warning: Failed to parse {ch_file.name}: {e}")
            continue

        if not isinstance(data, dict):
            print(f"Warning: Unexpected root type in {ch_file.name}")
            continue

        all_chapters.append((ch_file, data))

        # Map quest IDs to titles
        for q in data.get('quests', []):
            qid = q.get('id', '')
            qtitle = q.get('title', '')
            if not qtitle:
                tasks = q.get('tasks', [])
                if tasks:
                    qtitle = tasks[0].get('title', '')
            if qid and qtitle:
                id_to_title[qid] = qtitle

    # Second pass: write Markdown files
    for ch_file, data in all_chapters:
        md_text = chapter_to_markdown(data, id_to_title)
        # Sanitize filename
        safe_name = re.sub(r'[^\w\s-]', '', data.get('filename', ch_file.stem))
        safe_name = safe_name.strip().replace(' ', '_') or ch_file.stem
        out_file = output_path / f"{safe_name}.md"
        out_file.write_text(md_text, encoding='utf-8')
        print(f"Written: {out_file}")

    print(f"\nDone! {len(all_chapters)} chapter(s) converted to {output_path.resolve()}")


if __name__ == '__main__':
    main()
