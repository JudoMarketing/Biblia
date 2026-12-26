# Plan: el audio en Cloudflare R2

Por qué: el sitio pesa unos 790 MB y Vercel limita los archivos estáticos a 1 GB (plan Pro); 1 y 2 Crónicas lo pasarían. Además git guarda cada versión de cada audio. R2 no cobra la descarga y su cuota gratis (10 GB guardados, 1 millón de escrituras y 10 millones de lecturas al mes) alcanza para toda la Biblia.

## Lo que ya está hecho y comprobado (diciembre de 2026)

- Bucket `biblia-audio` (clase Standard) en la cuenta de Cloudflare donde está godhome.app.
- Dominio propio conectado: `https://audio.godhome.app` (con el proxy de Cloudflare; la dirección r2.dev queda apagada).
- CORS del bucket: orígenes `https://biblia.godhome.app` y `https://biblia-gilt.vercel.app`, métodos GET y HEAD, encabezado permitido `Range`, encabezados expuestos `Content-Range, Content-Length, Accept-Ranges, ETag`, 86400 s. Comprobado con un preflight y con un GET: responde bien.
- Clave de R2 con permiso Object Read & Write solo sobre `biblia-audio`. Esas claves solo sirven por la vía S3 (la API general de Cloudflare las rechaza con «Authentication error»).

## Variables del entorno de Claude (JudoMarketing)

- `R2_ACCOUNT_ID` y `R2_BUCKET`: no son secretas; ya están guardadas.
- `R2_ACCESS_KEY_ID` y `R2_SECRET_ACCESS_KEY`: las guarda el usuario en la configuración del entorno, sección Environment variables. Llegan solo a una sesión nueva.
- Nunca imprimirlas ni escribirlas en archivos, registros o mensajes; comprobarlas solo con `[ -n "$R2_ACCESS_KEY_ID" ]`. Las variables de Vercel no se tocan (el usuario borra de Vercel las dos de R2 que puso allí por error; `PROGRESO_SECRETO` no se toca nunca).

## Estado (26 de diciembre de 2026)

- Pasos 1 a 4 hechos: el PR 13 está en producción y el usuario comprobó que suena bien en un iPhone.
- Paso 5: el segundo PR saca `sitio/audio` (de 789 MB a 3,6 MB). Antes se bajaron de R2 los 351 audios enteros y son iguales byte por byte a los del repositorio. Las herramientas ya no miran `sitio/audio`: un audio cuenta como grabado si `salida/tiempos` tiene su nombre en R2.
- La tarea mensual se volvió a crear con los pasos de R2.
- El `R2_ACCOUNT_ID` que se guardó primero en el entorno no servía: el endpoint S3 cortaba la conexión TLS. Si vuelve a pasar, revisar ese valor.
- Cambio al diseño: 116 audios (Génesis, Éxodo, Levítico y la introducción general) no tienen huella en `salida/tiempos`; su nombre usa el SHA-1 del archivo.

## Diseño

- Endpoint S3: `https://$R2_ACCOUNT_ID.r2.cloudflarestorage.com`, región `auto`, con boto3 (`pip install boto3`).
- Nombres que cambian cuando cambia el audio, para que ninguna caché sirva una versión vieja: `<id>-<huella8>.mp4`, con los 8 primeros caracteres de la huella que generar.py guarda en `salida/tiempos/<id>.json`.
- Cada objeto con `Content-Type: audio/mp4` y `Cache-Control: public, max-age=31536000, immutable`.
- El nombre de cada audio va en contenido.json (armar.py --tiempos), y la página arma la URL con él.

## Pasos

1. Subir los 351 audios de `sitio/audio` con sus nombres nuevos. Primero uno de prueba.
2. Comprobar cada uno desde `https://audio.godhome.app/<nombre>`: tamaño, tipo, un pedido por rangos (206) y los encabezados CORS con `Origin: https://biblia.godhome.app`.
3. Código:
   - página: `urlAudio` usa la dirección de R2 y el nombre de contenido.json;
   - `sw.js`: atender también el origen del audio, pedirlo con `mode: "cors"` y envolver la respuesta (el arreglo del PR 12 sigue valiendo);
   - `sitio.py`: la política de seguridad suma `https://audio.godhome.app` en `media-src` y `connect-src`;
   - pruebas: un segundo servidor local que haga de origen del audio, con CORS, y todas las pruebas de siempre;
   - `generar.py` / `publicar.sh` y la tarea mensual: suben a R2 los audios nuevos.
4. PR como borrador. En esa versión el audio sigue también en Vercel, como respaldo. No se une sin la aprobación del usuario.
5. Con todo comprobado en producción, un segundo PR saca el audio de `sitio/` (el sitio baja a unos 5 MB). La historia de git conserva el audio viejo; no se reescribe.

## Para retomar en una sesión nueva

Abrir una sesión nueva en el entorno JudoMarketing, con este repositorio, y decirle:

> Sigue el plan de fuente/PLAN-R2.md en la rama audio-r2: sube el audio a R2, comprueba cada archivo y prepara el PR como borrador. No lo unas sin mi aprobación.
