"""Pantalla mínima para cargar cortes. Ejecutar:  streamlit run cargar_app.py"""
import pandas as pd
import streamlit as st
from actualizador import cortes, procesar_corte

st.title("Cargar un corte")
st.caption("DEMO - datos ficticios")
subidos = st.file_uploader("Selecciona los CSV del corte", type="csv", accept_multiple_files=True)
if st.button("Limpiar y actualizar", disabled=not subidos):
    try:
        destino = procesar_corte({f.name: f.getvalue() for f in subidos})
        st.success(f"Listo: {destino.name}")
    except ValueError as e:
        st.error(str(e))

if cortes():
    actual = cortes()[-1]
    st.subheader(f"Corte actual: {actual.name}")
    cambios = actual / "cambios.csv"
    if cambios.exists():
        c = pd.read_csv(cambios)
        st.dataframe(c.groupby(["tabla", "tipo"])["llave"].nunique().rename("registros").reset_index())
