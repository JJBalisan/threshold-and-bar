"""The documented publish keeps the newest 52 episodes (#16).

JJ chose podcast-kit's count bound, `publish_episode.py --keep 52`, so
the feed and the Pages site hold a year of episodes. The first check
reads the command from README.md and runs anywhere. The second runs
that command, through the kit's real publisher, on a throwaway feed of
59 episodes plus a new one; it skips where the kit is not installed.
Nothing leaves the machine: origin is a bare repository and the archive
"Drive" is a folder, both under tmp_path.
"""

import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEEP = 52
GIT_ID = ["-c", "user.name=Test", "-c", "user.email=test@example.invalid"]


def readme_command(text=None):
    """Returns the argv of README.md's "Adding an episode by hand" block."""
    if text is None:
        text = (ROOT / "README.md").read_text(encoding="utf-8")
    section = text.split("## Adding an episode by hand", 1)[1]
    block = re.search(r"\n\n((?:    .*\n)+)", section)
    assert block, "README.md has no indented publish command"
    return shlex.split(block.group(1).replace("\\\n", " "))


def keep_value(argv):
    """Returns the integer after --keep in argv, or None."""
    for flag, value in zip(argv, argv[1:]):
        if flag == "--keep":
            return int(value)
    return None


def test_readme_publish_passes_keep_52():
    assert keep_value(readme_command()) == KEEP


def test_readme_command_parser_sees_a_continued_keep():
    text = (
        "## Adding an episode by hand\n\n"
        "    python \\\n      publish.py . --no 2 \\\n"
        "      --keep 7 --mp3 new.mp3\n\nIt switches to main.\n"
    )
    assert keep_value(readme_command(text)) == 7
    assert keep_value(["publish.py", "--no", "2"]) is None


def _git(repo, *args):
    return subprocess.run(
        ["git", *GIT_ID, "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _entry(no):
    return {
        "no": no,
        "guid": f"threshold-and-bar-ep{no:03d}",
        "date": f"2025-{1 + (no - 1) // 28:02d}-{1 + (no - 1) % 28:02d}",
        "title": f"Episode {no}",
        "summary": f"Fixture episode {no}.",
        "file": f"audio/ep{no:03d}.mp3",
        "bytes": 16,
        "duration": "00:01:31",
    }


def _feed(tmp_path, count):
    """Makes a feed repo of count episodes, cloned from a bare origin."""
    seed = tmp_path / "seed"
    (seed / "audio").mkdir(parents=True)
    for name in ("show.json", "cover.jpg"):
        shutil.copy(ROOT / name, seed / name)
    entries = [_entry(no) for no in range(1, count + 1)]
    for e in entries:
        (seed / e["file"]).write_bytes(f"episode {e['no']:7d}\n".encode())
    (seed / "episodes.json").write_text(
        json.dumps(entries, indent=2) + "\n", encoding="utf-8"
    )
    _git(tmp_path, "init", "-q", "-b", "main", str(seed))
    _git(seed, "add", "-A")
    _git(seed, "commit", "-q", "-m", "seed")
    bare = tmp_path / "origin.git"
    _git(tmp_path, "clone", "-q", "--bare", str(seed), str(bare))
    repo = tmp_path / "repo"
    _git(tmp_path, "clone", "-q", str(bare), str(repo))
    return repo, bare


def _mp3(path):
    """Writes 91 s of silence: the kit refuses anything under 90 s."""
    subprocess.run(
        [
            "ffmpeg", "-loglevel", "error", "-f", "lavfi",
            "-i", "anullsrc=r=24000:cl=mono", "-t", "91",
            "-b:a", "8k", str(path),
        ],
        check=True,
    )  # fmt: skip


def _published_argv(argv, repo, no, mp3):
    """Fills the README command's placeholders for one fixture publish."""
    filled = {".": str(repo), "2": str(no), "new.mp3": str(mp3)}
    filled["<title>"] = "The new one"
    filled["<summary>"] = "A fixture episode."
    out = []
    for before, word in zip(["", *argv], argv):
        if word == "2" and before != "--no":
            out.append(word)
        else:
            out.append(filled.get(word, os.path.expanduser(word)))
    return out


def _run_publish(tmp_path, argv):
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text(
        "[user]\n\tname = Test\n\temail = test@example.invalid\n"
    )
    drive = tmp_path / "drive"
    drive.mkdir()
    env = dict(
        os.environ,
        PODCAST_DRIVE_ROOT=str(drive),
        FEED_BASE="https://example.github.io/threshold-and-bar",
        GIT_CEILING_DIRECTORIES=str(tmp_path),
        GIT_CONFIG_GLOBAL=str(gitconfig),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
        PYTHONDONTWRITEBYTECODE="1",  # write nothing into the kit's clone
    )
    return subprocess.run(
        [argv[0], "-B", *argv[1:]],
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        stdin=subprocess.DEVNULL,
        check=False,
    )


def _numbers(tree_text):
    return [e["no"] for e in json.loads(tree_text)]


def test_publish_leaves_the_newest_52(tmp_path):
    argv = readme_command()
    python, script = (os.path.expanduser(a) for a in argv[:2])
    if not (os.path.isfile(python) and os.path.isfile(script)):
        pytest.skip("podcast-kit is not installed where README.md says")
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("ffmpeg and ffprobe are needed for a real MP3")
    repo, bare = _feed(tmp_path, 59)
    mp3 = tmp_path / "new.mp3"
    _mp3(mp3)
    run = _run_publish(tmp_path, _published_argv(argv, repo, 60, mp3))
    detail = f"exit {run.returncode}\n{run.stderr[-2000:]}"
    assert run.returncode == 0, detail
    want = list(range(60 - KEEP + 1, 61))
    eps = (repo / "episodes.json").read_text(encoding="utf-8")
    assert _numbers(eps) == want, detail
    feed = (repo / "feed.xml").read_text(encoding="utf-8")
    assert feed.count("<item>") == KEEP
    mp3s = sorted(p.name for p in (repo / "audio").glob("ep*.mp3"))
    assert mp3s == [f"ep{no:03d}.mp3" for no in want]
    # What reached origin, which Pages serves, holds the same 52.
    assert _numbers(_git(bare, "show", "main:episodes.json")) == want


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
