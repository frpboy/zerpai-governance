import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from regression_registry import register, RegistryError


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    def git(*args):
        subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True)
    git('init', '-q', '-b', 'task/test')
    git('remote', 'add', 'origin', 'https://github.com/frpboy/zerpai-governance.git')
    (root / 'test_example.py').write_text('def test_passes():\n    assert True\n', encoding='utf-8')
    git('add', 'test_example.py')
    git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture')
    return root


def test_registers_passing_committed_test_and_preserves_records(repo, tmp_path):
    registry = tmp_path / 'registry.json'
    registry.write_text(json.dumps({'schemaVersion': 1, 'revision': 'previous', 'records': {'OLD': {'status': 'PENDING', 'requiredTests': ['existing']}}}))
    result = register(registry, repo, 'GOV-REG-001', 'test_example.py', 'test_passes', 'The assertion passes')
    data = json.loads(registry.read_text())
    assert result['status'] == 'VERIFIED'
    assert data['records']['OLD'] == {'status': 'PENDING', 'requiredTests': ['existing']}
    record = data['records']['GOV-REG-001']
    assert record['testPath'] == 'test_example.py' and record['testSelector'] == 'test_passes'
    assert record['expectedOutcome'] == 'The assertion passes' and record['testSha256']
    assert record['verification'] == 'LOCAL_TEST_ONLY_NOT_TRUSTED_CI'
    with pytest.raises(RegistryError):
        register(registry, repo, 'GOV-REG-001', 'test_example.py', 'test_passes', 'duplicate')


def test_refuses_changed_test_and_preserves_registry(repo, tmp_path):
    registry = tmp_path / 'registry.json'
    original = b'{"schemaVersion":1,"revision":"r","records":{}}'
    registry.write_bytes(original)
    (repo / 'test_example.py').write_text('def test_passes():\n    assert False\n', encoding='utf-8')
    with pytest.raises(RegistryError):
        register(registry, repo, 'GOV-REG-002', 'test_example.py', 'test_passes', 'fails')
    assert registry.read_bytes() == original


def test_refuses_test_failure_and_inside_repo_registry(repo, tmp_path):
    registry = tmp_path / 'registry.json'
    with pytest.raises(RegistryError):
        register(registry, repo, 'GOV-REG-003', 'test_example.py', 'test_missing', 'missing')
    assert not registry.exists()
    with pytest.raises(RegistryError):
        register(repo / 'registry.json', repo, 'GOV-REG-004', 'test_example.py', 'test_passes', 'inside')


def test_failed_executed_test_does_not_create_record(repo, tmp_path):
    (repo / 'test_example.py').write_text('def test_passes():\n    assert False\n', encoding='utf-8')
    subprocess.run(['git', '-C', str(repo), 'add', 'test_example.py'], check=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'failing test'], check=True)
    registry = tmp_path / 'registry.json'
    with pytest.raises(RegistryError, match='did not pass'):
        register(registry, repo, 'GOV-REG-005', 'test_example.py', 'test_passes', 'must pass')
    assert not registry.exists()


def test_concurrent_registry_lock_fails_closed(repo, tmp_path):
    registry = tmp_path / 'registry.json'
    lock = tmp_path / 'registry.json.lock'
    lock.write_text('existing operation', encoding='utf-8')
    with pytest.raises(RegistryError, match='locked'):
        register(registry, repo, 'GOV-REG-006', 'test_example.py', 'test_passes', 'must pass')
    assert lock.read_text(encoding='utf-8') == 'existing operation' and not registry.exists()
