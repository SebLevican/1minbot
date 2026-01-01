import requests
import pandas as pd
import time
from datetime import datetime, timedelta

def get_latest_klines(last_timestamp_in_csv, symbol="BTCUSDT", interval="1m", limit=1000):
    """
    Obtiene las últimas velas de Binance desde el último timestamp conocido.
    CORREGIDO: Ahora actualiza el timestamp en cada iteración del loop.
    """
    BASE_URL = "https://api1.binance.com/api/v3/klines"
    
    # Convertir el último timestamp del CSV a milisegundos para la API
    start_timestamp_ms = int(last_timestamp_in_csv.timestamp() * 1000)
    
    # Ajustar hacia atrás 5 minutos para asegurar no perder datos
    current_start = start_timestamp_ms - (5 * 60 * 1000) 
    
    all_new_data = []
    iterations = 0
    max_iterations = 100  # Límite de seguridad para evitar loops infinitos

    while iterations < max_iterations:
        iterations += 1
        
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": current_start,  # ✅ USAR current_start que se actualiza
            "limit": limit
        }

        try:
            response = requests.get(BASE_URL, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            print(f"❌ Error en request: {e}")
            break

        if not data or len(data) == 0:
            print("✅ No hay más datos disponibles")
            break

        df = pd.DataFrame(data, columns=[
            "timestamp", "open", "high", "low", "close", "volume", "close_time",
            "quote_asset_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"
        ])
        
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        
        # Verificar si ya alcanzamos el presente
        last_timestamp_in_batch = df.iloc[-1]['timestamp']
        now = pd.Timestamp.now()
        
        print(f"Descargados {len(df)} registros hasta {last_timestamp_in_batch}")
        
        all_new_data.append(df)
        
        # Si el número de datos devueltos es menor que el límite,
        # significa que hemos llegado al final
        if len(data) < limit:
            print("✅ Alcanzado el final de los datos disponibles")
            break
        
        # Si la última vela está muy cerca del presente (dentro de 10 minutos),
        # probablemente ya llegamos al final
        time_diff = (now - last_timestamp_in_batch).total_seconds() / 60
        if time_diff < 10:
            print(f"✅ Datos actuales (hace {time_diff:.1f} minutos)")
            break
        
        # ✅ CRÍTICO: Actualizar current_start para la siguiente iteración
        # Usar el timestamp de la ÚLTIMA vela + 1ms para evitar duplicados
        current_start = int(df.iloc[-1]['close_time']) + 1
        
        time.sleep(0.2)  # Pausa para no sobrecargar la API

    if iterations >= max_iterations:
        print(f"⚠️ Alcanzado límite de {max_iterations} iteraciones")

    if all_new_data:
        df_combined = pd.concat(all_new_data, ignore_index=True)
        # Eliminar duplicados por timestamp
        df_combined = df_combined.drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        print(f"✅ Total descargado: {len(df_combined)} velas únicas")
        return df_combined
    else:
        return pd.DataFrame()


if __name__ == "__main__":
    try:
        # Cargar el DataFrame existente
        df_existing = pd.read_csv('btct2.csv')
        df_existing['timestamp'] = pd.to_datetime(df_existing['timestamp'])
        
        # Obtener el último timestamp del DataFrame existente
        last_timestamp = df_existing['timestamp'].max()
        
        print(f"Última vela en archivo: {last_timestamp}")
        print(f"Descargando nuevas velas...")

        # Obtener solo las nuevas velas desde el último timestamp
        df_new_klines = get_latest_klines(last_timestamp)

        if not df_new_klines.empty:
            # Filtrar para evitar duplicados
            df_new_klines_filtered = df_new_klines[df_new_klines['timestamp'] > last_timestamp]
            
            if not df_new_klines_filtered.empty:
                # Concatenar los DataFrames
                df_updated = pd.concat([df_existing, df_new_klines_filtered], ignore_index=True)
                print(f"Se han agregado {len(df_new_klines_filtered)} nuevas filas.")
                
                # Mantener límite de 7200 velas (5 días)
                if len(df_updated) > 7200:
                    print(f"Manteniendo límite de 7200 velas")
                    df_updated = df_updated.tail(7200).reset_index(drop=True)
                
                # Guardar el DataFrame actualizado
                df_updated.to_csv('btct2.csv', index=False)
                print("Datos actualizados y guardados en btct2.csv")
            else:
                print("No hay nuevas velas para agregar (los datos ya están al día).")
        else:
            print("No se pudieron obtener nuevas velas. Los datos ya están al día o hubo un problema con la API.")

    except FileNotFoundError:
        print("El archivo btct2.csv no se encontró. Creando uno nuevo con los últimos 5 días...")

        # Descargar últimos 5 días
        initial_start_time = datetime.now() - timedelta(days=5)
        initial_df = get_latest_klines(pd.Timestamp(initial_start_time), limit=1000) 
        
        if not initial_df.empty:
            # Mantener límite de 7200 velas
            if len(initial_df) > 7200:
                initial_df = initial_df.tail(7200).reset_index(drop=True)
            
            initial_df.to_csv('btct2.csv', index=False)
            print(f"Archivo btct2.csv creado con {len(initial_df)} velas")
        else:
            print("No se pudieron obtener datos iniciales. Verifica la conexión o la API.")
            
    except Exception as e:
        print(f"Ocurrió un error inesperado: {e}")
        import traceback
        traceback.print_exc()