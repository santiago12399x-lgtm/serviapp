#!/usr/bin/env bash
set -euo pipefail

mkdir -p public

cp index.html minijuegos.html style.css minijuegos.css \
  script.js perfil-profesional.js interacciones.js \
  navegacion-app.js mapa.js minijuegos.js \
  arcade-engine.js arcade-renderer.js arcade-controls.js \
  arcade-ruta.js public/

cp -R assets public/

printf 'window.SERVIAPP_API_BASE_URL = "%s";\n' \
  "${SERVIAPP_API_BASE_URL:?SERVIAPP_API_BASE_URL is required}" \
  > public/config.jspublic/config.js
