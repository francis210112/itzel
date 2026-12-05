#!/usr/bin/env python3
"""Limpieza y actualización de las bases de la emergencia.

Corte 0:   python limpiar_bases.py --entrada corte0 --salida limpio_c0
Corte 1:   python limpiar_bases.py --entrada corte1 --salida limpio_c1 --anterior limpio_c0

Requiere: pandas (pip install pandas)
Reglas: no se inventan datos (lo inválido queda VACÍO, nunca 0), no se borran
filas (salvo las marcadas como "baja" en un delta, que quedan en cambios.csv),
y las correcciones o dudas quedan anotadas en bitacora.csv.
"""
import argparse, re, sys, unicodedata
from pathlib import Path
import pandas as pd

# ---------------- CONFIGURACIÓN (edita aquí si cambian las columnas) ----------------
LLAVES = {
    "albergues": ["id_albergue"],
    "hogares": ["id_hogar"],
    "inventario_acopio": ["id_centro_acopio", "insumo"],
    "lluvia_nivel_rios": ["id_estacion", "fecha_hora"],
    "localidades_afectadas": ["clave_localidad"],
    "personas": ["id_persona"],
    "recursos": ["id_recurso"],
    "reportes_ciudadanos": ["id_reporte"],
    "vias_comunicacion": ["id_tramo"],
}
ENTEROS = {"capacidad_personas", "ocupacion_actual", "integrantes", "edad", "cantidad_disponible",
           "cantidad_minima", "altitud_m", "poblacion_censo_2020", "viviendas_censo_2020",
           "poblacion_afectada_estimada", "personas_involucradas", "capacidad"}
DECIMALES = {"precipitacion_mm", "nivel_rio_m", "nivel_alerta_m", "nivel_desbordamiento_m", "longitud_km"}
RANGOS = {"edad": (0, 115), "integrantes": (1, 30)}          # lo demás: solo no negativo
SI_NO = {"tiene_agua", "tiene_electricidad", "tiene_sanitarios", "atencion_medica", "alerta_sanitaria",
         "habla_espanol", "requiere_reubicacion", "es_cabecera", "incomunicada", "incluye_puente"}
FECHAS = {"fecha_hora", "fecha_hora_reporte", "fecha_hora_actualizacion"}
UNIDADES = {"pz": "piezas", "pza": "piezas", "pzas": "piezas", "pieza": "piezas", "paq": "paquetes",
            "paquete": "paquetes", "bolsa": "bolsas", "kit": "kits", "lata": "latas",
            "caja": "cajas", "sobre": "sobres", "rollo": "rollos"}
SEXO = {"h": "H", "hombre": "H", "masc": "H", "masculino": "H",
        "m": "M", "mujer": "M", "f": "M", "fem": "M", "femenino": "M"}
# Columnas de categorías: se unifican mayúsculas y espacios
CATEGORIAS = {"estado", "estatus", "prioridad", "canal", "tipo_reporte", "categoria", "tipo_via",
              "causa", "nivel_afectacion", "tipo_afectacion_principal", "nivel_danio_vivienda",
              "tipo_recurso", "unidad_capacidad", "atencion_especial", "lengua_indigena"}
NOMBRES = {"nombre", "primer_apellido", "segundo_apellido"}          # solo en personas
CAJA_GEO = (19.5, 21.5, -99.9, -97.9)                          # lat_min, lat_max, lon_min, lon_max

BITACORA = []

def anota(tabla, llave, columna, antes, despues, motivo):
    BITACORA.append(dict(tabla=tabla, llave=llave, columna=columna,
                         valor_original=antes, valor_nuevo=despues, motivo=motivo))

def sin_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c)).lower().strip()

def capitaliza_nombre(v):
    """'DE LA CRUZ' -> 'De la Cruz'. Solo toca nombres todo en mayúsculas o minúsculas."""
    if not (v.isupper() or v.islower()):
        return v
    return " ".join(w if i and w in ("de", "del", "la", "las", "los", "y") else w.capitalize()
                    for i, w in enumerate(v.lower().split()))

def llave_de(fila, tabla):
    return "|".join(str(fila.get(c, "")) for c in LLAVES[tabla])

# ---------------- LECTURA ----------------
def leer(ruta):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding=enc, sep=None, engine="python")
            break
        except UnicodeDecodeError:
            continue
    df.columns = [sin_acentos(c).replace(" ", "_") for c in df.columns]
    return df

def buscar_archivos(carpeta):
    """Reconoce albergues.csv, albergues_corte1.csv, abc123-albergues.csv, etc."""
    encontrados = {}
    for tabla in LLAVES:
        c = [p for p in Path(carpeta).glob("*.csv") if tabla in p.stem.lower()]
        if len(c) > 1:
            sys.exit(f"Hay varios archivos para '{tabla}': {[p.name for p in c]}. Deja solo uno.")
        if c:
            encontrados[tabla] = c[0]
        else:
            print(f"AVISO: no encontré el archivo de '{tabla}' en {carpeta}")
    return encontrados

# ---------------- LIMPIEZA POR CELDA ----------------
def limpia_numero(v, col):
    """Devuelve (valor, motivo)."""
    if v == "":
        return "", None
    t = v.lower().strip()
    t = re.sub(r"\s*(años?|personas?|piezas?|pzas?|mm|km|m)\.?$", "", t)   # '5 años' -> '5'
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")                                            # 1,455 -> 1455
    elif re.fullmatch(r"-?\d+,\d+", t):
        t = t.replace(",", ".")                                           # 2,5 -> 2.5
    try:
        n = float(t)
    except ValueError:
        return "", "texto en campo numérico"
    if n in (-999, -99, 999999) or n != n or abs(n) == float("inf"):
        return "", "código de dato faltante / no válido"
    lo, hi = RANGOS.get(col, (0, None))
    if n < lo or (hi is not None and n > hi):
        return "", "fuera de rango"
    if col in ENTEROS:
        if n != int(n):
            return "", "decimal en campo entero"
        nuevo = str(int(n))
    else:
        nuevo = t
    return nuevo, (None if nuevo == v else "formato numérico")

def limpia_sino(v):
    if v == "":
        return "", None
    n = {"si": "si", "s": "si", "1": "si", "true": "si", "x": "si",
         "no": "no", "n": "no", "0": "no", "false": "no"}.get(sin_acentos(v))
    if n is None:
        return "", "valor sí/no irreconocible"
    return n, (None if n == v else "sí/no unificado")

def limpia_fecha(v):
    if v == "":
        return "", None
    iso = bool(re.match(r"\d{4}-\d{2}-\d{2}", v))
    f = pd.to_datetime(v, errors="coerce", dayfirst=not iso)
    if pd.isna(f):
        return "", "fecha irreconocible"
    f = f.tz_localize("-06:00") if f.tzinfo is None else f.tz_convert("-06:00")
    n = f.isoformat(timespec="seconds")
    return n, (None if n == v else "formato de fecha")

def limpiar(df, tabla):
    df = df.copy()
    for col in df.columns:
        df[col] = df[col].map(lambda v: re.sub(r"\s+", " ", str(v)).strip())
    llaves = [llave_de(r, tabla) for r in df.to_dict("records")]
    for col in df.columns:
        nuevos = []
        for k, v in zip(llaves, df[col]):
            motivo, n = None, v
            if sin_acentos(v) in ("nan", "null", "none", "n/a", "na", "s/d", "-"):
                n, motivo = "", "marcador de vacío"
            elif col in ENTEROS or col in DECIMALES:
                n, motivo = limpia_numero(v, col)
            elif col in SI_NO:
                n, motivo = limpia_sino(v)
            elif col in FECHAS:
                n, motivo = limpia_fecha(v)
            elif tabla == "personas" and col in NOMBRES:
                n = capitaliza_nombre(v); motivo = "nombre en mayúsculas/minúsculas"
            elif col == "tipo_cambio":
                n = v.lower()
            elif col == "unidad":
                n = UNIDADES.get(v.lower(), v.lower()); motivo = "unidad unificada"
            elif col == "sexo" and v:
                n = SEXO.get(sin_acentos(v), ""); motivo = "sexo unificado (H/M)" if n else "sexo irreconocible"
            elif col in CATEGORIAS:
                n = v.lower(); motivo = "mayúsculas/minúsculas"
            if n != v:
                anota(tabla, k, col, v, n, motivo or "limpieza")
            nuevos.append(n)
        df[col] = nuevos

    # Coordenadas invertidas o fuera del área
    if {"latitud", "longitud"} <= set(df.columns):
        a, b, c, d = CAJA_GEO
        for i, k in zip(df.index, llaves):
            la, lo = df.at[i, "latitud"], df.at[i, "longitud"]
            if not la and not lo:
                anota(tabla, k, "latitud/longitud", "", "", "REVISAR: sin coordenadas"); continue
            x, y = pd.to_numeric(la, errors="coerce"), pd.to_numeric(lo, errors="coerce")
            if a <= y <= b and c <= x <= d:
                df.at[i, "latitud"], df.at[i, "longitud"] = lo, la
                anota(tabla, k, "latitud/longitud", f"{la},{lo}", f"{lo},{la}", "coordenadas invertidas")
            elif not (a <= x <= b and c <= y <= d):
                anota(tabla, k, "latitud/longitud", f"{la},{lo}", f"{la},{lo}", "REVISAR: coordenadas fuera del área o incompletas")

    # Llaves vacías o duplicadas (no se borran, se avisan)
    for _, fila in df[df.duplicated(LLAVES[tabla], keep=False)].iterrows():
        anota(tabla, llave_de(fila, tabla), "+".join(LLAVES[tabla]), "", "", "REVISAR: llave duplicada")
    return df

def unificar_municipios(tablas):
    """'HUEJUTLA DE REYES', 'San Felipe Orizatlan' -> forma oficial más frecuente."""
    base = tablas.get("localidades_afectadas")
    if base is None or "municipio" not in base:
        return
    oficial = {}
    for nombre in base["municipio"].value_counts().index:
        k = sin_acentos(nombre)
        # prefiere la variante con acentos y que no esté toda en mayúsculas/minúsculas
        puntaje = lambda s: (not (s.isupper() or s.islower()), sum(ord(ch) > 127 for ch in s))
        if k not in oficial or puntaje(nombre) > puntaje(oficial[k]):
            oficial[k] = nombre
    for tabla, df in tablas.items():
        if "municipio" not in df:
            continue
        for i, v in df["municipio"].items():
            n = oficial.get(sin_acentos(v), v)
            if n != v:
                anota(tabla, llave_de(df.loc[i], tabla), "municipio", v, n, "nombre de municipio unificado")
                df.at[i, "municipio"] = n

# ---------------- ACTUALIZACIÓN CON UN CORTE NUEVO ----------------
def actualizar(viejo, nuevo, tabla):
    """Agrega filas nuevas, reemplaza las que cambiaron y conserva las que no vinieron."""
    llave = LLAVES[tabla]
    for nombre, d in (("anterior", viejo), ("nuevo", nuevo)):
        if d.duplicated(llave).any():
            print(f"AVISO {tabla}: llaves repetidas en corte {nombre}; se usa la última aparición")
    v = viejo.drop_duplicates(llave, keep="last").set_index(llave, drop=False)
    n = nuevo.drop_duplicates(llave, keep="last").set_index(llave, drop=False)
    es_delta = "tipo_cambio" in n.columns          # el archivo solo trae lo que cambió
    datos = [c for c in n.columns if c != "tipo_cambio"]
    columnas = list(dict.fromkeys([*v.columns, *datos]))
    res = {k: f for k, f in zip(v.index, v.reindex(columns=columnas, fill_value="").to_dict("records"))}
    cambios = []
    for k, fila in zip(n.index, n.to_dict("records")):
        ident = llave_de(fila, tabla)
        tipo = fila.get("tipo_cambio", "")
        if tipo == "baja":
            if res.pop(k, None) is None:
                cambios.append((tabla, ident, "baja_no_encontrada", "", "", ""))
            else:
                cambios.append((tabla, ident, "baja", "", "", ""))
            continue
        if es_delta and tipo not in ("alta", "modificacion"):
            print(f"AVISO {tabla} {ident}: tipo_cambio desconocido '{tipo}', se trata como alta/modificación")
        if tipo == "modificacion" and k not in res:
            anota(tabla, ident, "tipo_cambio", tipo, tipo, "REVISAR: modificación de un registro que no existía")
        if k not in res:
            res[k] = {c: fila.get(c, "") for c in columnas}
            cambios.append((tabla, ident, "alta", "", "", ""))
            continue
        previa = res[k]
        f_new, f_old = fila.get("fecha_hora_actualizacion", ""), previa.get("fecha_hora_actualizacion", "")
        if f_new and f_old and f_new < f_old:      # mismo huso, el texto ISO se puede comparar
            cambios.append((tabla, ident, "ignorado_mas_antiguo", "fecha_hora_actualizacion", f_old, f_new))
            continue
        for c in datos:                            # columnas ausentes en el corte nuevo se conservan
            if fila[c] != previa.get(c, ""):
                cambios.append((tabla, ident, "modificado", c, previa.get(c, ""), fila[c]))
                previa[c] = fila[c]
    for k in ([] if es_delta else v.index.difference(n.index)):
        cambios.append((tabla, llave_de(res[k], tabla), "no_vino_en_corte_nuevo", "", "", ""))
    return pd.DataFrame(list(res.values()), columns=columnas), cambios

# ---------------- VALIDACIONES (solo avisan, no modifican) ----------------
def validar(t):
    def avisa(tabla, filas, columna, motivo):
        for _, f in filas.iterrows():
            anota(tabla, llave_de(f, tabla), columna, f.get(columna, ""), f.get(columna, ""), "REVISAR: " + motivo)

    def referencia(hija, col, madre, col_m):
        if hija in t and madre in t and col in t[hija] and col_m in t[madre]:
            d = t[hija]
            avisa(hija, d[(d[col] != "") & ~d[col].isin(t[madre][col_m])], col, f"no existe en {madre}")

    for h in ("albergues", "hogares", "personas", "reportes_ciudadanos", "inventario_acopio"):
        referencia(h, "clave_localidad", "localidades_afectadas", "clave_localidad")
    referencia("personas", "id_hogar", "hogares", "id_hogar")
    referencia("personas", "id_albergue", "albergues", "id_albergue")
    referencia("reportes_ciudadanos", "id_persona", "personas", "id_persona")
    referencia("reportes_ciudadanos", "id_recurso_asignado", "recursos", "id_recurso")
    num = lambda s: pd.to_numeric(s, errors="coerce")

    if "personas" in t:
        p = t["personas"]
        avisa("personas", p[p["id_hogar"] == ""], "id_hogar", "persona sin hogar asignado")
        dup = p.duplicated(["nombre", "primer_apellido", "segundo_apellido", "edad", "clave_localidad"], keep=False)
        avisa("personas", p[dup & (p["edad"] != "")], "nombre", "posible persona duplicada")
        for tabla, col, llave in (("albergues", "ocupacion_actual", "id_albergue"), ("hogares", "integrantes", "id_hogar")):
            if tabla in t:
                conteo = t[tabla][llave].map(p[llave].value_counts()).fillna(0)
                for i, f in t[tabla].iterrows():
                    if f[col] and int(f[col]) != int(conteo[i]):
                        anota(tabla, f[llave], col, f[col], f[col], f"REVISAR: en personas.csv se cuentan {int(conteo[i])}")
    if "albergues" in t:
        a = t["albergues"]
        avisa("albergues", a[num(a["ocupacion_actual"]) > num(a["capacidad_personas"])], "ocupacion_actual", "supera la capacidad")
    if "inventario_acopio" in t:
        d = t["inventario_acopio"]
        avisa("inventario_acopio", d[d["cantidad_disponible"] == ""], "cantidad_disponible", "sin dato (NO significa cero)")
    if "reportes_ciudadanos" in t:
        r = t["reportes_ciudadanos"].copy()
        r["_f"] = pd.to_datetime(r["fecha_hora_reporte"], errors="coerce", utc=True)
        r = r.sort_values("_f")
        dif = r.groupby(["clave_localidad", "tipo_reporte", "descripcion"])["_f"].diff()
        avisa("reportes_ciudadanos", r[dif <= pd.Timedelta(minutes=30)], "descripcion", "posible reporte duplicado (<=30 min)")
        avisa("reportes_ciudadanos", r[r["prioridad"] == ""], "prioridad", "sin prioridad")

# ---------------- PRINCIPAL ----------------
def main():
    ap = argparse.ArgumentParser(description="Limpia y actualiza las bases CSV")
    ap.add_argument("--entrada", required=True, help="carpeta con los CSV originales")
    ap.add_argument("--salida", required=True, help="carpeta donde guardar los CSV limpios")
    ap.add_argument("--anterior", help="carpeta de salida limpia del corte previo (para actualizar)")
    args = ap.parse_args()
    salida = Path(args.salida)
    otras = [Path(x).resolve() for x in (args.entrada, args.anterior) if x]
    if salida.resolve() in otras:
        sys.exit("La carpeta de salida debe ser distinta de la de entrada y la anterior.")

    tablas = {n: limpiar(leer(r), n) for n, r in buscar_archivos(args.entrada).items()}
    if not tablas:
        sys.exit("No se encontró ningún CSV.")
    cambios = []
    if args.anterior:
        previos = buscar_archivos(args.anterior)
        for nombre, ruta in previos.items():
            viejo = leer(ruta)
            if nombre in tablas:
                tablas[nombre], c = actualizar(viejo, tablas[nombre], nombre)
                cambios += c
            else:
                tablas[nombre] = viejo
        for nombre, df in tablas.items():   # tabla sin corte previo
            tablas[nombre] = df.drop(columns="tipo_cambio", errors="ignore")
    unificar_municipios(tablas)
    validar(tablas)

    salida.mkdir(parents=True, exist_ok=True)
    for nombre, df in tablas.items():
        df.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8-sig")
        print(f"{nombre:24s} {len(df):6d} filas")
    cols = ["tabla", "llave", "columna", "valor_original", "valor_nuevo", "motivo"]
    pd.DataFrame(BITACORA, columns=cols).to_csv(salida / "bitacora.csv", index=False, encoding="utf-8-sig")
    if args.anterior:
        pd.DataFrame(cambios, columns=["tabla", "llave", "tipo", "columna", "antes", "despues"]).to_csv(
            salida / "cambios.csv", index=False, encoding="utf-8-sig")
    print(f"\nListo. Revisa {salida/'bitacora.csv'} ({len(BITACORA)} anotaciones).")

if __name__ == "__main__":
    main()
