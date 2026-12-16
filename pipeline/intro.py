"""An agent's introduction and line from the official site's character list, as Markdown.

The official site gives each agent an introduction (`sContent`, HTML) and a line (`sExt` field
`chara-line`). The agent pages quote both as the edition in their language gives them: the words,
the bold runs, the line breaks and the gaps are kept; the styles (font size, colour, alignment) are
not. Used by build_pages.py (en, zh-tw, ja, ko) and scripts/to-zh-cn.py (zh-cn).

  blocks(html)     -> [[line, ...], ...]  a block is a run of lines; an empty paragraph ends one
  quote(html)      -> Markdown blockquote lines
  plain(html)      -> the text alone, for the check against the built page
"""

import html as htmllib
import re
from html.parser import HTMLParser


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.lines, self.line, self.bold = [], [], [], False

    def _end_line(self, empty_ends_block):
        text = ''.join(self.line).replace('\xa0', ' ')
        self.line = []
        if text.strip():
            self.lines.append(text.strip())
        elif empty_ends_block and self.lines:
            self.blocks.append(self.lines)
            self.lines = []

    def handle_starttag(self, tag, attrs):
        if tag == 'br':
            self._end_line(False)
        elif tag == 'strong' or tag == 'b':
            self.line.append('\0')
        elif tag == 'p':
            self._end_line(False)

    def handle_endtag(self, tag):
        if tag in ('strong', 'b'):
            self.line.append('\1')
        elif tag == 'p':
            self._end_line(True)

    def handle_data(self, data):
        self.line.append(data)

    def close(self):
        super().close()
        self._end_line(True)
        if self.lines:
            self.blocks.append(self.lines)
        return self.blocks


def blocks(source):
    p = _Parser()
    p.feed(source or '')
    return p.close()


_ANY = re.compile(r'([\\`*_\[\]<>|~])')
_START = re.compile(r'^(#|>|[+=-](?=\s|$)|\d+(?=[.)]))')


def _escape(text):
    text = _ANY.sub(r'\\\1', text)
    text = re.sub(r'&(?=#?\w+;)', r'\\&', text)
    return text


def _line(text):
    """One line as Markdown: escaped text, bold runs as **…**, nothing that starts a list or heading."""
    s = ''.join(p if p in ('\x00', '\x01') else _escape(p) for p in re.split('([\x00\x01])', text))
    # Bold markers hug the text: spaces inside a run move outside it, and empty runs drop.
    s = re.sub('\x00(\\s*)', lambda m: m.group(1) + '\x00', s)
    s = re.sub('(\\s*)\x01', lambda m: '\x01' + m.group(1), s)
    s = re.sub('\x00\x01', '', s)
    s = s.replace('\x00', '**').replace('\x01', '**')
    if _START.match(s):
        s = '\\' + s
    return s.strip()


def quote(source):
    """Blockquote lines: a block's lines joined by hard breaks, blocks separated by an empty quote line."""
    out = []
    for i, bl in enumerate(blocks(source)):
        if i:
            out.append('>')
        lines = [_line(x) for x in bl]
        for k, l in enumerate(lines):
            out.append('> ' + l + ('\\' if k < len(lines) - 1 else ''))
    return out


def plain(source):
    """The text of the source with every tag and all white space removed."""
    text = re.sub(r'<[^>]+>', '', source or '')
    return re.sub(r'\s+', '', htmllib.unescape(text))
