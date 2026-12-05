"""Conecta la app con limpiar_bases.py: recibe los CSV subidos, los limpia y crea un corte nuevo.

Debe estar en la misma carpeta que limpiar_bases.py. Los cortes quedan en datos/corte_000, corte_001...
"""
import hashlib, shutil, subprocess, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DATOS = AQUI / "datos"


def cortes():
    """Carpetas de cortes ya procesados, en orden."""
    return sorted(DATOS.glob("corte_[0-9][0-9][0-9]"))


def procesar_corte(archivos):
    """archivos = {nombre: contenido_en_bytes}. Devuelve la carpeta del corte nuevo.

    El primer corte debe traer las bases completas; los siguientes, las bases o los delta_*.csv.
    Si algo falla lanza ValueError y no se modifica nada.
    """
    if not archivos:
        raise ValueError("No se subió ningún archivo.")
    huella = hashlib.sha256(b"".join(n.encode() + archivos[n] for n in sorted(archivos))).hexdigest()
    previos = cortes()
    for c in previos:
        marca = c / "huella.txt"
        if marca.exists() and marca.read_text() == huella:
            raise ValueError(f"Estos archivos ya se habían cargado en {c.name}.")
    if not previos and any("delta" in n.lower() for n in archivos):
        raise ValueError("Primero carga las 9 bases completas del corte 0.")

    DATOS.mkdir(exist_ok=True)
    numero = int(previos[-1].name[-3:]) + 1 if previos else 0
    destino = DATOS / f"corte_{numero:03d}"
    with tempfile.TemporaryDirectory(dir=DATOS) as tmp:
        entrada, salida = Path(tmp) / "entrada", Path(tmp) / "salida"
        entrada.mkdir()
        for nombre, contenido in archivos.items():
            (entrada / Path(nombre).name).write_bytes(contenido)
        orden = [sys.executable, str(AQUI / "limpiar_bases.py"), "--entrada", str(entrada), "--salida", str(salida)]
        if previos:
            orden += ["--anterior", str(previos[-1])]
        r = subprocess.run(orden, capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            raise ValueError("No se pudo procesar:\n" + (r.stderr or r.stdout)[-1500:])
        if not previos and len(list(salida.glob("*.csv"))) < 10:      # 9 bases + bitácora
            raise ValueError("Faltan bases: el corte 0 necesita los 9 archivos.")
        (salida / "huella.txt").write_text(huella)
        shutil.move(str(salida), str(destino))
    return destino
