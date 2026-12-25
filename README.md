# Threshold & Bar — private podcast feed

A weekly digest on middle- and long-distance running science, hybrid training
for running and triathlon, and strength sports. Audio is written and narrated
automatically each Wednesday afternoon (London) and added here.

## Feed

The repo is public and served by GitHub Pages from `main`, folder `/`. The
feed is <https://jjbalisan.github.io/threshold-and-bar/feed.xml>.

- Pocket Casts: paste the URL into the search bar and subscribe.
- Apple Podcasts: the feed sets `itunes:block`, so it is not in Apple's
  directory and search will not find it. Use Library, then the `…` menu,
  then Follow a Show by URL.
- Other apps: use their add-by-URL option.

Anyone given the URL can subscribe. Episodes carry no personal training
detail (no goals, numbers or injury history), so the feed is safe to hand
to anyone.

## Layout

    episodes.json      the register, one entry per episode, oldest first
    audio/epNNN.mp3    episode audio
    show.json          the show's feed settings (title, categories, guid prefix)
    feed.xml           the RSS feed podcast apps poll
    index.html         page listing the episodes with inline players
    cover-440.jpg      small copy of cover.jpg for the page
    deploy/push.sh     catch-up push, run by launchd (see below)

The feed is built by the shared kit (`podcast-kit`, `bin/build_feed.py`),
which derives the public base URL from the `origin` remote, so
`github.com/<user>/threshold-and-bar` becomes
`https://<user>.github.io/threshold-and-bar`. Override with an argument,
`$FEED_BASE` or `base_url` in `show.json`.

## Adding an episode by hand

    ~/.local/share/threshold-and-bar/venv-mlx/bin/python \
      ~/.local/share/threshold-and-bar/bin/publish_episode.py . --no 2 \
      --title "<title>" --summary "<summary>" --mp3 new.mp3 --keep 52

It switches to main, copies the MP3, appends episodes.json, rebuilds the
feed, commits and pushes.

The command passes `--keep 52`, so the feed and the page hold the
newest 52 episodes, a year of Wednesdays (#16); the weekly scheduled
task must pass it too (#37). Older ones are dropped from the tree,
`episodes.json` and `feed.xml` in a commit of their own ("Drop episodes
A-B, keeping the newest 52"), and only once the kit's Proton Drive
archive copy of each verifies. With the Drive not mounted nothing is
dropped that week; an episode that fails to verify stays, with every
newer one (`keep_refused` in the publish JSON). Dropped MP3s stay in
Git history: there is no history squash here.
`tests/test_publish_keep.py` checks the command above carries the flag
and, where the kit is installed, that a publish onto 59 episodes
leaves the newest 52.

## How episodes get here

A local Claude Code scheduled task (`threshold-and-bar-digest`, Wednesdays
14:00 London) researches the week, renders the MP3 on this Mac, and commits
and pushes it here directly. It needs the Claude desktop app open; if the
app is closed then it runs on next launch.

If that push fails (SSH agent locked, offline), the commit stays local and
`deploy/push.sh` pushes it on the next launchd run: Wednesday 20:30 and
Thursday 09:00.

If the catch-up push fails, read Git's error in the log first. For HTTPS
authentication failures, sign in again. For SSH, check access with
`ssh -T git@github.com`. The hint follows the push URL, which can differ
from the fetch URL. If the remote branch moved, reconcile it by hand.

The LaunchAgent plist lives in
`~/Developer/active/launchd-jobs/threshold-and-bar/`.

Publishing an episode (the scheduled task, `publish_episode.py` and
`deploy/push.sh`) is the one exception to the branch-and-pull-request rule:
episode commits go straight to `main`, because Pages serves the feed from `main`
and an unmerged episode would not reach listeners. Code and config changes go
through a pull request.

Until 24 September 2026 the digest was a Cowork cloud routine working through
a mounted folder. That mount could not delete files, hence the old `gitsafe`
wrapper, now removed.

## CI runners

Every run uses hosted Ubuntu 24.04 by default. While the repo is
private, the repository variable `CI_RUNNER` sends every run to the
runner with that label: Linux x64 with Bash, Git, Python 3 and
python3-venv (the workflow sets up Node there). While the repo is
public the variable is ignored. Never attach a runner to a public repo:
a pull request can change the workflow itself. A missing tool fails the
run by name. Unset the variable to return to hosted runs. Tests use
temporary homes and virtual environments. Push diagnostics use only
local file remotes. Name a new test file in one of the two workflows.
