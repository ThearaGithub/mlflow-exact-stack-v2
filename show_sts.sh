#!/usr/bin/env bash
# Linux version of "Show STS.bat": temporary-credential demo on a live stack.
set -euo pipefail
cd "$(dirname "$0")"

echo "============================================================"
echo "  Service to service  -  a temporary credential, on screen"
echo "============================================================"
echo

if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Start Docker, or run modern_demo.sh first."
  exit 1
fi

if ! docker compose ps --services --status running | grep -qx minio; then
  echo "MinIO is not running. Run modern_demo.sh first, then this file."
  exit 1
fi

echo "  A service proves who it is, is handed a credential that expires,"
echo "  and that credential still reaches only that service's bucket."
echo "  Everything below is read-only: it lists, it does not change data."
echo

if ! docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh; then
  echo
  echo "  The demo failed. Check the stack with: docker compose ps"
  echo "  Details: see README.md, section \"Vault: each service logs in as itself\"."
  exit 1
fi

echo
echo "  Say: Vault gave the service its identity; MinIO exchanged that identity"
echo "  for a key with a deadline; the key never exceeds the parent's permissions."
echo
echo "  The same credential is visible until it is revoked or expires:"
echo "    docker compose run --rm --no-deps --entrypoint sh minio-provision -c \"mc admin user svcacct ls local nessie-svc\""
