"""More deploy/push.sh failure modes (issues #12 and #28).

Reuses the isolated runner, fixture and helpers in test_push_sh.py.
"""

import pytest
import test_push_sh

repos = test_push_sh.repos
_git = test_push_sh._git
_commit = test_push_sh._commit


def _push_from_other_clone(bare, clone, name):
    other = clone.parent / "other"
    _git("clone", "-q", str(bare), str(other), cwd=clone.parent)
    _commit(other, name)
    _git("push", "-q", "origin", "main", cwd=other)


def test_missing_tracking_ref_is_restored_by_fetch(repos):
    bare, clone = repos
    _commit(clone, "episode")
    _git("update-ref", "-d", "refs/remotes/origin/main", cwd=clone)
    code, out = test_push_sh._run_raw(clone)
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
    code, out = test_push_sh._run_raw(clone)
    assert code == 1, out
    assert "fetch failed, continuing" in out, out
    assert "pushing 1 commit(s)" in out, out
    assert "ssh -T" not in out, out
    assert "non-fast-forward" in out, out
    assert _git("rev-parse", "main", cwd=bare) == pr


@pytest.mark.parametrize(
    "url",
    [
        "git@github.com:example/feed.git",
        "ssh://git@github.com/feed",
        "git@[::1]:feed",
    ],
)
def test_ssh_push_failure_keeps_the_ssh_hint(repos, url):
    _, clone = repos
    _commit(clone, "episode")
    _git("config", "remote.origin.pushurl", url, cwd=clone)
    code, out = test_push_sh._run_raw(clone)
    assert code == 1, out
    assert "PUSH FAILED (check: ssh -T git@github.com)" in out, out
    assert "HTTPS" not in out
    assert "non-fast-forward" not in out, out


def test_multiple_push_urls_leave_the_diagnosis_to_git(repos):
    _, clone = repos
    _commit(clone, "episode")
    for url in ("https://example.invalid/a", "git@example.invalid:b"):
        _git("config", "--add", "remote.origin.pushurl", url, cwd=clone)
    code, out = test_push_sh._run_raw(clone)
    assert code == 1, out
    assert "PUSH FAILED" in out.splitlines()
    assert "ssh -T" not in out and "sign in" not in out


def test_push_url_rewrite_uses_effective_transport(repos):
    bare, clone = repos
    _commit(clone, "episode")
    _git(
        "config",
        "url.https://example.invalid/feed.pushInsteadOf",
        str(bare),
        cwd=clone,
    )
    code, out = test_push_sh._run_raw(clone)
    assert code == 1, out
    assert "HTTPS" in out and "sign in" in out
    assert "ssh -T" not in out


@pytest.mark.parametrize("helper", ["example", "1h"])
def test_remote_helper_is_not_ssh(repos, helper):
    _, clone = repos
    _commit(clone, "episode")
    _git("config", "remote.origin.pushurl", f"{helper}::feed", cwd=clone)
    code, out = test_push_sh._run_raw(clone)
    assert code == 1, out
    assert "PUSH FAILED" in out.splitlines()
    assert "ssh -T" not in out
