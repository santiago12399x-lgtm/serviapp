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

## Producción

Configura `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` y las variables `DB_*` directamente en el alojamiento. En producción no se permite el origen CORS `null` y Django exige una clave secreta y hosts configurados.
