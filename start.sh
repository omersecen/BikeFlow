#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -f .env ]; then
    password=$(openssl rand -hex 24)
    (umask 077 && printf 'POSTGRES_PASSWORD=%s\n' "$password" > .env)
fi
mkdir -p data
if [ ! -s data/bike-sharing.zip ]; then
    curl -fsSL --retry 3 'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip' -o data/bike-sharing.zip.part
    mv data/bike-sharing.zip.part data/bike-sharing.zip
fi
docker compose build web
docker compose up -d --wait web
docker compose logs --tail 2 loader
docker compose port web 8000 | sed 's|^|BikeFlow is ready at http://|'
