"""Check trust boundaries and exercise job cleanup with a failed install."""

import os
import pathlib
import shutil
import subprocess
import tempfile
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(params=['site', 'push'])
def workflow(request):
    return (ROOT / f'.github/workflows/{request.param}.yml').read_text()


def test_missing_tools_fail_and_are_named(workflow, tmp_path):
    script = workflow.split('- name: Require tools\n        run: |\n')[1]
    script = textwrap.dedent(script.split('      - ')[0])
    result = subprocess.run(
        [shutil.which('bash'), '-e', '-c', script],
        env={'PATH': str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    tools = ['python3', 'git', 'python3-venv']
    if 'setup-node' in workflow:
        tools.append('node')
    for tool in tools:
        assert f'::error::{tool} is not installed' in result.stdout


def test_every_test_file_is_named_in_a_workflow():
    tracked = subprocess.run(
        ['git', 'ls-files', 'tests/test_*.py'],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    named = ''
    for name in ('push', 'site'):
        text = (ROOT / f'.github/workflows/{name}.yml').read_text()
        named += text.split(' -m pytest -q')[1]
    assert tracked
    assert [path for path in tracked if path not in named.split()] == []


def test_runner(workflow):
    assert ' '.join(
        workflow.split('runs-on: ')[1].split('timeout-')[0].split()
    ) == (
        '>- ${{ github.event.repository.private && vars.CI_RUNNER || '
        "'ubuntu-24.04' }}"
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
