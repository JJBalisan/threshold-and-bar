"""Keep the hand-written page within .editorconfig's 80 columns (#21)."""

import pathlib
import re
import sys

PAGE = pathlib.Path(__file__).resolve().parent.parent / "index.html"
# Put the unbreakable Google Fonts URL on a line of its own. No other
# attributes, prose or CSS can share that exception.
FONT = re.compile(
    r' *href="https://fonts\.googleapis\.com/css2\?[^"\s]+"(?:>)?'
)


def violations(text):
    for number, line in enumerate(text.splitlines(), 1):
        width = len(line.expandtabs(8))
        if width > 80 and not FONT.fullmatch(line):
            yield f"index.html:{number}: {width} columns (limit 80)"


def test_page_width():
    assert not list(violations(PAGE.read_text(encoding="utf-8")))


def test_only_a_standalone_font_url_can_exceed_80():
    url = 'href="https://fonts.googleapis.com/css2?family=' + 'a' * 70 + '"'
    assert not list(violations('x' * 80 + '\n    ' + url + '>'))
    for bad in ('x' * 81, '\t' + 'x' * 73, url + ' id="other"', url + ' text'):
        assert len(list(violations(bad))) == 1


if __name__ == "__main__":
    errors = list(violations(PAGE.read_text(encoding="utf-8")))
    if errors:
        sys.exit("\n".join(errors))
