"""Enforce .editorconfig's 80 columns on hand-written files (#21)."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Only the page's standalone Google Fonts href can exceed the limit.
FONT = re.compile(
    r' *href="https://fonts\.googleapis\.com/css2\?[^"\s]+"(?:>)?'
)


def violations(text, name="index.html"):
    for number, line in enumerate(text.splitlines(), 1):
        width = len(line.expandtabs(8))
        if width <= 80 or (name == "index.html" and FONT.fullmatch(line)):
            continue
        yield f"{name}:{number}: {width} columns (limit 80)"


def check(paths):
    for name in paths:
        text = (ROOT / name).read_text(encoding="utf-8")
        yield from violations(text, name)


def test_page_width():
    assert not list(check(["index.html"]))


def test_only_a_standalone_font_url_can_exceed_80():
    url = 'href="https://fonts.googleapis.com/css2?family=' + 'a' * 70 + '"'
    assert not list(violations('x' * 80 + '\n    ' + url + '>'))
    for bad in ('x' * 81, '\t' + 'x' * 73, url + ' id="other"', url + ' text'):
        assert len(list(violations(bad))) == 1
    assert len(list(violations(url, "README.md"))) == 1


def test_check_reports_each_file_and_line(tmp_path):
    paths = [tmp_path / "test file.js", tmp_path / ".gitignore"]
    for p in paths:
        p.write_bytes(b"short\r\n" + b"x" * 81)
    assert list(check(paths)) == [
        f"{p}:2: 81 columns (limit 80)" for p in paths
    ]


if __name__ == "__main__":
    errors = list(check(sys.argv[1:] or ["index.html"]))
    if errors:
        sys.exit("\n".join(errors))
