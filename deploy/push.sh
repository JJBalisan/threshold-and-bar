#!/bin/bash
#
# Catch-up push for the weekly digest. The local scheduled task normally pushes
# straight after rendering; this only has work to do when that push failed
# (SSH agent locked, offline), leaving a commit ahead of origin.
#
# Run by launchd (see launchd-jobs/threshold-and-bar), which sends stdout and
# stderr to the same log file.

set -u

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly REPO
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

#######################################
# Writes an error message to stderr.
# Arguments:
#   The message.
# Outputs:
#   Writes the message to stderr.
#######################################
err() {
  echo "$*" >&2
}

#######################################
# Suggests a check for the effective push destination. Never print the
# URL here, since it may contain credentials. Multiple destinations can
# use different transports, so leave those to Git's own diagnostics.
#######################################
push_failure() {
  local url
  url="$(git remote get-url --push --all origin 2> /dev/null)" || url=''
  case "${url}" in
    *$'\n'*) err "PUSH FAILED" ;;
    https://*)
      err "PUSH FAILED (HTTPS: if authentication failed, sign in again)"
      ;;
    ssh://* | git+ssh://* | ssh+git://*)
      err "PUSH FAILED (check: ssh -T git@github.com)"
      ;;
    *://*) err "PUSH FAILED" ;;
    *)
      # Git also accepts scp-style SSH addresses, e.g. git@host:repo.
      # Exclude helper::address without mistaking [::1] for a helper.
      if [[ "${url}" =~ ^[^/:]+: &&
        ! "${url}" =~ ^[a-zA-Z0-9][a-zA-Z0-9+.-]*:: ]]; then
        err "PUSH FAILED (check: ssh -T git@github.com)"
      else
        err "PUSH FAILED"
      fi
      ;;
  esac
}

#######################################
# Pushes commits on main that origin does not have yet.
# Globals:
#   REPO
# Arguments:
#   None.
# Outputs:
#   Writes progress to stdout and failures to stderr.
# Returns:
#   Exits 0 when there is nothing to push or the push succeeds, 1 when
#   git cannot compare main with origin/main (which includes a missing
#   repo), main has diverged from origin/main, or the push fails. A failed
#   fetch is reported but not fatal. Only main counts, whatever branch is
#   checked out.
#######################################
main() {
  local ahead behind counts push_out

  echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z')  ${REPO}"
  # REPO is set only by a cd that succeeded, so this cannot fail; if the
  # repo is missing, REPO is empty, cd "" is a no-op and rev-list fails.
  # shellcheck disable=SC2164
  cd "${REPO}"

  git fetch --quiet origin || err "fetch failed, continuing"

  # Prints "<ahead>\t<behind>": commits only on main, then only on
  # origin/main. Full refnames so a file or tag named main cannot match.
  # Any failure is an error, never "nothing to push".
  if ! counts="$(git rev-list --left-right --count \
    refs/heads/main...refs/remotes/origin/main)"; then
    err "cannot compare main with origin/main"
    exit 1
  fi
  read -r ahead behind <<< "${counts}"
  if [[ ! "${ahead}" =~ ^[0-9]+$ || ! "${behind}" =~ ^[0-9]+$ ]]; then
    err "unexpected rev-list output: ${counts}"
    exit 1
  fi

  if ((ahead == 0)); then
    echo "nothing to push"
    exit 0
  fi
  if ((behind > 0)); then
    err "main has diverged from origin/main (${ahead} ahead, ${behind}" \
      "behind): rebase or merge by hand"
    exit 1
  fi

  echo "pushing ${ahead} commit(s)"
  # C locale so the rejection text below is matched whatever the locale.
  if push_out="$(LC_ALL=C git push origin \
    refs/heads/main:refs/heads/main 2>&1)"; then
    [[ -n "${push_out}" ]] && echo "${push_out}"
    echo "ok -> $(git rev-parse --short refs/heads/main)"
  else
    [[ -n "${push_out}" ]] && err "${push_out}"
    # A stale origin/main (fetch failed) passes the divergence check above,
    # so a rejection can still land here; it is not an SSH problem.
    if [[ "${push_out}" == *"(fetch first)"* ||
      "${push_out}" == *"(non-fast-forward)"* ]]; then
      err "PUSH REJECTED: origin/main has moved on (non-fast-forward);" \
        "fetch, then rebase or merge by hand"
    else
      push_failure
    fi
    exit 1
  fi
}

main "$@"
