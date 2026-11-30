"""More deploy/push.sh failure modes (issues #12 and #28).

Reuses the fixture and helpers in test_push_sh.py. The runner here sets
GIT_CEILING_DIRECTORIES one level above the clone's parent: a ceiling
equal to the working directory does not stop git climbing out of it.
"""

import os
import subprocess

import test_push_sh

repos = test_push_sh.repos
_git = test_push_sh._git
_commit = test_push_sh._commit


def _run_isolated(clone):
    """Runs push.sh for clone; returns the exit code and full output."""
    env = dict(os.environ)
    env["GIT_CEILING_DIRECTORIES"] = str(clone.parent.parent)
    result = subprocess.run(
        ["/bin/bash", str(clone / "deploy" / "push.sh")],
        cwd=clone.parent,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout


def _push_from_other_clone(bare, clone, name):
    other = clone.parent / "other"
    _git("clone", "-q", str(bare), str(other), cwd=clone.parent)
    _commit(other, name)
    _git("push", "-q", "origin", "main", cwd=other)


def test_missing_tracking_ref_is_restored_by_fetch(repos):
    bare, clone = repos
    _commit(clone, "episode")
    _git("update-ref", "-d", "refs/remotes/origin/main", cwd=clone)
    code, out = _run_isolated(clone)
    assert code == 0, out
    assert "pushing 1 commit(s)" in out, out
    assert _git("rev-parse", "main", cwd=bare) == _git(
        "rev-parse", "main", cwd=clone
    )


# Issue #28: fetch fails, origin/main is stale, so the divergence check
# passes; the push then reaches the remote and is rejected.


def test_rejected_push_after_failed_fetch_is_not_blamed_on_ssh(repos):
    bare, clone = repos
    _push_from_other_clone(bare, clone, "pr")
    pr = _git("rev-parse", "main", cwd=bare)
    _commit(clone, "episode")
    gone = str(clone.parent / "gone")
    _git("remote", "set-url", "origin", gone, cwd=clone)
    _git("config", "remote.origin.pushurl", str(bare), cwd=clone)
    code, out = _run_isolated(clone)
    assert code == 1, out
    assert "fetch failed, continuing" in out, out
    assert "pushing 1 commit(s)" in out, out
    assert "ssh -T" not in out, out
    assert "non-fast-forward" in out, out
    assert _git("rev-parse", "main", cwd=bare) == pr


def test_unreachable_remote_keeps_the_ssh_hint(repos):
    _, clone = repos
    _commit(clone, "episode")
    gone = str(clone.parent / "gone")
    _git("remote", "set-url", "origin", gone, cwd=clone)
    code, out = _run_isolated(clone)
    assert code == 1, out
    assert "PUSH FAILED (check: ssh -T git@github.com)" in out, out
    assert "non-fast-forward" not in out, out
