"""Reproduce el resumen sin instalar paquetes externos. Python 3.9 o posterior."""
import csv
import gzip
from collections import defaultdict
from pathlib import Path
import sys

def leer(path):
    datos = defaultdict(list)
    abrir = gzip.open if path.suffix == ".gz" else open
    with abrir(path, "rt", encoding="utf-8") as f:
        for i, fila in enumerate(csv.DictReader(f)):
            uid, w, gap, rise, j, plan, off, d, a, b = map(int, fila.values())
            assert uid == i and a in (0, 1) and b in (0, 1)
            assert d == (1+(plan-1)//24 if plan else 0)
            assert off == (2+(plan-1)%24 if plan else -1)
            grupo = datos[w,gap,rise,j]
            assert plan == len(grupo)
            grupo.append((a,b))
    assert len(datos) == 2*64*19 and all(len(g)==49 for g in datos.values())
    return datos

def resumen(datos, ancho):
    grupos = [g for (w, *resto),g in datos.items() if w==ancho]
    assert len(grupos)==1216
    base = falla = recupera = rescates = rompe = unicas = 0
    fijos = [0]*49
    contextos = set()
    for ig, grupo in enumerate(grupos):
        a,b = zip(*grupo)
        for i, exito in enumerate(a):
            if not exito:
                continue
            base += 1
            for k, valor in enumerate(b):
                fijos[k] += valor
            # Desplazar un frame y saturar al final de la ventana.
            vecino = i if i in (0,24,48) else i+1
            if not b[i]:
                falla += 1
                recupera += max(b)
                rescates += b[vecino]
                unicas += int(sum(b)==1)
                if max(b):
                    contextos.add(ig)
            else:
                rompe += 1-b[vecino]
    def linea(texto,n,den):
        print(f"{texto:<44} {n:6} / {den:6}   {100*n/den:6.2f} %")
    print("\n"+("Destino de dos bloques" if ancho else "Destino hasta el borde"))
    print(f"{len(grupos)} contextos, {len(grupos)*49} pares, {len(contextos)} contextos con algún fallo recuperable")
    linea("Planes nominales que llegan",base,len(grupos)*49)
    linea("Fallos tras el retraso",falla,base)
    linea("Fallos recuperables en el menú",recupera,falla)
    linea("Fallos con una única opción de rescate",unicas,falla)
    linea("Fallos que corrige desplazar el dash",rescates,falla)
    linea("Aciertos que rompe desplazar el dash",rompe,base-falla)
    linea("Éxito si se conserva el plan",base-falla,base)
    linea("Éxito si se desplaza el dash",base-falla+rescates-rompe,base)
    linea("Mejor opción fija a posteriori",max(fijos),base)
    print("Índice de esa opción fija",fijos.index(max(fijos)))
    linea("Techo al elegir entre las 49 opciones",base-falla+recupera,base)
    return base,falla,recupera,rescates,rompe,max(fijos)

if __name__=="__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/"datos"/"pares.csv.gz"
    datos = leer(path)
    amplio = resumen(datos,0)
    estrecho = resumen(datos,2)
    if len(sys.argv)==1:
        assert amplio == (35444,1793,1539,473,217,34478)
        assert estrecho == (6690,1526,1315,797,532,2522)
