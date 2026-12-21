"""Check trust boundaries and exercise job cleanup with a failed install."""

import os
import pathlib
import subprocess
import tempfile
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(params=['site', 'push'])
def workflow(request):
    return (ROOT / f'.github/workflows/{request.param}.yml').read_text()


def test_runner(workflow):
    assert ' '.join(
        workflow.split('runs-on: ')[1].split('timeout-')[0].split()
    ) == (
        ">- ${{ fromJSON(vars.CI_RUNNER == 'self-hosted' && "
        "github.ref == 'refs/heads/main' && github.event_name == 'push' && "
        """'["self-hosted","Linux","X64"]' || '["ubuntu-24.04"]') }}"""
    )
    assert 'persist-credentials: false' in workflow
    assert 'pull_request_target' not in workflow


def test_isolation(workflow):
    for line in (
        'GIT_CONFIG_NOSYSTEM: "1"',
        'GIT_CONFIG_GLOBAL: /dev/null',
        'GIT_TERMINAL_PROMPT: "0"',
        'PIP_NO_CACHE_DIR: "1"',
        'PIP_CONFIG_FILE: /dev/null',
        'PYTHONNOUSERSITE: "1"',
        'python3 --version',
        'export TMPDIR="$work"',
        'export HOME="$work"',
    ):
        assert line in workflow


def test_failed_setup_cleans_only_its_own_directory(workflow):
    script = textwrap.dedent(workflow.split('        run: |\n')[-1])
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        stub = root / 'python3'
        stub.write_text('#!/bin/bash\n[[ "$1" == --version ]] || exit 42\n')
        stub.chmod(0o700)
        env = dict(
            os.environ, RUNNER_TEMP=directory, PATH=f'{root}:/usr/bin:/bin'
        )
        result = subprocess.run(
            ['bash', '-c', script], env=env, cwd=root, check=False
        )
        assert result.returncode == 42
        assert list(root.iterdir()) == [stub]


def test_shfmt_writes():
    source = (ROOT / '.pre-commit-config.yaml').read_text()
    assert 'args: [--write, -i, "2", -ci, -bn, -sr]' in source
