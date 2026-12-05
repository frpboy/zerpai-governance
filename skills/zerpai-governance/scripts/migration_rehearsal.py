"""One-time transactional migration rehearsal for an isolated disposable PostgreSQL fixture.

Reuses the release identity guard. NEVER point at staging, production or a real app
database. SQL is an independently reviewed fixture input, not untrusted candidate code.
No deployment or production authorization is granted.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit
from reliability_gate import Blocked, require, read_json, release_check


def disposable_dsn(dsn):
    require(os.environ.get("ZMIRS_DISPOSABLE_FIXTURE")=="1","Explicit disposable fixture authorization required")
    endpoint=urlsplit(dsn)
    require(endpoint.scheme=="postgresql" and endpoint.hostname=="127.0.0.1" and
            endpoint.port==5432 and endpoint.path=="/zmirs_fixture" and
            endpoint.username=="zmirs_fixture" and not endpoint.query and not endpoint.fragment,
            "Only dedicated loopback fixture DB is permitted")
    require(not any(k.upper().startswith("PG") for k in os.environ),"Unexpected libpq environment")
    return dsn


def rehearse(dsn, staging, requested, frontend, backend_digest, migration_dir):
    import psycopg
    from psycopg.rows import dict_row
    dsn=disposable_dsn(dsn)
    with psycopg.connect(dsn,row_factory=dict_row,connect_timeout=5) as conn:
        identity=conn.execute("SELECT current_database() AS db,current_user AS usr,inet_server_port() AS port").fetchone()
        require(identity=={"db":"zmirs_fixture","usr":"zmirs_fixture","port":5432},"Unexpected fixture database identity")
        conn.execute("SET LOCAL lock_timeout = '5s'")
        conn.execute("SET LOCAL statement_timeout = '30s'")
        # Same lock for every rehearsal, not held between releases.
        conn.execute("SELECT pg_advisory_xact_lock(973224602)")
        conn.execute("CREATE TABLE IF NOT EXISTS public.zmirs_migration_rehearsal_ledger (migration_id text PRIMARY KEY, checksum text NOT NULL, release_id text NOT NULL, applied_at timestamptz NOT NULL DEFAULT clock_timestamp())")
        rows=conn.execute("SELECT migration_id,checksum FROM public.zmirs_migration_rehearsal_ledger").fetchall()
        ledger={row["migration_id"]:row["checksum"] for row in rows}
        plan=release_check(staging,requested,frontend,backend_digest,ledger,migration_dir)
        # PL/pgSQL function executes SQL inside the current explicit transaction.
        # COMMIT/ROLLBACK and commands forbidden in functions cannot escape it.
        conn.execute("""CREATE OR REPLACE FUNCTION pg_temp.zmirs_rehearse_sql(script text)
                        RETURNS void LANGUAGE plpgsql AS $fn$
                        BEGIN EXECUTE script; END; $fn$""")
        applied=[]
        for row in plan["pendingMigrations"]:
            path=Path(migration_dir)/(row["id"]+".sql")
            require(path.is_file() and not path.is_symlink(),"Unsafe migration path")
            raw=path.read_bytes()
            require("sha256:"+hashlib.sha256(raw).hexdigest()==row["digest"],"Migration changed after identity validation")
            conn.execute("SELECT pg_temp.zmirs_rehearse_sql(%s)",(raw.decode("utf-8"),))
            conn.execute("INSERT INTO public.zmirs_migration_rehearsal_ledger(migration_id,checksum,release_id) VALUES(%s,%s,%s)",
                         (row["id"],row["digest"],plan["releaseId"]))
            ledger[row["id"]]=row["digest"];applied.append(row["id"])
        actual={row["migration_id"]:row["checksum"] for row in conn.execute("SELECT migration_id,checksum FROM public.zmirs_migration_rehearsal_ledger").fetchall()}
        require(actual==ledger,"Migration ledger altered during execution")
    # Connection context commits only after all validation and SQL succeeded.
    return {"status":"DISPOSABLE_MIGRATION_REHEARSAL_PASS_NOT_DEPLOYMENT",
            "releaseId":plan["releaseId"],"commit":plan["commit"],
            "applied":applied,"previouslyApplied":len(ledger)-len(applied),"productionAuthorized":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("staging","requested","frontend","backend-digest","migration-dir"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args(argv)
    try:
        result=rehearse(os.environ["ZMIRS_REGISTRY_DSN"],read_json(args.staging),
                       read_json(args.requested),args.frontend,args.backend_digest,args.migration_dir)
        print(json.dumps(result,indent=2));return 0
    except Exception as exc:
        # Never reflect a SQL statement, DSN or database error details into shared evidence.
        print(json.dumps({"status":"BLOCKED","reason":type(exc).__name__}),file=sys.stderr)
        return 1


if __name__=="__main__":sys.exit(main())
