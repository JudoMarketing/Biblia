"""Sube a Cloudflare R2 los audios que faltan y comprueba cada uno en la dirección pública.

  python3 -I scripts/subir_r2.py <carpeta fuente> [ids...]      (sin ids: todos los que tienen audio y tiempos)
  python3 -I scripts/subir_r2.py <carpeta fuente> --comprobar   (no sube ni anota nada: solo revisa lo ya anotado)

Necesita boto3 y R2_ACCOUNT_ID, R2_BUCKET, R2_ACCESS_KEY_ID y R2_SECRET_ACCESS_KEY (nunca se imprimen).
El audio sale de salida/audio, donde lo deja voz/generar.py. El repositorio no guarda los .mp4: de los que no están ahí
se comprueba que lo publicado en R2 siga siendo lo que se subió, con el tamaño y el MD5 anotados.

Nombre: <id>-<huella8>.mp4, con la huella de salida/tiempos/<id>.json. Los audios grabados antes de que existiera esa
huella llevan en su lugar los 8 primeros caracteres del SHA-1 del archivo. Como se guardan en caché para siempre, un
nombre publicado no se sobrescribe nunca: si ya existe con otro contenido, se detiene y lo dice.
El nombre, el tamaño y el MD5 se anotan en salida/tiempos/<id>.json («archivo», «bytes», «md5») solo después de comprobarlo en la dirección pública. Después
hay que correr armar.py --tiempos y sitio.py, que se niega a armar el sitio si a algún audio le falta el nombre.
"""
import sys, os, json, glob, hashlib, base64, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

PUBLICO = "https://audio.godhome.app"
ORIGEN = "https://biblia.godhome.app"
TIPO, CACHE = "audio/mp4", "public, max-age=31536000, immutable"

def ruta_audio(B, ide):
    r = os.path.join(B, "salida", "audio", f"{ide}.mp4")
    return r if os.path.exists(r) else None

def nombre(tiempos, datos):
    return f"{tiempos['id']}-{(tiempos.get('huella') or hashlib.sha1(datos).hexdigest())[:8]}.mp4"

def cliente():
    import boto3
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com", region_name="auto",
                        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                        config=Config(request_checksum_calculation="when_required", response_checksum_validation="when_required",
                                      retries={"max_attempts": 5, "mode": "standard"}, max_pool_connections=8))

def subir(s3, archivo, datos):
    from botocore.exceptions import ClientError
    cubo, md5 = os.environ["R2_BUCKET"], hashlib.md5(datos)
    try:
        ya = s3.head_object(Bucket=cubo, Key=archivo)
    except ClientError as e:
        if e.response["ResponseMetadata"]["HTTPStatusCode"] != 404: raise
    else:
        if ya["ETag"].strip('"') != md5.hexdigest():
            raise RuntimeError("ya está en R2 con otro contenido; no se sobrescribe (la caché serviría la versión vieja)")
        return False
    s3.put_object(Bucket=cubo, Key=archivo, Body=datos, ContentType=TIPO, CacheControl=CACHE, IfNoneMatch="*",
                  ContentMD5=base64.b64encode(md5.digest()).decode())
    return True

def comprobar(archivo, tam, md5):
    """Pide un rango como lo hace el sitio y revisa tamaño, tipo, caché, MD5 y CORS. Devuelve lo que está mal."""
    fin = min(tam, 1000) - 1
    req = urllib.request.Request(f"{PUBLICO}/{archivo}", headers={"Origin": ORIGEN, "Range": f"bytes=0-{fin}", "User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: codigo, h, cuerpo = r.status, r.headers, r.read()
    except urllib.error.HTTPError as e: return [f"HTTP {e.code}"]
    except OSError as e: return [f"sin respuesta: {e}"]
    expuestos = {x.strip().lower() for x in (h.get("Access-Control-Expose-Headers") or "").split(",")}
    pruebas = [
        (codigo == 206, f"código {codigo}, no 206"),
        (h.get("Content-Range") == f"bytes 0-{fin}/{tam}", f"rango o tamaño: {h.get('Content-Range')}"),
        (len(cuerpo) == fin + 1, f"llegaron {len(cuerpo)} bytes"),
        ((h.get("ETag") or "").removeprefix("W/").strip('"') == md5, f"la huella MD5 no coincide: {h.get('ETag')}"),
        (h.get("Content-Type") == TIPO, f"tipo {h.get('Content-Type')}"),
        (h.get("Cache-Control") == CACHE, f"caché {h.get('Cache-Control')}"),
        (h.get("Access-Control-Allow-Origin") == ORIGEN, f"CORS {h.get('Access-Control-Allow-Origin')}"),
        ({"content-range", "content-length"} <= expuestos, f"encabezados expuestos: {sorted(expuestos)}")]
    return [q for bien, q in pruebas if not bien]

if __name__ == "__main__":
    B, solo_comprobar = sys.argv[1], "--comprobar" in sys.argv
    pedidos = [a for a in sys.argv[2:] if not a.startswith("--")]
    ids = pedidos or sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(B, "salida", "tiempos", "*.json")))
    s3 = None if solo_comprobar else cliente()

    def uno(ide):
        try:
            ruta_t = os.path.join(B, "salida", "tiempos", f"{ide}.json")
            t = json.load(open(ruta_t, encoding="utf8"))
            ruta = ruta_audio(B, ide)
            if not ruta:   # ya subido antes: se revisa contra lo anotado, y con las claves también el bucket
                if not all(t.get(k) for k in ("archivo", "bytes", "md5")): return ide, False, ["sin subir, y no está en salida/audio"]
                if s3:
                    r = s3.head_object(Bucket=os.environ["R2_BUCKET"], Key=t["archivo"])
                    if (r["ContentLength"], r["ETag"].strip('"')) != (t["bytes"], t["md5"]): return ide, False, ["en el bucket no está lo que se subió"]
                return ide, False, comprobar(t["archivo"], t["bytes"], t["md5"])
            datos = open(ruta, "rb").read()
            nota = {"archivo": nombre(t, datos), "bytes": len(datos), "md5": hashlib.md5(datos).hexdigest()}
            anotado = all(t.get(k) == v for k, v in nota.items())
            if solo_comprobar and not anotado: return ide, False, [f"{nota['archivo']} no está anotado: falta subirlo"]
            nuevo = not solo_comprobar and subir(s3, nota["archivo"], datos)
            mal = comprobar(nota["archivo"], nota["bytes"], nota["md5"])
            if not mal and not anotado:
                t.update(nota)
                with open(ruta_t + ".tmp", "w", encoding="utf8") as f: json.dump(t, f, ensure_ascii=False)
                os.replace(ruta_t + ".tmp", ruta_t)
            return ide, nuevo, mal
        except Exception as e:
            return ide, False, [f"{type(e).__name__}: {e}"]

    subidos, malos = 0, []
    with ThreadPoolExecutor(8) as grupo:
        for i, (ide, nuevo, mal) in enumerate(grupo.map(uno, ids), 1):
            subidos += nuevo
            if mal: malos.append(ide); print(f"  MAL {ide}: {'; '.join(mal)}", flush=True)
            if i % 50 == 0: print(f"  {i}/{len(ids)}", flush=True)
    print(f"{len(ids)} audios: {subidos} subidos ahora, {len(ids) - len(malos)} comprobados, {len(malos)} con problemas")
    sys.exit(1 if malos else 0)
