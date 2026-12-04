#!/usr/bin/env bash
# Deploys public/ to https://guzerchuk.site/demo/avtoelektrik/
exec "$(dirname "$0")/../deploy.sh" avtoelektrik "$@"
