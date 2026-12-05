"""Calcula qué reportes atender primero. Solo ordena y explica; la persona decide."""
import pandas as pd
import config as cfg
import datos_acceso as da


def reportes_abiertos(carpeta):
    """Reportes abiertos con su puntaje, razones y lo que falta por verificar."""
    rep = da.leer(carpeta, "reportes_ciudadanos")
    rep = rep[rep["estatus"].isin(cfg.ESTATUS_ABIERTOS)].copy()
    per = da.leer(carpeta, "personas").set_index("id_persona")
    loc = da.leer(carpeta, "localidades_afectadas").set_index("clave_localidad")
    ahora = da.hora_del_dato(carpeta)

    puntos_lista, razones_lista, verificar_lista, vida_lista, horas_lista = [], [], [], [], []
    for r in rep.to_dict("records"):
        pts, razones, verificar = 0, [], []

        # 1) Tipo de reporte
        p = cfg.PUNTOS_TIPO.get(r["tipo_reporte"], 0)
        pts += p
        razones.append(f"{cfg.NOMBRE_TIPO.get(r['tipo_reporte'], r['tipo_reporte'])} (+{p})")

        # 2) Prioridad que traía el reporte
        if r["prioridad"] in cfg.PUNTOS_PRIORIDAD:
            p = cfg.PUNTOS_PRIORIDAD[r["prioridad"]]
            pts += p
            razones.append(f"Prioridad {r['prioridad']} del reporte (+{p})")
        else:
            verificar.append("prioridad")

        # 3) Persona involucrada (si el reporte la trae)
        if r["id_persona"]:
            if r["id_persona"] in per.index:
                x = per.loc[r["id_persona"]]
                if isinstance(x, pd.DataFrame):
                    x = x.iloc[0]
                edad = pd.to_numeric(x["edad"], errors="coerce")
                chequeos = []
                if pd.notna(edad) and edad <= 5: chequeos.append(("edad_5_o_menos", "Niña o niño de 5 años o menos"))
                if pd.notna(edad) and edad >= 65: chequeos.append(("edad_65_o_mas", "Persona de 65 años o más"))
                if x["atencion_especial"] in ("movilidad_reducida", "discapacidad"):
                    chequeos.append(("movilidad_o_discapacidad", "Movilidad reducida o discapacidad"))
                if x["atencion_especial"] in ("embarazo", "lactancia"):
                    chequeos.append(("embarazo_o_lactancia", "Embarazo o lactancia"))
                if x["atencion_especial"] == "enfermedad_cronica":
                    chequeos.append(("enfermedad_cronica", "Enfermedad crónica"))
                if x["estado"] == "herida": chequeos.append(("herida", "Persona herida"))
                if x["estado"] == "desaparecida": chequeos.append(("desaparecida", "Persona desaparecida"))
                if x["habla_espanol"] == "no": chequeos.append(("barrera_idioma", "No habla español"))
                if pd.isna(edad):
                    verificar.append("edad")
                for clave, texto in chequeos:
                    pts += cfg.PUNTOS_PERSONA[clave]
                    razones.append(f"{texto} (+{cfg.PUNTOS_PERSONA[clave]})")
            else:
                verificar.append("persona no encontrada")

        # 4) Localidad incomunicada
        if r["clave_localidad"] in loc.index:
            inc = loc.loc[r["clave_localidad"], "incomunicada"]
            if inc == "si":
                pts += cfg.PUNTOS_LOCALIDAD_INCOMUNICADA
                razones.append(f"Localidad incomunicada (+{cfg.PUNTOS_LOCALIDAD_INCOMUNICADA})")
            elif inc == "":
                verificar.append("si la localidad está incomunicada")
        else:
            verificar.append("localidad")

        # 5) Tiempo sin atención (solo si todavía no está en atención)
        horas = None
        f = pd.to_datetime(r["fecha_hora_reporte"], errors="coerce", utc=True)
        if pd.notna(f) and ahora is not None:
            horas = max((ahora - f).total_seconds() / 3600, 0)
            if r["estatus"] == "recibido":
                p = int(min(horas, cfg.MAX_PUNTOS_HORAS) * cfg.PUNTOS_HORA_SIN_ATENCION)
                if p:
                    pts += p
                    razones.append(f"{int(horas)} h sin atención (+{p})")
        else:
            verificar.append("hora del reporte")

        puntos_lista.append(pts)
        razones_lista.append("; ".join(razones))
        verificar_lista.append(", ".join(verificar))
        vida_lista.append(r["tipo_reporte"] in cfg.RIESGO_DE_VIDA)
        horas_lista.append(horas)

    rep["puntos"] = puntos_lista
    rep["razones"] = razones_lista
    rep["por_verificar"] = verificar_lista
    rep["riesgo_de_vida"] = vida_lista
    rep["horas_espera"] = horas_lista
    # Riesgo de vida arriba; luego mayor puntaje
    return rep.sort_values(["riesgo_de_vida", "puntos"], ascending=[False, False]).reset_index(drop=True)