"""Copia de prueba del website con el audio en MP3, porque el Chromium de Playwright no reproduce AAC.

  python3 -I fuente/pruebas/preparar.py sitio <carpeta de prueba>

Copia la página, contenido.json, el manifiesto, los íconos, el service worker y vercel.json (el servidor de prueba
manda los mismos encabezados que Vercel, con la política de seguridad); toma cada audio de fuente/salida/audio o, si no
está, lo baja de R2; pasa cada audio .mp4 a .mp3 (solo los que faltan) en <carpeta de prueba>/r2, con el nombre que tiene en R2, y cambia https://audio.godhome.app por el servidor
de prueba 8805, que hace de R2 con CORS. Después, desde fuente/pruebas (con npm install hecho):
  python3 -I ../scripts/servidor.py <carpeta de prueba> 8801 &
  python3 -I ../scripts/servidor.py <carpeta de prueba>/r2 8805 http://127.0.0.1:8801 http://127.0.0.1:8802 &
  KV_REST_API_URL=http://127.0.0.1:8803 KV_REST_API_TOKEN=prueba PROGRESO_SECRETO=secreto-solo-de-prueba node servidor-prueba.mjs ../../sitio/api/progreso.js
y en otra terminal: node biblia-3.mjs, node libro.mjs (8802), node avance.mjs, node salto.mjs, node biblia-volver.mjs.
"""
import sys, os, io, shutil, json, urllib.request
from multiprocessing import Pool
import numpy as np, av, lameenc

SITIO, PRUEBA = sys.argv[1], sys.argv[2]
R2, R2_PRUEBA = "https://audio.godhome.app", "http://127.0.0.1:8805"
os.makedirs(os.path.join(PRUEBA, "r2"), exist_ok=True)

def a_mp3(audio):
    ide, archivo = audio
    local = os.path.join(SITIO, "..", "fuente", "salida", "audio", ide + ".mp4")
    destino = os.path.join(PRUEBA, "r2", archivo[:-4] + ".mp3")
    if os.path.exists(destino): return 0   # el nombre cambia cuando cambia el audio
    if os.path.exists(local): origen = local
    else:
        with urllib.request.urlopen(urllib.request.Request(f"{R2}/{archivo}", headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r: origen = io.BytesIO(r.read())
    with av.open(origen) as f:
        pcm = np.concatenate([fr.to_ndarray().reshape(-1) for fr in f.decode(audio=0)])
        sr = f.streams.audio[0].rate
    if pcm.dtype != np.int16: pcm = (np.clip(pcm, -1, 1) * 32767).astype(np.int16)
    e = lameenc.Encoder(); e.set_bit_rate(32); e.set_in_sample_rate(sr); e.set_channels(1); e.set_quality(5)
    datos = e.encode(pcm.tobytes()) + e.flush()
    with open(destino + ".tmp", "wb") as s: s.write(datos)
    os.replace(destino + ".tmp", destino)
    return 1

if __name__ == "__main__":
    for x in ("manifest.webmanifest", "icono-192.png", "icono-512.png"):
        if os.path.exists(os.path.join(SITIO, x)): shutil.copy(os.path.join(SITIO, x), PRUEBA)
    for x in ("index.html", "sw.js", "vercel.json"):
        texto = open(os.path.join(SITIO, x), encoding="utf8").read()
        assert R2 in texto, f"{x} ya no nombra {R2}: revisa este script"
        open(os.path.join(PRUEBA, x), "w", encoding="utf8").write(texto.replace(R2, R2_PRUEBA))
    contenido = json.load(open(os.path.join(SITIO, "contenido.json"), encoding="utf8"))
    audios = [x["audio"] for x in [contenido["intro"]] + [y for l in contenido["libros"] for y in [l["intro"] or {}] + l["capitulos"]] if x.get("audio")]
    lista = [(a["id"], a["archivo"]) for a in audios]
    for a in audios: a["archivo"] = a["archivo"][:-4] + ".mp3"
    json.dump(contenido, open(os.path.join(PRUEBA, "contenido.json"), "w", encoding="utf8"), ensure_ascii=False)
    with Pool(os.cpu_count()) as p: hechos = sum(p.map(a_mp3, lista, chunksize=1))
    print(f"{len(lista)} audios, {hechos} pasados a MP3 ahora, en {PRUEBA}")
