# Configuración local de Django

1. Copia `.env.example` como `.env` en esta carpeta (`backend`).
2. Completa `DB_PASSWORD` con la contraseña local de PostgreSQL. `DJANGO_SECRET_KEY` debe ser una clave larga distinta por entorno.
3. Instala dependencias y prepara la base de datos:

   ```powershell
   py -m pip install -r requirements.txt
   py manage.py migrate
   py manage.py runserver 127.0.0.1:8000
   ```

El archivo `.env` está ignorado por Git. No publiques sus valores ni los pongas en el frontend.

## Publicar en Render

El archivo `../render.yaml` prepara tres recursos conectados: la página estática, la API Django y PostgreSQL. Render construye la página desde una lista permitida de HTML, CSS y JavaScript; no publica la carpeta del backend ni la base SQLite local.

1. Sube el repositorio a GitHub con `render.yaml` en la raíz.
2. Crea/inicia sesión en Render y elige **New > Blueprint**. Conecta el repositorio `serviapp` y confirma el Blueprint `render.yaml`.
3. Revisa el costo mensual que Render muestra antes de confirmar. La configuración usa servidor Django pagado, PostgreSQL pagado y 1 GB de disco persistente para archivos. El sitio estático no tiene costo de alojamiento.
4. Espera a que los tres recursos terminen de desplegar. El Blueprint conecta automáticamente las URL públicas, CORS y la base de datos.
5. Crea el administrador desde **Shell** del servicio `serviapp-api` ejecutando `python manage.py createsuperuser`.
6. Prueba registro, inicio de sesión, perfiles, chat, reseñas y administración desde la URL pública de `serviapp-web`.

El disco conserva las cargas entre reinicios. En producción solo se sirven públicamente las fotos de perfil y de trabajos (`usuarios/`, `perfiles/`, `trabajos/`); las evidencias de casos (`casos/`) quedan privadas. Para usar evidencias en línea hace falta conectar un almacenamiento de objetos con acceso controlado.

## Otras opciones de producción

No subas el archivo `.env` ni pongas sus valores en el frontend:

- `DJANGO_SECRET_KEY`: secreto nuevo y exclusivo del entorno de producción.
- `DJANGO_DEBUG=False`.
- `DJANGO_ALLOWED_HOSTS`: nombres de dominio del backend, separados por comas.
- `CORS_ALLOWED_ORIGINS`: dominios HTTPS exactos del frontend; elimina `null` y localhost.
- `CSRF_TRUSTED_ORIGINS`: dominios HTTPS que usan el panel Django.
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`: credenciales de PostgreSQL de producción.
- `DJANGO_SECURE_SSL_REDIRECT=True`: úsalo cuando el dominio ya responda por HTTPS.
- `DJANGO_BEHIND_HTTPS_PROXY=True`: solo si el proveedor termina TLS detrás de un proxy que envía `X-Forwarded-Proto`.

En el frontend, `config.js` permite indicar la URL base del backend si se alojan en dominios diferentes. Si comparten dominio y el proveedor enruta `/api/` hacia Django, déjalo vacío.

Después de configurar el alojamiento y antes de abrirlo al público:

1. Instala `backend/requirements.txt` y ejecuta `python manage.py migrate`.
2. Crea una cuenta administrativa con `python manage.py createsuperuser`.
3. Ejecuta `python manage.py check --deploy` y resuelve los avisos aplicables al proveedor.
4. Ejecuta `python manage.py collectstatic` y sirve `staticfiles/` por HTTPS.
5. Configura almacenamiento persistente y privado para `MEDIA_ROOT` (fotos de perfiles, trabajos y evidencias). La carpeta local del contenedor puede borrarse al reiniciar.
6. Comprueba registro e inicio de sesión, flujo de solicitudes, chat, reportes, reseñas y panel administrativo con roles normales y administrativos.
7. Configura copias de seguridad de PostgreSQL y del almacenamiento de imágenes.

En producción se activan cookies seguras, redirección HTTPS, HSTS, protección contra MIME sniffing y encabezados de seguridad. `DJANGO_HSTS_SUBDOMAINS` y `DJANGO_HSTS_PRELOAD` quedan desactivados por defecto para no afectar otros subdominios sin confirmarlo.

El proveedor usa dominios `onrender.com` generados al crear los recursos. Puedes conectar un dominio propio más adelante desde Render.
