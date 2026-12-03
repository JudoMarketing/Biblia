"""Pasada contra las repeticiones en el comentario de un grupo de libros nuevo.

Uso: python3 -I fuente/scripts/repeticion.py fuente/comentario TRAMO [TRAMO ...]
     (por ejemplo, los diez tramos de Reyes: 1KI-01 ... 2KI-05)

Compara los tramos pedidos entre sí y contra todos los demás de fuente/comentario:
1. Frases de 7 palabras que se repiten (las citas bíblicas entre «» no cuentan).
2. Datos externos: en qué tramos aparece cada término de la lista TERMINOS y cuántas veces
   (cada dato se cuenta una vez y después se recuerda; la lista se amplía para cada grupo de libros).
3. Comienzos de nota repetidos (las tres primeras palabras) y muletillas.
No cambia nada: el informe sirve para decidir a mano qué pasa a recuerdo y qué se varía.
"""
import json, re, sys, collections, pathlib

base = pathlib.Path(sys.argv[1])
pedidos = sys.argv[2:]


def piezas(d):
    """Devuelve (lugar, texto) de todo lo que dice el guía en un tramo."""
    t = d["tramo"]
    if d.get("introduccion"):
        i = d["introduccion"]
        yield f"{t} intro", i.get("titulo", "") + ". " + i.get("texto", "")
    for n in d.get("notas", []):
        yield f"{t} nota {n['cap']}:{n['v']}", n["texto"]
    for p in d.get("pausas", []):
        yield f"{t} pausa {p['cap']}:{p['v']}", " ".join(
            [p.get("titulo", ""), p.get("epoca", ""), p.get("lugar", ""), p["texto"]] + p.get("preguntas", []))


def palabras(texto):
    sin_citas = re.sub(r"«[^»]*»", " ", texto)
    return re.findall(r"[a-záéíóúüñ0-9]+", sin_citas.lower())


def tejas(ws, n=7):
    return {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)}


todos = {}
for f in sorted(base.glob("*.json")):
    d = json.load(open(f))
    todos[d["tramo"]] = list(piezas(d))

if not pedidos:
    sys.exit("Falta la lista de tramos a revisar.")
reyes = [t for t in pedidos if t in todos]
print("Tramos revisados:", ", ".join(reyes))

# 1. frases de 7 palabras repetidas
indice = collections.defaultdict(set)
for tramo, ps in todos.items():
    for lugar, texto in ps:
        for tj in tejas(palabras(texto)):
            indice[tj].add(lugar)
print("\n== Frases de 7 palabras repetidas (los pedidos contra todo) ==")
vistos = set()
for tramo in reyes:
    for lugar, texto in todos[tramo]:
        for tj in sorted(tejas(palabras(texto))):
            otros = {l for l in indice[tj] if l != lugar}
            if otros:
                clave = (lugar, tuple(sorted(otros)))
                if clave in vistos:
                    continue
                vistos.add(clave)
                print(f"  {lugar}  <->  {'; '.join(sorted(otros))}:  «{tj}»")

# 2. datos externos
TERMINOS = ["Thiele", "Ain Dara", "Tayinat", "Eruv", "Yadin", "seis cámaras", "Qasile", "Ofir", "Tarsis", "Saba",
            "Kebra", "Bilqis", "Sheshonq", "Karnak", "Tel Dan", "Mesa", "Qarqar", "monolito", "Obelisco", "Kuntillet",
            "Menandro", "Ugarit", "Josefo", "Mot", "marfil", "óstraco", "Tiglat", "Pulu", "Sargón", "Salmanasar",
            "samaritano", "Laquis", "prisma", "Heródoto", "Siloé", "bula", "impresión de sello", "Arad", "Crónica babilónica",
            "crónica babilónica", "Nínive", "Carquemis", "adar", "Gedalías", "Amel", "racion", "Jeremías", "Baba Batra",
            "deuteronomista", "Elefantina", "Asera", "Astarté", "Moloc", "Topheth", "Tofet", "Hinnom", "Isaías 36",
            "Crónicas", "Nehustán", "Jonás", "Amós", "Oseas", "Kenyon", "Harvard", "Layard", "Rassam", "Mazar",
            "Shiloh", "codo", "metros", "talento", "siclo"]
print("\n== Datos externos: dónde aparece cada término ==")
for term in TERMINOS:
    donde = collections.Counter()
    for tramo, ps in todos.items():
        for lugar, texto in ps:
            c = len(re.findall(re.escape(term), re.sub(r"«[^»]*»", " ", texto)))
            if c:
                donde[tramo] += c
    if any(t in reyes for t in donde):
        print(f"  {term}: " + ", ".join(f"{t}×{c}" for t, c in sorted(donde.items())))

# 3. comienzos y muletillas
print("\n== Comienzos de nota repetidos (tres primeras palabras), solo los pedidos ==")
com = collections.Counter()
for tramo in reyes:
    for lugar, texto in todos[tramo]:
        if " nota " in lugar:
            com[" ".join(texto.split()[:3])] += 1
for k, c in com.most_common():
    if c > 1:
        print(f"  {c}× {k}")

MULETILLAS = ["Fíjate", "Nota que", "Observa", "Es decir", "es decir", "Aquí", "aquí", "de nuevo", "otra vez", "una vez más",
              "Vale la pena", "vale la pena", "conviene", "Conviene", "Recuerda", "recuerda", "como ya", "Como ya",
              "ya vimos", "ya se vio", "ya oíste", "ya escuchaste", "el narrador", "El narrador", "el texto", "El texto",
              "probablemente", "quizá", "tal vez", "parece", "muchos estudiosos", "los estudiosos", "la tradición judía",
              "la tradición cristiana", "en hebreo", "En hebreo", "literalmente", "subraya", "insiste", "detalle"]
print("\n== Muletillas por tramo ==")
for tramo in reyes:
    texto = " ".join(t for _, t in todos[tramo])
    texto = re.sub(r"«[^»]*»", " ", texto)
    n = len(texto.split())
    cuenta = {m: texto.count(m) for m in MULETILLAS if texto.count(m) >= 3}
    print(f"  {tramo} ({n} palabras): " + ", ".join(f"{m}×{c}" for m, c in sorted(cuenta.items(), key=lambda x: -x[1])))

# 4. resumen
print("\n== Resumen ==")
for tramo in reyes:
    ps = todos[tramo]
    nn = sum(1 for l, _ in ps if " nota " in l)
    np_ = sum(1 for l, _ in ps if " pausa " in l)
    pal = sum(len(t.split()) for _, t in ps)
    print(f"  {tramo}: {nn} notas, {np_} pausas, {pal} palabras")
