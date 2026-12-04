import os
import urllib
import tkinter as tk
from tkinter import filedialog
import pandas as pd
from sqlalchemy import create_engine, text

# --- CONFIGURACIÓN ---
SERVER = '175.10.1.159'         
DATABASE = 'WFM'
USERNAME = 'WFM'
PASSWORD = 'C3nt3r123456.'
DRIVER = 'ODBC Driver 17 for SQL Server'

SCHEMA = 'dbo'
TABLE_NAME = 'pnn_Publico'

# --- CONEXIÓN CON SQLALCHEMY ---
params = urllib.parse.quote_plus(
    f"DRIVER={{{DRIVER}}};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    f"UID={USERNAME};"
    f"PWD={PASSWORD};"
)
engine = create_engine(f"mssql+pyodbc:///?odbc_connect={params}", fast_executemany=True)

def seleccionar_archivo_csv():
    """Abre un cuadro de diálogo para seleccionar el archivo CSV."""
    root = tk.Tk()
    root.withdraw()                     # Oculta la ventana principal vacía de tkinter
    root.attributes('-topmost', True)   # Trae la ventana de selección al frente
    
    ruta_archivo = filedialog.askopenfilename(
        title="Selecciona el archivo CSV a cargar",
        filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")]
    )
    root.destroy()
    return ruta_archivo

def obtener_indices_no_agrupados(conn, schema, table):
    """Obtiene los nombres de los índices NONCLUSTERED (type = 2) activos."""
    query = text("""
        SELECT i.name
        FROM sys.indexes i
        INNER JOIN sys.tables t ON i.object_id = t.object_id
        INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
        WHERE t.name = :table
          AND s.name = :schema
          AND i.type = 2
          AND i.is_disabled = 0
          AND i.name IS NOT NULL
    """)
    result = conn.execute(query, {"table": table, "schema": schema})
    return [row[0] for row in result]

def cargar_csv_con_manejo_indices(csv_path):
    print(f"Leyendo archivo: {csv_path}")
    
    # skipinitialspace=True quita espacios después de las comas
    # index_col=False evita que pandas recorra las columnas si hay una coma extra al final
    df = pd.read_csv(csv_path, skipinitialspace=True, index_col=False)
    
    # Elimina cualquier espacio sobrante al inicio o final de los nombres de columna
    df.columns = df.columns.str.strip()
    
    # Verificación rápida en consola antes de tocar SQL Server
    print("Columnas detectadas:", df.columns.tolist())
    print(df.head(2))
    
    df = pd.read_csv(csv_path, skipinitialspace=True, index_col=False)
    df.columns = df.columns.str.strip()
    
    # Extraer solo el nombre del archivo (ej. 'pnn_Publico.csv') y agregarlo al DataFrame
    nombre_archivo = os.path.splitext(os.path.basename(csv_path))[0]
    df['Archivo_Carga'] = nombre_archivo
    
    print(f"Archivo a registrar en columna Archivo_Carga: {nombre_archivo}")
    
    indices_deshabilitados = []

    df['FECHA_ASIGNACION'] = pd.to_datetime(df['FECHA_ASIGNACION'], format='%d/%m/%Y', errors='coerce')

    try:
        # 1. Buscar y deshabilitar índices NONCLUSTERED + TRUNCATE
        with engine.begin() as conn:
            indices = obtener_indices_no_agrupados(conn, SCHEMA, TABLE_NAME)
            
            for idx in indices:
                print(f"Deshabilitando índice: {idx}...")
                conn.execute(text(f"ALTER INDEX [{idx}] ON [{SCHEMA}].[{TABLE_NAME}] DISABLE;"))
                indices_deshabilitados.append(idx)

            # 2. Vaciar la tabla (TRUNCATE)
            print(f"Ejecutando TRUNCATE en {SCHEMA}.{TABLE_NAME}...")
            conn.execute(text(f"TRUNCATE TABLE [{SCHEMA}].[{TABLE_NAME}];"))

        # 3. Insertar datos en SQL Server
        print(f"Insertando {len(df)} registros en {SCHEMA}.{TABLE_NAME}...")
        df.to_sql(
            name=TABLE_NAME,
            con=engine,
            schema=SCHEMA,
            if_exists='append',
            index=False,
            chunksize=10000
        )
        print("Carga completada con éxito.")

    except Exception as e:
        print(f"Ocurrió un error durante el proceso: {e}")
        raise

    finally:
        # 4. Volver a activar (REBUILD) los índices que se deshabilitaron
        if indices_deshabilitados:
            with engine.begin() as conn:
                for idx in indices_deshabilitados:
                    print(f"Reconstruyendo (activando) índice: {idx}...")
                    conn.execute(text(f"ALTER INDEX [{idx}] ON [{SCHEMA}].[{TABLE_NAME}] REBUILD;"))
            print("Todos los índices han sido reactivados.")

if __name__ == "__main__":
    ruta_csv = seleccionar_archivo_csv()
    
    if ruta_csv:
        cargar_csv_con_manejo_indices(ruta_csv)
    else:
        print("Operación cancelada: no se seleccionó ningún archivo.")