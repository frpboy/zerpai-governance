"""Register owner-run regression tests in an external local registry.

This records a local test result; it is not an authenticated CI attestation.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from reliability_gate import repo_identity
from zmirs_checks import path_ok


class RegistryError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise RegistryError(reason)


def register(registry, repo, record_id, test_path, selector, expected):
    root, identity = repo_identity(repo)
    registry = Path(registry).resolve()
    require(not registry.is_relative_to(root) and registry.parent.is_dir(), 'Registry must be outside the repository in an existing directory')
    require(isinstance(record_id, str) and re.fullmatch(r'[A-Z][A-Z0-9-]{2,63}', record_id), 'Invalid record ID')
    require(isinstance(test_path, str) and path_ok(test_path) and test_path.endswith('.py'), 'Invalid test path')
    require(isinstance(selector, str) and re.fullmatch(r'(?:[A-Za-z_][A-Za-z0-9_]*::)?test_[A-Za-z0-9_]+', selector), 'Invalid test selector')
    require(isinstance(expected, str) and 0 < len(expected.strip()) <= 500, 'Expected outcome required')
    path = root / test_path
    require(not any(p.is_symlink() for p in (path, *path.parents) if p != root and p.is_relative_to(root)), 'Symlink test path unsupported')
    require(path.is_file(), 'Test file missing')

    def git(*args):
        try:
            return subprocess.run(['git', '-C', str(root), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        except subprocess.CalledProcessError as exc:
            raise RegistryError('Committed test source unavailable') from exc

    head = git('rev-parse', 'HEAD').decode().strip()
    source = git('show', head + ':' + test_path)
    try:
        git('diff', '--exit-code', head, '--', ':(literal)' + test_path)
    except RegistryError as exc:
        raise RegistryError('Working test differs from committed source') from exc
    working = path.read_bytes()
    require(('def ' + selector.split('::')[-1] + '(').encode() in source, 'Selected test not found in source')
    digest = hashlib.sha256(source).hexdigest()
    lock = registry.with_name(registry.name + '.lock')
    try:
        lock_fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise RegistryError('Registry is locked; reconcile before retry') from exc
    os.close(lock_fd)
    temp = None
    try:
        before = registry.read_bytes() if registry.exists() else None
        try:
            data = json.loads(before.decode('utf-8-sig')) if before is not None else {'schemaVersion': 1, 'revision': 'initial', 'records': {}}
        except (UnicodeError, ValueError) as exc:
            raise RegistryError('Invalid registry JSON') from exc
        require(isinstance(data, dict) and data.get('schemaVersion') == 1 and isinstance(data.get('revision'), str) and isinstance(data.get('records'), dict), 'Invalid registry schema')
        require(record_id not in data['records'], 'Record ID already exists')
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        try:
            result = subprocess.run([sys.executable, '-m', 'pytest', '-p', 'no:cacheprovider', '-q', test_path + '::' + selector], cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RegistryError('Local test did not complete') from exc
        require(result.returncode == 0 and re.search(r'\b[1-9][0-9]* passed\b', result.stdout) and not re.search(r'\b[1-9][0-9]* (?:skipped|xfailed|xpassed)\b', result.stdout), 'Local test did not pass without skips')
        require(git('rev-parse', 'HEAD').decode().strip() == head and path.read_bytes() == working, 'Test source changed during verification')
        current = registry.read_bytes() if registry.exists() else None
        require(current == before, 'Registry changed concurrently')
        data['records'][record_id] = {'status': 'VERIFIED', 'requiredTests': [record_id], 'repository': identity, 'sourceRevision': head,
            'testPath': test_path, 'testSelector': selector, 'testSha256': digest, 'expectedOutcome': expected,
            'verification': 'LOCAL_TEST_ONLY_NOT_TRUSTED_CI'}
        data['revision'] = uuid.uuid4().hex
        raw = (json.dumps(data, indent=2, ensure_ascii=True) + '\n').encode('utf-8')
        fd, name = tempfile.mkstemp(prefix='.registry-', dir=registry.parent)
        temp = Path(name)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        require((registry.read_bytes() if registry.exists() else None) == before, 'Registry changed concurrently')
        os.replace(temp, registry)
        temp = None
        return {'status': 'VERIFIED', 'recordId': record_id, 'verification': 'LOCAL_TEST_ONLY_NOT_TRUSTED_CI'}
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('registry', 'repo', 'record-id', 'test-path', 'selector', 'expected'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(register(args.registry, args.repo, args.record_id, args.test_path, args.selector, args.expected)))
        return 0
    except (RegistryError, ValueError) as exc:
        print('BLOCKED: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
