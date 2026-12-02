#!/usr/bin/env bash
set -euo pipefail

# Publish only the static frontend files; never expose the backend or local DB.
mkdir -p public
cp index.html minijuegos.html style.css minijuegos.css \
  script.js perfil-profesional.js interacciones.js mapa.js \
  minijuegos.js arcade-engine.js arcade-renderer.js arcade-controls.js public/

printf 'window.SERVIAPP_API_BASE_URL = "%s";\n' "${SERVIAPP_API_BASE_URL:?SERVIAPP_API_BASE_URL is required}" > public/config.js
