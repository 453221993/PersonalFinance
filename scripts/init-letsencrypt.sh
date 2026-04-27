#!/usr/bin/env bash
# Initialize Let's Encrypt certificate for the configured domain.
# Usage: DOMAIN=your.domain.com EMAIL=you@example.com bash scripts/init-letsencrypt.sh
#
# Phases:
#   1. Render bootstrap nginx config (HTTP only, serves ACME challenge)
#   2. Bring up app + nginx
#   3. Run certbot via webroot to issue the cert
#   4. Render production nginx config (HTTP redirect + HTTPS)
#   5. Reload nginx
set -euo pipefail

DOMAIN="${DOMAIN:?Set DOMAIN, e.g. DOMAIN=example.com}"
EMAIL="${EMAIL:?Set EMAIL, e.g. EMAIL=you@example.com}"

cd "$(dirname "$0")/.."

mkdir -p certbot/conf certbot/www nginx/conf.d data

echo "[1/5] Rendering bootstrap nginx config for ${DOMAIN}..."
sed "s/__DOMAIN__/${DOMAIN}/g" nginx/templates/bootstrap.conf > nginx/conf.d/app.conf

echo "[2/5] Building image and starting app + nginx..."
docker compose up -d --build app
docker compose up -d nginx

echo "[3/5] Requesting Let's Encrypt certificate via webroot..."
docker compose run --rm certbot certonly \
    --webroot -w /var/www/certbot \
    -d "${DOMAIN}" \
    --email "${EMAIL}" \
    --agree-tos --no-eff-email --non-interactive

echo "[4/5] Rendering production nginx config..."
sed "s/__DOMAIN__/${DOMAIN}/g" nginx/templates/production.conf > nginx/conf.d/app.conf

echo "[5/5] Reloading nginx..."
docker compose exec nginx nginx -s reload

echo "Done. Verify with: curl -fsS https://${DOMAIN}/health"
