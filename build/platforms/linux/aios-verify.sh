#!/bin/sh
# Independent evidence verifier (apps/verifier-cli). Runs on the Node.js runtime inside AIOS, so an
# auditor needs nothing else installed:  aios-verify.sh export.zip [more.zip] [--json]
# Lives in <AIOS folder>/resources/verifier/.
here=$(cd "$(dirname "$0")" && pwd)
ELECTRON_RUN_AS_NODE=1 exec "$here/../../aios" "$here/dist/cli.js" "$@"
