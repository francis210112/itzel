"""Configuración editable. Aquí se cambian los pesos SIN tocar la lógica.

Mayor puntaje = más urgente. El puntaje solo ORDENA, nunca excluye a nadie.
"""

# Reportes que cuentan como "abiertos" (aún no resueltos ni cancelados)
ESTATUS_ABIERTOS = ["recibido", "en_atencion"]

# Riesgo de vida: SIEMPRE van arriba de la lista
RIESGO_DE_VIDA = ["persona_atrapada", "persona_herida", "persona_desaparecida"]

# Puntos según el tipo de reporte
PUNTOS_TIPO = {
    "persona_atrapada": 50, "persona_herida": 50, "persona_desaparecida": 50,
    "solicitud_evacuacion": 30, "deslave": 25, "inundacion": 25,
    "sintomas_enfermedad": 20, "necesidad_medicamento": 20,
    "vivienda_danada": 15, "camino_bloqueado": 15,
    "necesidad_agua": 12, "necesidad_alimento": 12, "otro": 5,
}

# Puntos según la prioridad que traía el reporte. Si viene vacía: 0 y "por verificar"
PUNTOS_PRIORIDAD = {"alta": 15, "media": 8, "baja": 2}

# Factores de la persona involucrada (solo si el reporte trae id_persona)
PUNTOS_PERSONA = {
    "edad_5_o_menos": 10, "edad_65_o_mas": 10,
    "movilidad_o_discapacidad": 10, "embarazo_o_lactancia": 10,
    "enfermedad_cronica": 8, "herida": 12, "desaparecida": 12,
    "barrera_idioma": 6,
}

PUNTOS_LOCALIDAD_INCOMUNICADA = 10
PUNTOS_HORA_SIN_ATENCION = 1      # por cada hora de espera
MAX_PUNTOS_HORAS = 24             # tope para que la espera no tape lo demás

# Cuántos casos mostrar en "atiende esto primero"
CASOS_PRIMERO = 5

# Nombres en palabras comunes
NOMBRE_TIPO = {
    "persona_atrapada": "Persona atrapada", "persona_herida": "Persona herida",
    "persona_desaparecida": "Persona desaparecida",
    "solicitud_evacuacion": "Piden evacuación", "deslave": "Deslave",
    "inundacion": "Inundación", "sintomas_enfermedad": "Síntomas de enfermedad",
    "necesidad_medicamento": "Necesitan medicamento",
    "vivienda_danada": "Vivienda dañada", "camino_bloqueado": "Camino bloqueado",
    "necesidad_agua": "Necesitan agua", "necesidad_alimento": "Necesitan alimento",
    "otro": "Otro",
}