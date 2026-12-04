import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy import text
import tkinter as tk
from tkinter import filedialog
import sys

# 1. Configurar la ventana
root = tk.Tk()
root.withdraw()

# 2. Seleccionar MÚLTIPLES archivos
ruta_archivos = filedialog.askopenfilenames(
    title="Selecciona los archivos Excel a cargar",
    filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")]
)

if not ruta_archivos:
    print("No se seleccionó ningún archivo. Proceso cancelado.")
    sys.exit()

print(f"Archivos seleccionados: {len(ruta_archivos)}. Procesando y consolidando...")

# 3. Leer y consolidar todos los archivos seleccionados
df_final = pd.concat((pd.read_excel(f, engine='openpyxl') for f in ruta_archivos), ignore_index=True)







######################################################### conexion con sqlalchemy

# 5. Configurar conexión a SQL Server
connection_string = (
    "mssql+pyodbc://WFM:C3nt3r123456.@175.10.1.159/WFM"
    "?driver=ODBC+Driver+17+for+SQL+Server"
)
engine = create_engine(connection_string, fast_executemany=True)

# 6. RENOMBRAR COLUMNAS PARA QUE COINCIDAN CON SQL SERVER
# Reemplaza los valores de la derecha con el nombre EXACTO que tienen en tu tabla SQL
df_final = df_final.rename(columns={
    'COLUMNA1': 'COLUMNA_1',                      
    'COLUMNA2': 'COLUMNA_2',
    
})

print("Columnas renombradas para coincidir con la base de datos.")

print("Corrigiendo formatos de fecha y valores nulos...")


# 2. Convertir los valores NaN (Not a Number) de Pandas a None
# pyodbc con fast_executemany requiere None estricto para poder enviar "NULL" a SQL Server sin errores de casteo
df_final = df_final.where(pd.notnull(df_final), None)

print("Datos limpios y listos para inserción.")
# --------------------------------------------------------


# 7. Carga a la base de datos y ejecución de SP
print("Conectando a SQL Server...")
try:
    # --- FASE 1: CARGA A STAGING ---
    with engine.begin() as conn:
        print("Limpiando tabla temporal...")
        
        print("Cargando la información consolidada a la tabla temporal...")
        df_final.to_sql(
            name='temp_Pagos_Legal', 
            schema='staging',
            con=conn,
            if_exists='append',
            index=False
        )
    print("Carga a tabla temporal exitosa.")

    # --- FASE 2: EJECUCIÓN DEL STORED PROCEDURE ---
    print("Ejecutando Stored Procedure para pasar a productivo...")
    with engine.begin() as conn:
        # Aquí pones el nombre exacto de tu Stored Procedure
        conn.execute(text("EXEC dbo.sp_Insertar_Pagos_Legal"))
    
    print("¡Proceso ETL y pase a histórico completado con éxito!")

except Exception as e:
    print(f"Ocurrió un error durante la carga en SQL Server: {e}")
