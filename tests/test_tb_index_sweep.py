"""Page checks for the copy button (#15) and music credits (#14).

Both run index.html's inline script under node, like test_tb_index.py,
whose helpers they reuse.
"""

import json
import pathlib
import subprocess
import xml.etree.ElementTree as ET

import pytest

from tests import test_tb_index as tb

pytestmark = tb.pytestmark

COPY_HARNESS = pathlib.Path(__file__).resolve().parent / "tb_copy_harness.js"


def _copy_label_after(tmp_path, clicks):
    script = tmp_path / "page.js"
    script.write_text(tb._page_script(), encoding="utf-8")
    times = tmp_path / "clicks.json"
    times.write_text(json.dumps(clicks), encoding="utf-8")
    proc = subprocess.run(
        [tb.NODE, str(COPY_HARNESS), str(script), str(times)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["errors"] == [], out
    return out["label"]


@pytest.mark.parametrize("clicks", [[0], [0, 500], [0, 500, 1000], [0, 1900]])
def test_copy_label_returns_to_copy(tmp_path, clicks):
    assert _copy_label_after(tmp_path, clicks) == "Copy"


def _feed_descriptions():
    """Maps each feed item's audio path to its description text."""
    # The repo's own build output, not untrusted input.
    root = ET.parse(tb.REPO_ROOT / "feed.xml").getroot()  # noqa: S314
    out = {}
    for item in root.iter("item"):
        url = item.find("enclosure").get("url")
        out["audio/" + url.rsplit("/", 1)[1]] = item.find("description").text
    return out


def test_page_shows_the_same_credit_as_the_feed(tmp_path):
    episodes = json.loads(
        (tb.REPO_ROOT / "episodes.json").read_text(encoding="utf-8")
    )
    out = tb._run(tmp_path, {"body": episodes})
    ctx = tb._context(out)
    assert out["unknown"] == [], ctx
    assert out["errors"] == [], ctx
    feed = _feed_descriptions()
    arts = tb._find(out["eplist"], cls="ep")
    assert len(arts) == len(episodes) == len(feed), ctx
    for art in arts:
        src = tb._attr(tb._find(art, tag="audio")[0], "src")
        shown = " ".join(
            n["text"]
            for cls in ("epdesc", "epcredit")
            for n in tb._find(art, cls=cls)
        )
        assert shown == feed[src], src
