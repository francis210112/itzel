"""Acceso a datos. TODAS las pantallas leen los datos solo desde aquí.

Hoy lee los CSV limpios de datos/corte_XXX. Cuando pasemos a Supabase,
solo se cambia este archivo y las pantallas no se tocan.
"""
import pandas as pd
from actualizador import cortes

TABLAS = ["albergues", "hogares", "inventario_acopio", "lluvia_nivel_rios",
          "localidades_afectadas", "personas", "recursos",
          "reportes_ciudadanos", "vias_comunicacion"]


def corte_actual():
    """Carpeta del corte más reciente, o None si aún no hay ninguno."""
    todos = cortes()
    return todos[-1] if todos else None


def corte_anterior():
    """Carpeta del corte anterior al actual, o None si solo hay uno."""
    todos = cortes()
    return todos[-2] if len(todos) >= 2 else None


def leer(carpeta, tabla):
    """Lee una tabla de un corte. Todo como texto: una celda vacía = 'no se sabe'."""
    return pd.read_csv(carpeta / f"{tabla}.csv", dtype=str,
                       keep_default_na=False, encoding="utf-8-sig")


def a_numero(serie):
    """Texto -> número. Las celdas vacías quedan como NaN (NO como cero)."""
    return pd.to_numeric(serie, errors="coerce")


def hora_del_dato(carpeta):
    """Fecha y hora más reciente que aparece en las tablas del corte."""
    maximos = []
    for tabla in TABLAS:
        df = leer(carpeta, tabla)
        for col in ("fecha_hora_actualizacion", "fecha_hora"):
            if col in df:
                f = pd.to_datetime(df[col], errors="coerce", utc=True)
                if f.notna().any():
                    maximos.append(f.max())
    return max(maximos).tz_convert("America/Mexico_City") if maximos else None