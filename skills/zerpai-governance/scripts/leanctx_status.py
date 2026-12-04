#!/usr/bin/env python3
"""Optional read-only LeanCTX inspection; never modifies configuration."""
import argparse
import json
import re
import shutil
import subprocess

ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def parse_status(output):
    clean = ANSI.sub('', output)
    result = {}
    fields = {
        'shell_gating': ('Shell gating', {'enforce': 'enforce', 'enforced': 'enforce', 'warn': 'warn', 'off': 'off', 'disabled': 'off'}),
        'path_jail': ('Path jail', {'enforced': 'enforced', 'on': 'enforced', 'off': 'off', 'disabled': 'off'}),
        'secret_redaction': ('.env / secrets', {'on': 'on', 'off': 'off', 'enabled': 'on', 'disabled': 'off'}),
    }
    for key, (label, mapping) in fields.items():
        matches = re.findall(r'^\s*' + re.escape(label) + r'\s+(\w+)\b', clean, re.M | re.I)
        result[key] = mapping.get(matches[0].lower(), 'unknown') if len(matches) == 1 else 'unknown'
    return result


def inspect():
    executable = shutil.which('lean-ctx')
    if not executable:
        return {'status': 'NOT_FOUND', 'detail': 'LeanCTX not found on PATH; optional integration.'}
    try:
        proc = subprocess.run([executable, 'security', 'status'], shell=False,
                              capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {'status': 'UNKNOWN', 'detail': 'Status command unavailable or timed out; inspect manually.'}
    if proc.returncode != 0:
        return {'status': 'UNKNOWN', 'exit_code': proc.returncode,
                'detail': 'Status command failed; inspect manually.'}
    fields = parse_status(proc.stdout)
    status = 'OBSERVED' if 'unknown' not in fields.values() else 'UNKNOWN'
    return {'status': status, **fields}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guide', action='store_true', help='Print manual developer setup guidance instead of running LeanCTX')
    args = parser.parse_args()
    if args.guide:
        print('Optional integration. Keep enforcement by default. Prefer developer-reviewed narrow allowlisting.\n'
              'If repeated false positives persist, the developer may explicitly choose warning-only shell gating.\n'
              'Warning-only logs violations but does not block commands. It is a user-level security change.\n'
              'See policies/LEANCTX_COMPATIBILITY_POLICY.md for manual setup, verification and rollback.\n'
              'Agents must not change settings, approve prompts, or bypass a denial.')
        return 0
    result = inspect()
    print(json.dumps(result, indent=2))
    # Informational only: this is not a quality gate, security certification, or execution authorization.
    return 2 if result['status'] == 'UNKNOWN' else 0


if __name__ == '__main__':
    raise SystemExit(main())
