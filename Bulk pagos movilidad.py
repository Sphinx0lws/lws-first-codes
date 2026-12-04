import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy import text
import tkinter as tk
from tkinter import filedialog
import sys

# Configurar la ventana de Tkinter
root = tk.Tk()
root.withdraw() # Oculta la pequeña ventana principal de fondo de Tkinter

# Abrir la ventana para elegir el archivo
ruta_archivo = filedialog.askopenfilename(
    title="Selecciona el archivo Excel a cargar",
    filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")]
)

if not ruta_archivo:
    print("No se seleccionó ningún archivo. Proceso cancelado.")
    sys.exit() # Detiene el script de forma segura

print(f"Archivo seleccionado: {ruta_archivo}")
print("Leyendo hoja PAGOS, por favor espera...")

# 3. Leer específicamente la hoja 'PAGOS' y saltar la primera fila en blanco
df = pd.read_excel(ruta_archivo, sheet_name='PAGOS', engine='openpyxl', skiprows=1)

# Validación de seguridad
print(f"Filas listas para cargar: {len(df)}")
if len(df) == 0:
    print("ERROR: La hoja 'PAGOS' se leyó vacía. Verifica el archivo.")
    sys.exit()

# 4. Crear conexión al servidor mediante sqlalchemy
connection_string = (
    "mssql+pyodbc://WFM:C3nt3r123456.@175.10.1.159/WFM"
    "?driver=ODBC+Driver+17+for+SQL+Server"
)
engine = create_engine(connection_string, fast_executemany=True)

print("Conectando a SQL Server y comenzando proceso ETL...")

try:
    # --- FASE A: CARGA A STAGING ---
    # 5. Limpiar e Insertar en la MISMA transacción
    with engine.begin() as conn:
        print("Limpiando tabla temporal en SQL Server...")
        conn.execute(text("TRUNCATE TABLE staging.temp_Pagos_Movilidad"))
        
        print("Cargando datos a la base de datos...")
        df.to_sql(
            name='temp_Pagos_Movilidad',   # Nombre de tu tabla en SQL Server
            schema='staging',              # Esquema (dbo, staging, etc.)
            con=conn,
            if_exists='append',            # 'append' agrega filas
            index=False                    # No enviar el índice de pandas
        )

    print(f"Carga completada con éxito a tabla temporal: {ruta_archivo}")

    # --- FASE B: EJECUCIÓN DEL STORED PROCEDURE ---
    print("Ejecutando Stored Procedure para pasar a productivo...")
    with engine.begin() as conn:
        # Ejecuta el SP
        conn.execute(text("EXEC dbo.sp_Insertar_Pagos_Movilidad"))
        
    print("¡Proceso ETL y pase a histórico completado con éxito!")

# Captura cualquier error que ocurra en la Fase 1 o en la Fase 2
except Exception as e:
    print(f"Ocurrió un error durante la carga en SQL Server: {e}")