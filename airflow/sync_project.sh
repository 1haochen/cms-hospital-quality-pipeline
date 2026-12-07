#!/usr/bin/env bash
# Copy the pipeline code into include/ so Docker can see it (the build context
# is this folder). Run before `astro dev start` / `astro dev restart`.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf include/extract include/hospital_quality
mkdir -p include
rsync -a --exclude '__pycache__' --exclude 'files' --exclude '*.db' --exclude 'state.json' ../extract/ include/extract/
rsync -a --exclude 'target' --exclude 'dbt_packages' --exclude 'logs' ../dbt/hospital_quality/ include/hospital_quality/
# Snowflake private key (git-ignored). Override with SNOWFLAKE_KEY_SRC=/path/to/rsa_key.p8
KEY_SRC="${SNOWFLAKE_KEY_SRC:-$(grep '^SNOWFLAKE_PRIVATE_KEY_PATH=' ../.env | cut -d= -f2-)}"
cp "${KEY_SRC/#\~/$HOME}" include/rsa_key.p8
echo "Synced extract/, dbt project and key into include/"
