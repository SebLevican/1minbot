import pandas as pd
import ta
import talib


def calculate_support_resistance(df, window=100):
    if len(df) < window:
        return df  # No calcular si no hay suficientes datos

    # Calculate rolling support and resistance
    df['resistance_400'] = df['high'].rolling(window=window).max()
    df['support_400'] = df['low'].rolling(window=window).min()
    df['resistance_pivot'] = df['high'].rolling(window=window).max()
    df['support_pivot'] = df['low'].rolling(window=window).min()

    return df

def calculate_vwap_1min(data):
    # Asegurar timestamp correcto
    data['timestamp'] = pd.to_datetime(data['timestamp'])
    data['date'] = data['timestamp'].dt.date
    
    # Typical Price
    data['typical_price'] = (data['high'] + data['low'] + data['close']) / 3
    
    # Price × Volume
    data['pv'] = data['typical_price'] * data['volume']
    
    # Acumulativo por día (reset a 00:00 UTC)
    data['volume_price'] = data['typical_price'] * data['volume']
    # VWAP final
    data['vwap'] = data['volume_price'].rolling(100).sum() / data['volume'].rolling(100).sum()
    
    return data

def calculate_rsi(df, window=14):
    rsi = ta.momentum.RSIIndicator(df['close'], window=window).rsi()
    df['rsi'] = rsi
    return df

# Método 1: Pandas (más simple)
def calculate_ema15(df,window_size=15):
    df['ema15'] = df['close'].ewm(span=15, adjust=False).mean()
    # df['ema200'] = df['close'].ewm(span=200, adjust=False).mean()
    # df['price_ema12_ratio'] = df['close'] / df['ema15']
    # df['price_ema200_ratio'] = df['close'] / df['ema200']
    # df['ema12_ema200_ratio'] = df['ema15'] / df['ema200']
    # df['volume_avg_20'] = df['volume'].rolling(window=15).mean()
    # df['volume_ratio_20'] = df['volume'] / df['volume_avg_20']
    # df['regularBull_int'] = df['regularBull'].astype(int)
    # df['hiddenBull_int'] = df['hiddenBull'].astype(int)
    # df['regularBear_int'] = df['regularBear'].astype(int)
    # df['hiddenBear_int'] = df['hiddenBear'].astype(int)
    # df['regularBull_count_10'] = df['regularBull_int'].rolling(window=window_size).sum()
    # df['hiddenBull_count_10'] = df['hiddenBull_int'].rolling(window=window_size).sum()
    # df['regularBear_count_10'] = df['regularBear_int'].rolling(window=window_size).sum()
    # df['hiddenBear_count_10'] = df['hiddenBear_int'].rolling(window=window_size).sum()
    return df

def crosses(df):
    df['crosses_above_ema'] = (df['close'] > df['ema15']) & (df['close'].shift(1) <= df['ema15'].shift(1))
    df['crosses_below_ema'] = (df['close'] < df['ema15']) & (df['close'].shift(1) >= df['ema15'].shift(1))
    df['price_below_vwap'] = df['close'] < df['vwap']   # ← Faltaba cerrar comilla
    df['price_above_vwap'] = df['close'] > df['vwap']
    df['distance_to_vwap'] = df['close'] - df['vwap']
    df['distance_to_vwap_pct'] = (df['close'] - df['vwap']) / df['vwap'] * 100
    return df

def calculate_atr(df, period=14):
    """Calcula el Average True Range (ATR)."""
    high = df['high']
    low = df['low']
    close = df['close']
    
    # Calcular True Range
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    # Calcular ATR
    df['atr'] = true_range.rolling(window=period).mean()
    df['avg_buy'] = df['taker_buy_base'].rolling(window=15).mean()
    df['taker_buy_base_ratio'] = df['taker_buy_base'] / df['avg_buy']
    df['taker_buy_base_ratio'].replace([np.inf, -np.inf], np.nan, inplace=True)
    df['taker_buy_base_ratio'].fillna(1, inplace=True)
    
    return df


from typing import Union
import numpy as np

def merge_signals(l1: list, l2: list) -> list:
    """Combina dos listas de señales.

    Parameters
    ----------
    l1 : list
        Una lista de señales.
    l2 : list
        Una lista de señales.

    Returns
    -------
    list
        Una lista de las señales combinadas.
    """
    merged_list = []
    for i in range(len(l1)):
        if l1[i] != 0:
            merged_list.append(l1[i])
        elif l2[i] != 0:
            merged_list.append(l2[i])
        else:
            merged_list.append(0)
    return merged_list

def ema(data, n):
    """
    Calcula el promedio móvil exponencial de un conjunto de datos dado.
    """
    if isinstance(data, pd.Series):
        s = data.iloc[0]
        ema_values = [s]
        for i in range(1, len(data)):
            ema_values.append((data.iloc[i] - ema_values[-1]) * (2 / (n + 1)) + ema_values[-1])
    elif isinstance(data, np.ndarray):
        s = data[0]
        ema_values = [s]
        for i in range(1, len(data)):
            ema_values.append((data[i] - ema_values[-1]) * (2 / (n + 1)) + ema_values[-1])
    else:
        raise TypeError("Input data must be a pandas Series or numpy array.")
    return np.array(ema_values)
def rolling_signal_list(l: list) -> list:
    """Encuentra el último valor no cero en una lista.

    Parameters
    ----------
    l : list
        Una lista de señales.

    Returns
    -------
    list
        Una lista del último valor no cero en l.
    """
    r_l = []
    last_valid_v = 0
    for v in l:
        if v != 0:
            last_valid_v = v
        r_l.append(last_valid_v)
    return r_l

def find_swings(data: Union[pd.DataFrame, pd.Series, list, np.ndarray], n: int = 2) -> pd.DataFrame:
    """Localiza swings en los datos ingresados usando un método de gradiente de promedio móvil.

    Parameters
    ----------
    data : pd.DataFrame | pd.Series | list | np.array
        Un dataframe OHLC de precio, o un array/lista/Series de datos de un
        indicador (ej. RSI).

    n : int, optional
        El período del promedio móvil. El valor por defecto es 2.

    Returns
    -------
    swing_df : pd.DataFrame
        Un dataframe que contiene los niveles de swing detectados.
    """
    # Preparar datos
    if isinstance(data, pd.DataFrame):
        # Datos OHLC
        high_cols = ['High', 'HIGH', 'high']
        low_cols = ['Low', 'LOW', 'low']
        
        high_col = None
        low_col = None
        
        for col in high_cols:
            if col in data.columns:
                high_col = col
                break
        
        for col in low_cols:
            if col in data.columns:
                low_col = col
                break
        
        if high_col is None or low_col is None:
            raise KeyError("DataFrame must contain either 'High'/'HIGH'/'high' and 'Low'/'LOW'/'low' columns.")
        
        hl2 = (data[high_col].values + data[low_col].values) / 2
        swing_data = pd.Series(ema(hl2, n), index=data.index)
        low_data = data[low_col].values
        high_data = data[high_col].values

    elif isinstance(data, pd.Series):
        # Datos de la serie Pandas
        swing_data = pd.Series(ema(data.fillna(0), n), index=data.index)
        low_data = data
        high_data = data

    else:
        # Encontrar swings en una fuente de datos alternativa
        data = pd.Series(data)

        # Definir datos de swing
        swing_data = pd.Series(ema(data, n), index=data.index)
        low_data = data
        high_data = data

    signed_grad = np.sign((swing_data - swing_data.shift(1)).bfill())
    swings = (signed_grad != signed_grad.shift(1).bfill()) * -signed_grad

    # Calcular los extremos del swing
    lows = []
    highs = []
    for i, swing in enumerate(swings):
        if swing < 0:
            # Swing hacia abajo, encontrar el precio bajo
            highs.append(0)
            lows.append(min(low_data[i - n + 1 : i + 1]))
        elif swing > 0:
            # Swing hacia arriba, encontrar el precio alto
            highs.append(max(high_data[i - n + 1 : i + 1]))
            lows.append(0)
        else:
            # Movimiento del precio
            highs.append(0)
            lows.append(0)

    # Determinar el último swing
    trend = rolling_signal_list(-swings)
    swings_list = merge_signals(lows, highs)
    last_swing = rolling_signal_list(swings_list)

    # Necesito devolver tanto una lista del último swing bajo como del último swing alto
    last_low = rolling_signal_list(lows)
    last_high = rolling_signal_list(highs)

    swing_df = pd.DataFrame(
        data={"Highs": last_high, "Lows": last_low, "Last": last_swing, "Trend": trend},
        index=swing_data.index,
    )

    return swing_df

def classify_swings(swing_df: pd.DataFrame, tol: int = 0) -> pd.DataFrame:
    """Clasifica un dataframe de swings (de find_swings) en máximos más altos,
    mínimos más altos, máximos más bajos y mínimos más bajos.


    Parameters
    ----------
    swing_df : pd.DataFrame
        El dataframe devuelto por find_swings.

    tol : int, optional
        La tolerancia de clasificación. El valor por defecto es 0.

    Returns
    -------
    swing_df : pd.DataFrame
        Un dataframe que contiene los swings clasificados.
    """
    # Crear copia del dataframe de swing
    swing_df = swing_df.copy()

    new_level = np.where(swing_df.Last != swing_df.Last.shift(), 1, 0)

    candles_since_last = candles_between_crosses(new_level, initial_count=1)

    # Agregar columna 'velas desde el último swing' CSLS
    swing_df["CSLS"] = candles_since_last

    # Encontrar zonas de Soporte y Resistencia fuertes
    swing_df["Support"] = (swing_df.CSLS > tol) & (swing_df.Trend == 1)
    swing_df["Resistance"] = (swing_df.CSLS > tol) & (swing_df.Trend == -1)

    # Encontrar máximos más altos y mínimos más bajos
    swing_df["Strong_lows"] = (
        swing_df["Support"] * swing_df["Lows"]
    )  # Devuelve valores altos cuando hay un soporte fuerte
    swing_df["Strong_highs"] = (
        swing_df["Resistance"] * swing_df["Highs"]
    )  # Devuelve valores altos cuando hay una resistencia fuerte

    # Eliminar duplicados para preservar los índices de los nuevos niveles
    swing_df["FSL"] = unroll_signal_list(
        swing_df["Strong_lows"]
    )  # Primero de los nuevos mínimos fuertes
    swing_df["FSH"] = unroll_signal_list(
        swing_df["Strong_highs"]
    )  # Primero de los nuevos máximos fuertes

    # Ahora comparar cada valor no cero con el valor no cero anterior.
    low_change = np.sign(swing_df.FSL) * (
        swing_df.FSL
        - swing_df.Strong_lows.replace(to_replace=0, method="ffill").shift()
    )
    high_change = np.sign(swing_df.FSH) * (
        swing_df.FSH
        - swing_df.Strong_highs.replace(to_replace=0, method="ffill").shift()
    )

    # el primer low_change > 0.0 no es un HL
    r_hl = []
    first_valid_idx = -1
    for i in low_change.index:
        v = low_change[i]
        if first_valid_idx == -1 and not np.isnan(v) and v != 0.0:
            first_valid_idx = i
        if first_valid_idx != -1 and i > first_valid_idx and v > 0.0:
            hl = True
        else:
            hl = False
        r_hl.append(hl)

    # el primer high_change < 0.0 no es un LH
    r_lh = []
    first_valid_idx = -1
    for i in high_change.index:
        v = high_change[i]
        if first_valid_idx == -1 and not np.isnan(v) and v != 0.0:
            first_valid_idx = i
        if first_valid_idx != -1 and i > first_valid_idx and v < 0.0:
            lh = True
        else:
            lh = False
        r_lh.append(lh)

    swing_df["LL"] = np.where(low_change < 0, True, False)
    swing_df["HL"] = r_hl
    swing_df["HH"] = np.where(high_change > 0, True, False)
    swing_df["LH"] = r_lh

    return swing_df

def candles_between_crosses(binary_crosses: list, initial_count: int = 0) -> list:
    """Encuentra el número de velas entre cruces binarios.

    Parameters
    ----------
    binary_crosses : list
        Una lista de cruces binarios.
    initial_count : int, optional
        El conteo inicial. El valor por defecto es 0.

    Returns
    -------
    list
        Una lista del número de velas entre cruces.
    """
    candles_since_last = []
    count = initial_count
    for cross in binary_crosses:
        if cross != 0:
            candles_since_last.append(count)
            count = 1
        else:
            candles_since_last.append(count)
            count += 1
    return candles_since_last

def unroll_signal_list(signal_list: list) -> list:
    """
    Desenrolla una lista de señales, preservando la última señal no cero.

    Parameters
    ----------
    signal_list : list
        Una lista de señales, donde los valores no cero indican una señal.

    Returns
    -------
    list
        Una lista donde cada elemento es la última señal no cero
        o cero si aún no se ha encontrado ninguna señal no cero.
    """
    unrolled_list = []
    last_non_zero = 0
    for signal in signal_list:
        if signal != 0:
            last_non_zero = signal
        unrolled_list.append(last_non_zero)
    return unrolled_list

def detect_divergence(
    classified_price_swings: pd.DataFrame,
    classified_indicator_swings: pd.DataFrame,
    tol: int = 2,
    method: int = 1,
) -> pd.DataFrame:
    """Detecta divergencia entre los swings del precio y los swings en un indicador.

    Parameters
    ----------
    classified_price_swings : pd.DataFrame
        La salida de classify_swings usando datos OHLC.

    classified_indicator_swings : pd.DataFrame
        La salida de classify_swings usando datos del indicador.

    tol : int, optional
        El número de velas dentro de las cuales se deben cumplir las condiciones.
        El valor por defecto es 2.

    method : int, optional
        El método a utilizar al detectar divergencia (0 o 1). El valor por defecto es 0.

    Raises
    ------
    Exception
        Cuando se solicita un método no reconocido de detección de divergencia.

    Returns
    -------
    divergence : pd.DataFrame
        Un dataframe que contiene señales de divergencia.

    Notes
    -----
    Las opciones para el método incluyen:
        0: usar ambos swings de precio e indicador para detectar divergencia (por defecto)

        1: usar solo los swings del indicador para detectar divergencia (más sensible)
    """
    regular_bullish = []
    regular_bearish = []
    hidden_bullish = []
    hidden_bearish = []

    if method == 0:
        for i in range(len(classified_price_swings)):
            # Mirar hacia atrás en cada uno

            # DIVERGENCIA ALCISTA REGULAR
            if (
                sum(classified_price_swings["LL"][i - tol + 1 : i + 1])
                + sum(classified_indicator_swings["HL"][i - tol + 1 : i + 1])
                > 1
            ):
                regular_bullish.append(True)
            else:
                regular_bullish.append(False)

            # DIVERGENCIA BAJISTA REGULAR
            if (
                sum(classified_price_swings["HH"][i - tol + 1 : i + 1])
                + sum(classified_indicator_swings["LH"][i - tol + 1 : i + 1])
                > 1
            ):
                regular_bearish.append(True)
            else:
                regular_bearish.append(False)

            # DIVERGENCIA ALCISTA OCULTA
            if (
                sum(classified_price_swings["HL"][i - tol + 1 : i + 1])
                + sum(classified_indicator_swings["LL"][i - tol + 1 : i + 1])
                > 1
            ):
                hidden_bullish.append(True)
            else:
                hidden_bullish.append(False)

            # DIVERGENCIA BAJISTA OCULTA
            if (
                sum(classified_price_swings["LH"][i - tol + 1 : i + 1])
                + sum(classified_indicator_swings["HH"][i - tol + 1 : i + 1])
                > 1
            ):
                hidden_bearish.append(True)
            else:
                hidden_bearish.append(False)

        divergence = pd.DataFrame(
            data={
                "regularBull": regular_bullish,
                "regularBear": regular_bearish,
                "hiddenBull": hidden_bullish,
                "hiddenBear": hidden_bearish,
            },
            index=classified_price_swings.index,
        )
    elif method == 1:
        # Usar solo los swings del indicador para detectar divergencia
        # for i in range(len(classified_price_swings)):
        if True:
            price_at_indi_lows = (
                classified_indicator_swings["FSL"] != 0
            ) * classified_price_swings["Lows"]
            price_at_indi_highs = (
                classified_indicator_swings["FSH"] != 0
            ) * classified_price_swings["Highs"]

            # Determinar el cambio en el precio entre los mínimos del indicador
            price_at_indi_lows_change = np.sign(price_at_indi_lows) * (
                price_at_indi_lows
                - price_at_indi_lows.replace(to_replace=0).ffill().shift()
            )
            price_at_indi_highs_change = np.sign(price_at_indi_highs) * (
                price_at_indi_highs
                - price_at_indi_lows.replace(to_replace=0).ffill().shift()
            )

            # DETECTAR DIVERGENCIAS
            regular_bullish = (classified_indicator_swings["HL"]) & (
                price_at_indi_lows_change < 0
            )
            regular_bearish = (classified_indicator_swings["LH"]) & (
                price_at_indi_highs_change > 0
            )
            hidden_bullish = (classified_indicator_swings["LL"]) & (
                price_at_indi_lows_change > 0
            )
            hidden_bearish = (classified_indicator_swings["HH"]) & (
                price_at_indi_highs_change < 0
            )

        divergence = pd.DataFrame(
            data={
                "regularBull": regular_bullish,
                "regularBear": regular_bearish,
                "hiddenBull": hidden_bullish,
                "hiddenBear": hidden_bearish,
            },
            index=classified_price_swings.index,
        )

    else:
        raise Exception("Error: unrecognised method of divergence detection.")

    return divergence

def calculate_divergence_strength(df: pd.DataFrame, i: int, lookback: int = 20) -> float:
    """
    Calcula la fuerza de la divergencia en el índice i, mirando hacia atrás 'lookback' períodos.

    Parameters:
    ----------
    df : pd.DataFrame
        El DataFrame que contiene los datos de precio y del indicador, incluyendo las columnas de divergencia.
    i : int
        El índice de la fila para la cual se calcula la fuerza de la divergencia.
    lookback : int, optional
        El número de períodos para mirar hacia atrás. El valor por defecto es 20.

    Returns:
    -------
    float
        Un valor que representa la fuerza de la divergencia.
    """
    # Asegurarse de no mirar más allá del inicio del DataFrame
    start_index = max(0, i - lookback)
    divergence_count = 0
    
    # Pesos para diferentes tipos de divergencia (ajustables)
    regular_weight = 1.0
    hidden_weight = 0.7

    # Iterar sobre el rango de lookback
    for j in range(start_index, i + 1):
        # Contar divergencias alcistas y bajistas, aplicando pesos
        if df.at[df.index[j], 'regularBull']:
            divergence_count += regular_weight
        if df.at[df.index[j], 'regularBear']:
            divergence_count += regular_weight
        if df.at[df.index[j], 'hiddenBull']:
            divergence_count += hidden_weight
        if df.at[df.index[j], 'hiddenBear']:
            divergence_count += hidden_weight

    # Normalizar el conteo de divergencias por el período de lookback
    divergence_strength = divergence_count / lookback if lookback > 0 else 0.0
    return divergence_strength

def long_indicators(df):
    df= calculate_rsi(df)
    df['ema12'] = df['close'].ewm(span=12, adjust=False).mean()
    df['price_ema15_distance'] = df['close'] - df['ema15']
    df['price_ema15_distance_pct'] = df['price_ema15_distance'] / df['ema15'] * 100

    volatility_periods = {
        'vol_5min': 5, 'vol_15min': 15, 'vol_1h': 60, 'vol_4h': 240, 'vol_1d': 1440
    }
    
    for name, period in volatility_periods.items():
        if len(df) >= period:
            returns = df['close'].pct_change(1) * 100
            df[name] = returns.rolling(period).std()

    if 'vol_1h' in df.columns:
        df['vol_percentile'] = df['vol_1h'].rolling(100).rank(pct=True)
        vol_regime_conditions = [
            df['vol_percentile'] > 0.7,
            df['vol_percentile'] < 0.3
        ]
        vol_regime_choices = ['high_vol', 'low_vol']
        df['vol_regime'] = np.select(vol_regime_conditions, vol_regime_choices, default='med_vol')
    

    if 'vol_regime' in df.columns:
        vol_multiplier = np.where(
            df['vol_regime'] == 'high_vol', 0.6,
            np.where(df['vol_regime'] == 'low_vol', 1.4, 1.0)
        )
    else:
        vol_multiplier = np.ones(len(df))

    momentum_periods = {
        'momentum_5min': 5, 'momentum_15min': 15, 'momentum_30min': 30,
        'momentum_1h': 60, 'momentum_2h': 120, 'momentum_4h': 240, 'momentum_1d': 1440
    }
    
    for name, period in momentum_periods.items():
        if len(df) >= period:
            df[name] = df['close'].pct_change(period) * 100

    momentum_timeframes = {
        'momentum_5min': 5,
        'momentum_15min': 15, 
        'momentum_30min': 30
    }

    # Calcular momentum para cada timeframe si no existen
    for name, period in momentum_timeframes.items():
        if name not in df.columns and len(df) >= period:
            df[name] = df['close'].pct_change(period) * 100

    available_momentums = [col for col in momentum_timeframes.keys() if col in df.columns]

    if len(available_momentums) >= 2:
        # Promedio de momentum strength across timeframes
        momentum_strengths = []
        for mom_col in available_momentums:
            strength = abs(df[mom_col]) / (df[mom_col].rolling(20).std() + 0.001)
            momentum_strengths.append(strength)
        
        df['momentum_strength_avg'] = sum(momentum_strengths) / len(momentum_strengths)
        df['momentum_percentile'] = df['momentum_strength_avg'].rolling(50).rank(pct=True)
        
        df['momentum_regime'] = np.where(
            df['momentum_percentile'] > 0.6, 'strong_momentum', 'weak_momentum'
        )
    else:
        # Fallback si no hay suficientes
        df['momentum_regime'] = 'weak_momentum'
    if 'momentum_1h' in df.columns:
        df['momentum_strength'] = abs(df['momentum_1h']) / (df['momentum_1h'].rolling(50).std() + 0.001)
        df['momentum_percentile'] = df['momentum_strength'].rolling(100).rank(pct=True)

    if 'momentum_regime' in df.columns:
        momentum_multiplier = np.where(
            df['momentum_regime'] == 'strong_momentum', 1.3, 0.7
        )
    else:
        momentum_multiplier = np.ones(len(df))        
# Del código add_adaptive_ema_regime_features que usaste antes:

    # 1. Primero se calcula el slope básico de EMA15
    df['ema15_slope_1'] = df['ema15'].diff(1)  # Diferencia de 1 período
    returns_1h = df['close'].pct_change(1) * 100
    df['vol_1h'] = returns_1h.rolling(60).std()

    # 2. Calcular percentil de volatilidad
    df['vol_percentile'] = df['vol_1h'].rolling(100).rank(pct=True)

    # 3. Asignar régimen numérico
    df['vol_regime_numeric'] = np.where(
        df['vol_percentile'] > 0.7, 2,      # high_vol = 2
    np.where(df['vol_percentile'] < 0.3, 0, 1) )
     # low_vol = 0, medium = 1
    # 2. Luego se calcula el multiplier adaptativo basado en régimen de volatilidad
    vol_multiplier = np.where(
        df['vol_regime_numeric'] == 2, 0.6,      # high_vol: conservador
        np.where(df['vol_regime_numeric'] == 0, 1.4, 1.0)  # low_vol: agresivo, normal: 1.0
    )

    # 3. Finalmente se combina:
    df['ema15_slope_1_adaptive'] = df['ema15_slope_1'] * vol_multiplier
    df['price_ema15_distance'] = df['close'] - df['ema15']

    df['price_ema15_distance_pct'] = df['price_ema15_distance'] / df['ema15'] * 100
    

    df['price_ema15_distance_adaptive'] = df['price_ema15_distance_pct'] * vol_multiplier * momentum_multiplier

    df['rsi_adaptive'] = df['rsi'] * vol_multiplier * momentum_multiplier
    df['distance_to_vwap'] = df['close'] - df['vwap']
    df['distance_to_vwap_pct'] = df['distance_to_vwap'] / df['vwap'] * 100
    df['hl_range_pct'] = (df['high'] - df['low']) / df['close'] * 100

    if 'vol_cumsum_daily' not in df.columns:
        df['vol_cumsum_daily'] = df['volume'].rolling(1440).sum()

    df['ema12_ema15_spread'] = df['ema12'] - df['ema15']
    df['ema_velocity'] = df['ema12_ema15_spread'].diff(1)
    df['volume_avg_20'] = df['volume'].rolling(20).mean()
    df['volume_ratio_20'] = df['volume'] / df['volume_avg_20']
   
    momentum_periods = {
        'momentum_5min': 5, 'momentum_15min': 15, 'momentum_30min': 30,
        'momentum_1h': 60, 'momentum_2h': 120, 'momentum_4h': 240, 'momentum_1d': 1440
    }
    
    for name, period in momentum_periods.items():
        if len(df) >= period:
            df[name] = df['close'].pct_change(period) * 100

    for period in [1, 3, 5, 10]:
        df[f'ema15_slope_{period}'] = df['ema15'].diff(period)
    

    df['ema15_acceleration'] = df['ema15_slope_3'].diff(2)
    return df  

def add_indicators(df):
    df = calculate_support_resistance(df)
    df = calculate_vwap_1min(df)
    
    df = calculate_atr(df)
    #df= calculate_rsi(df)
    
    # try:
    #     price_swings = find_swings(df)
    #     indicator_swings = find_swings(df['rsi'])  # Usar la columna 'rsi' del DataFrame
    #     classified_price_swings = classify_swings(price_swings)
    #     classified_indicator_swings = classify_swings(indicator_swings)
    #     divergence_df = detect_divergence(classified_price_swings, classified_indicator_swings)

    #     # Combinar los resultados de la divergencia con el DataFrame original
    #     df = pd.concat([df, divergence_df], axis=1)

    #     # Calcular la fuerza de la divergencia y agregarla como una nueva columna
    #     df['divergence_strength'] = [calculate_divergence_strength(df, i) for i in range(len(df))]
    # except Exception as e:
    #     print(f"Error al calcular la divergencia: {e}")
    #     # Si hay un error, crea columnas vacías para que el resto del código no falle.
    #     df['regularBull'] = False
    #     df['regularBear'] = False
    #     df['hiddenBull'] = False
    #     df['hiddenBear'] = False
    #     df['divergence_strength'] = 0  # o np.nan, dependiendo de cómo quieras manejar los datos faltantes
    
    #df = detect_rsi_divergence(df)
    df = calculate_ema15(df)
    df = crosses(df)
    df.columns = df.columns.str.lower()

    return df


def check_trade_exit(row, direction, stop_loss, take_profit, original_take_profit, original_stop_loss, original_open_price, logger=None):
    """
    Verifica condiciones de cierre para un trade abierto.
    Args:
        row: Serie de pandas con datos de la vela actual
        direction: 1 (LONG) o -1 (SHORT)
        stop_loss: Precio de stop loss actual
        take_profit: Precio de take profit actual
        original_open_price: Precio de apertura del trade
        debug: Bool para mostrar logs detallados
    Returns:
        Tuple (bool, int): 
            - (True, TP_LONG/TP_SHORT/SL_LONG/SL_SHORT) si se cierra
            - (False, None) si no hay cierre
    """
    # Constantes para tipos de cierre
    TP_LONG = 1
    TP_SHORT = -1
    SL_LONG = -2
    SL_SHORT = -3
    BE = 2  # Break-even

    # Validación inicial
    if None in [stop_loss, take_profit]:
        if logger:
            logger.error('SL/TP inválidos en check_trade_exit', 
                            [f'Index: {row.Index}', f'SL: {stop_loss}', f'TP: {take_profit}'])
        return False, None, None

    if logger:
        logger.debug("Verificando cierre",
                 [f"Index: {row.Index}",
                  f"Direction: {direction}",
                  f"SL: {stop_loss}",
                  f"TP: {take_profit}",
                  f"Precio: {row.close}",
                  f'high: {row.high}',
                  f'low: {row.low}'])

    # --- Prioridad 1: Verificar TP ---
    if direction == 1 and row.high >= take_profit:  # LONG
        if logger:
            logger.info("TP (LONG)", [f"Precio: {row.high} >= TP: {take_profit}"])
        return True, TP_LONG, row.high

    elif direction == -1 and row.low <= take_profit:  # SHORT
        if logger:
            logger.info("TP (SHORT)", 
                     [f"Precio: {row.low} <= TP: {take_profit}"])
        return True, TP_SHORT, row.low

    # --- Prioridad 2: Verificar SL ---
    elif direction == 1 and row.low <= stop_loss:  # LONG
        if logger:
            logger.info( "SL (LONG)", 
                     [f"Precio: {row.low} <= SL: {stop_loss}"])
        return True, SL_LONG, row.low
    
    elif direction == -1 and row.high >= stop_loss:  # short
        if logger:
            logger.info( "SL (short)", 
                     [f"Precio: {row.low} >= SL: {stop_loss}"])
        return True, SL_SHORT, row.high

    # --- Prioridad 3: Verificar Break-even ---
    elif stop_loss == original_open_price and row.low <= stop_loss and direction == 1:
        if logger:
            logger.info( "Break-even (LONG)", 
                     [f"Precio: {row.low} tocó SL: {stop_loss}"])
        return True, BE, row.low

    elif stop_loss == original_open_price and row.high >= stop_loss and direction == -1:
        if logger:
            logger.info( "Break-even (SHORT)", 
                     [f"Precio: {row.high} tocó SL: {stop_loss}"])
        return True, BE, row.high


    # --- Si no se activó nada ---
    return False, None, None

from trade_utils import check_trailing_logic, hybrid_exit_decision_row_by_row


def assess_stop_loss_risk_single_row(df, current_idx, row, trade, direction):
    """
    Evaluar riesgo de stop_loss para un solo row
    """
    
    entry_price = trade.entry_price
    current_sl = trade.stop_loss
    
    # Calcular pérdida actual
    if direction == 'LONG':
        current_loss = (entry_price - row.close) / entry_price
        distance_to_sl = abs(row.close - current_sl) / entry_price
    else:
        current_loss = (row.close - entry_price) / entry_price  
        distance_to_sl = abs(row.close - current_sl) / entry_price
    
    # Obtener scores si están disponibles
    try:
        reversal_score = df.iloc[current_idx].get('reversal_score', 0.5)
        favorable_score = df.iloc[current_idx].get('favorable_score', 0.5)
        volume_decline = df.iloc[current_idx].get('volume_decline', False)
    except:
        reversal_score = 0.5
        favorable_score = 0.5
        volume_decline = False
    
    # Señales de alto riesgo de SL
    high_risk_signals = [
        current_loss > 0.001,           # Ya en pérdida >0.1%
        reversal_score > 0.8,           # Señales de reversal muy fuertes
        favorable_score < 0.3,          # Contexto muy desfavorable
        volume_decline,                 # Volumen decayendo
        distance_to_sl < 0.005          # Muy cerca del SL (<0.5%)
    ]
    
    risk_score = sum(high_risk_signals) / len(high_risk_signals)
    
    return {
        'high_stop_loss_risk': risk_score > 0.6,  # 60%+ de señales
        'risk_score': risk_score,
        'risk_signals': high_risk_signals,
        'current_loss': current_loss,
        'distance_to_sl': distance_to_sl
    }

#should_close_remaining_partial

def assess_stop_loss_risk_single_row_debug(df, current_idx, row, trade, direction):
    """
    Evaluar riesgo de stop_loss para un solo row - CON DEBUGGING
    """
    
    entry_price = trade.entry_price
    current_sl = trade.stop_loss
    
    # Calcular pérdida actual
    if direction == 'LONG':
        current_loss = (entry_price - row.close) / entry_price
        distance_to_sl = abs(row.close - current_sl) / entry_price
    else:
        current_loss = (row.close - entry_price) / entry_price  
        distance_to_sl = abs(row.close - current_sl) / entry_price
    
    # Obtener scores si están disponibles
    try:
        reversal_score = df.iloc[current_idx].get('reversal_score', 0.5)
        favorable_score = df.iloc[current_idx].get('favorable_score', 0.5)
        volume_decline = df.iloc[current_idx].get('volume_decline', False)
    except:
        reversal_score = 0.5
        favorable_score = 0.5
        volume_decline = False
    
    # Señales de alto riesgo de SL
    signal_1 = current_loss > 0.001           # Ya en pérdida >0.1%
    signal_2 = reversal_score > 0.7           # Señales de reversal muy fuertes
    signal_3 = favorable_score < 0.4          # Contexto muy desfavorable
    signal_4 = volume_decline                 # Volumen decayendo
    signal_5 = distance_to_sl < 0.002         # Muy cerca del SL (<0.5%)
    
    critical_zone  = distance_to_sl < 0.001
    high_risk_signals = [signal_1, signal_2, signal_3, signal_4, signal_5]
    risk_score = sum(high_risk_signals) / len(high_risk_signals)
    
    if critical_zone:
        print(f"🚨 CRITICAL ZONE: Distance to SL = {distance_to_sl*100:.3f}%")
        #return {'high_stop_loss_risk': True, 'reason': 'critical_zone',
                #'risk_score':risk_score}
    
        return {
        'high_stop_loss_risk': True, 
        'reason': 'critical_zone',
        'risk_score': 1.0,  # Máximo riesgo en zona crítica
        'risk_signals': high_risk_signals,
        'current_loss': current_loss,
        'distance_to_sl': distance_to_sl,
        'signal_details': {
            'current_loss_signal': signal_1,
            'reversal_score_signal': signal_2,
            'favorable_score_signal': signal_3,
            'volume_decline_signal': signal_4,
            'close_to_sl_signal': signal_5,
            'critical_zone_override': True  # ← Indicador especial
        }
    }
    
    #return {'high_stop_loss_risk:' risk_score > 0.4}

    # 🔍 DEBUGGING DETALLADO
    print(f"\n🔍 STOP-LOSS RISK ASSESSMENT DEBUG:")
    print(f"   Entry Price: {entry_price:.2f}")
    print(f"   Current Price: {row.close:.2f}")
    print(f"   Current SL: {current_sl:.2f}")
    print(f"   Direction: {direction}")
    print(f"")
    print(f"   📊 RISK SIGNALS:")
    print(f"   1. Current Loss > 0.1%: {signal_1} (loss: {current_loss*100:+.2f}%)")
    print(f"   2. Reversal Score > 0.8: {signal_2} (score: {reversal_score:.2f})")
    print(f"   3. Favorable < 0.3: {signal_3} (score: {favorable_score:.2f})")
    print(f"   4. Volume Decline: {signal_4}")
    print(f"   5. Close to SL < 0.5%: {signal_5} (distance: {distance_to_sl*100:.2f}%)")
    print(f"")
    print(f"   📈 FINAL ASSESSMENT:")
    print(f"   Risk Score: {risk_score:.1%} ({sum(high_risk_signals)}/{len(high_risk_signals)} signals)")
    print(f"   High Risk? {risk_score > 0.4} (threshold: 60%)")
    print(f"")
    
    return {
        'high_stop_loss_risk': risk_score > 0.4,
        'risk_score': risk_score,
        'risk_signals': high_risk_signals,
        'current_loss': current_loss,
        'distance_to_sl': distance_to_sl,
        'signal_details': {
            'current_loss_signal': signal_1,
            'reversal_score_signal': signal_2,
            'favorable_score_signal': signal_3,
            'volume_decline_signal': signal_4,
            'close_to_sl_signal': signal_5
        }
    }


def should_close_remaining_partial_with_hybrid_debug(df, i, row, trade, direction, partial_entry_price, stop_loss, 
                                                   ml_predictor=None, use_extend_model=False):
    """
    Versión con debugging completo
    """
    
    print(f"\n🔸 PARTIAL CLOSE CHECK at {i} - DEBUGGING MODE")
    print(f"   Current Price: {row.close:.2f}")
    print(f"   Entry Price: {trade.entry_price:.2f}")
    print(f"   Stop Loss: {stop_loss:.2f}")
    
    # 1. EVALUACIÓN DE RIESGO DE STOP LOSS - CON DEBUG
    risk_assessment = assess_stop_loss_risk_single_row_debug(df, i, row, trade, direction)
    
    if risk_assessment['high_stop_loss_risk']:
        print(f"🚨 HIGH STOP-LOSS RISK DETECTED!")
        print(f"   Using HYBRID system (based on 94.6% win rate data)")
        
        # Usar sistema híbrido
        hybrid_result = hybrid_exit_decision_row_by_row(df, i, row, trade, direction)
        
        print(f"   🎯 Hybrid Decision: {hybrid_result['system_mode']} mode")
        print(f"   📊 Confirmations: {hybrid_result['confirmation_count']}/{hybrid_result['confirmation_needed']}")
        print(f"   💹 Current P&L: {hybrid_result['current_profit_pct']:+.2f}%")
        
        if hybrid_result['should_exit']:
            print(f"   🚪 HYBRID EXIT: {hybrid_result['exit_reason']}")
            return True, hybrid_result['exit_reason'], hybrid_result['exit_price']
        else:
            print(f"   ✋ HYBRID HOLD: {hybrid_result['exit_reason']}")
            return False, hybrid_result['exit_reason'], None
    else:
        print(f"✅ Low stop-loss risk - proceeding with normal logic")
    
    # 2. RESTO DE LA LÓGICA NORMAL
    if use_extend_model and ml_predictor and ml_predictor.has_extend_model:
        print(f"🤖 Using Extension Model for decision at {i}")
        
        # ... resto del código Extension ML ...
        
    # 3. FALLBACK A TRAILING
    print(f"🔄 Proceeding with trailing stop logic")
    
    # Tu lógica trailing normal aquí...
    return False, 'debug_mode_trailing', None


def check_features_availability(df, current_idx):
    """
    Verificar qué features están disponibles en el DataFrame
    """
    
    print(f"\n🔍 FEATURE AVAILABILITY CHECK:")
    
    features_to_check = [
        'reversal_score', 'favorable_score', 'volume_decline',
        'momentum_divergence', 'resistance_nearby', 'volume_ratio_20',
        'momentum_5', 'bullish_confluence'
    ]
    
    available = []
    missing = []
    
    for feature in features_to_check:
        if feature in df.columns:
            try:
                value = df.iloc[current_idx][feature]
                available.append((feature, value))
                print(f"   ✅ {feature}: {value}")
            except:
                missing.append(feature)
                print(f"   ❌ {feature}: ERROR accessing value")
        else:
            missing.append(feature)
            print(f"   ❌ {feature}: Column not found")
    
    print(f"\n   📊 Summary: {len(available)} available, {len(missing)} missing")
    
    return {
        'available': available,
        'missing': missing,
        'has_required_features': 'reversal_score' in [f[0] for f in available] and 'favorable_score' in [f[0] for f in available]
    }


# Función temporal para diagnosticar
def diagnose_hybrid_issue(df, i, row, trade, direction):
    """
    Función de diagnóstico completo
    """
    
    print(f"\n🔬 HYBRID SYSTEM DIAGNOSIS")
    print(f"=" * 50)
    
    # 1. Verificar features
    feature_check = check_features_availability(df, i)
    
    # 2. Evaluar riesgo con debug
    risk_assessment = assess_stop_loss_risk_single_row_debug(df, i, row, trade, direction)
    
    # 3. Recomendaciones
    print(f"\n💡 RECOMMENDATIONS:")
    
    if not feature_check['has_required_features']:
        print(f"   ⚠️ Missing required features (reversal_score, favorable_score)")
        print(f"   → Ensure calculate_contextual_exit_signals() is called before backtesting")
    
    if risk_assessment['risk_score'] == 0:
        print(f"   ⚠️ Risk score is 0% - no signals detected")
        print(f"   → Check if features are properly calculated")
        print(f"   → Consider lowering risk threshold from 60% to 40%")
    
    if 0 < risk_assessment['risk_score'] < 0.6:
        print(f"   ℹ️ Risk detected but below threshold ({risk_assessment['risk_score']:.1%})")
        print(f"   → Consider using lower threshold or hybrid system always")
    
    return risk_assessment

# Para usar temporalmente:
# diagnosis = diagnose_hybrid_issue(df, i, row, trade, direction)



def should_close_remaining_partial(df, i, row, trade, direction, partial_entry_price, stop_loss, 
                                             ml_predictor=None, use_extend_model=False):
    """
    Versión mejorada con sistema híbrido selectivo
    """
    if direction == 1:
        direction = 'LONG'
    elif direction == -1:
        direction = 'SHORT'
    
    # print(direction)
    # # 1. EVALUACIÓN DE RIESGO DE STOP LOSS
    # risk_assessment = assess_stop_loss_risk_single_row_debug(df, i, row, trade, direction)
    # print(f'direction: {direction}')
    # if risk_assessment['high_stop_loss_risk']:
    #     print(f"🚨 High stop-loss risk detected (score: {risk_assessment['risk_score']:.1%})")
    #     print(f"   Using HYBRID system (based on 94.6% win rate data)")
        
    #     # Usar sistema híbrido para trades con alto riesgo de SL
    #     hybrid_result = hybrid_exit_decision_row_by_row(df, i, row, trade, direction)
        
    #     print(f"   🎯 Hybrid Decision: {hybrid_result['system_mode']} mode")
    #     print(f"   📊 Confirmations: {hybrid_result['confirmation_count']}/{hybrid_result['confirmation_needed']}")
    #     print(f"   💹 Current P&L: {hybrid_result['current_profit_pct']:+.2f}%")
        
    #     if hybrid_result['should_exit']:
    #         print(f"   🚪 HYBRID EXIT: {hybrid_result['exit_reason']}")
    #         return True, hybrid_result['exit_reason'], hybrid_result['exit_price']
    #     else:
    #         print(f"   ✋ HYBRID HOLD: {hybrid_result['exit_reason']}")
    #         return False, hybrid_result['exit_reason'], None
    
    # 2. SI NO HAY RIESGO ALTO, USAR LÓGICA NORMAL
    if use_extend_model and ml_predictor and ml_predictor.has_extend_model:
        print(f"🤖 Using Extension Model for decision at {i}")
        
        # Extraer features del momento actual
        current_row_df = df.iloc[[i]]
        
        # Predicción con Extension Model
        extension_result = ml_predictor.predict_extension(current_row_df)
        
        if not extension_result['error']:
            should_extend = extension_result['should_extend']
            extend_proba = extension_result['extend_probability']
            
            print(f"   🎯 Extension ML: {extend_proba:.1%} → {'MAINTAIN' if should_extend else 'CLOSE'}")
            
            if should_extend:
                # ✅ MANTENER: Usar trailing conservador como backup
                trailing_result = check_trailing_logic(
                    df, i, row, direction, trade.entry_price, stop_loss, 
                    trade.take_profit, trade.original_tp, 
                    trade.breakeven_triggered, trade.partial_tp_achieved
                )
                
                new_sl, breakeven_triggered, partial_tp_achieved, \
                partial_should_open, partial_price, should_exit, \
                exit_reason, exit_price = trailing_result
                
                # ✅ ACTUALIZAR TRADE
                trade.stop_loss = new_sl
                trade.breakeven_triggered = breakeven_triggered
                
                # ✅ ACTUALIZAR DATAFRAME
                df.loc[i, 'breakeven_triggered'] = breakeven_triggered
                df.loc[i, 'partial_tp_achieved'] = partial_tp_achieved
                
                # Solo cerrar si trailing dice que sí
                return should_exit, exit_reason if should_exit else 'ml_extension_hold', exit_price
            else:
                # ✅ CERRAR: ML dice que no vale la pena extender
                df.loc[i, 'breakeven_triggered'] = trade.breakeven_triggered
                df.loc[i, 'partial_tp_achieved'] = trade.partial_tp_achieved
                return True, 'ml_extension_close', row.close
        else:
            print(f"   ⚠️ Extension ML error, fallback to trailing")
    
    # 3. FALLBACK A LÓGICA TRAILING NORMAL
    trailing_result = check_trailing_logic(
        df, i, row, direction, trade.entry_price, stop_loss, 
        trade.take_profit, trade.original_tp, 
        trade.breakeven_triggered, trade.partial_tp_achieved
    )
    
    new_sl, breakeven_triggered, partial_tp_achieved, \
    partial_should_open, partial_price, should_exit, \
    exit_reason, exit_price = trailing_result
    
    # Actualizar trade y dataframe
    trade.stop_loss = new_sl
    trade.breakeven_triggered = breakeven_triggered
    df.loc[i, 'breakeven_triggered'] = breakeven_triggered
    df.loc[i, 'partial_tp_achieved'] = partial_tp_achieved
    
    return should_exit, exit_reason if should_exit else 'trailing_hold', exit_price

def calculate_signal_score(df, i, row, logger=None):
    """
    Signal Score V2: Optimizado para eliminar SL inmediatos (<11 candles)
    Enfoque: Features que predicen trades que fallan rápidamente
    """
    
    LONG, SHORT = 1, -1
    if row.crosses_above_ema == True:
        target_direction = 1
    elif row.crosses_below_ema == True:
        target_direction = -1
    
    # Scores individuales
    current_scores = {
        'vol_score': 0,
        'rsi_score': 0,
        'atr_score': 0,
        'taker_score': 0,
        'ema_score': 0,
        'trend_score': 0,
        'support_resistance_score': 0,  # NUEVO
        'momentum_score': 0,            # NUEVO
        'volume_confirmation_score': 0   # NUEVO
    }
    
    total_score = 0
    logs = []

    # =================================================================
    # FUNCIONES INTERNAS OPTIMIZADAS PARA ANTI-SL INMEDIATOS
    # =================================================================
    
    def calculate_ema_score_long_v2(row):
        """EMA Score más estricto para evitar SL inmediatos"""
        score = 0
        
        # MÁS ESTRICTO: Precio debe estar claramente por encima de EMA12
        if row.price_ema12_ratio <= 1.0005:  # Muy cerca = peligro SL
            score -= 300  # Penalización MUY fuerte
        elif row.price_ema12_ratio <= 1.001:  # Todavía riesgoso
            score -= 100
        elif row.price_ema12_ratio >= 1.002:  # Zona segura
            score += 150
        else:
            score += 50

        # Tendencia superior debe ser clara
        if row.price_ema200_ratio >= 1.005:  # Más estricto que antes
            score += 100
        elif row.price_ema200_ratio >= 1.002:
            score += 30
        else:
            score -= 150  # Penalización por ir contra tendencia

        # EMA12 debe estar claramente por encima de EMA200
        if row.ema12_ema200_ratio >= 1.003:
            score += 100
        elif row.ema12_ema200_ratio >= 1.001:
            score += 30
        else:
            score -= 100

        return score

    def calculate_ema_score_short_v2(row):
        """EMA Score para shorts, más estricto"""
        score = 0
        
        # Precio claramente por debajo de EMA12
        if row.price_ema12_ratio >= 0.9995:  # Muy cerca = peligro
            score -= 400
        elif row.price_ema12_ratio >= 0.998:
            score -= 100
        elif row.price_ema12_ratio <= 0.995:  # Zona segura
            score += 200
        
        # Contexto bajista más estricto
        if (row.price_ema200_ratio <= 0.995 and 
            row.ema12_ema200_ratio <= 0.997):
            score += 250  # Tendencia bajista clara
        elif row.price_ema200_ratio >= 1.01:
            score -= 300  # Contra tendencia = SL rápido
            
        return score

    def calculate_rsi_score_long_v2(row):
        """RSI optimizado para evitar SL inmediatos en 1min"""
        score = 0
        rsi = row.rsi
        
        # ANTI-SL INMEDIATOS: RSI muy bajo = muerte segura en 1min
        if rsi <= 35.0:
            score = -400  # Penalización brutal
        elif rsi <= 42.0:
            score = -200  # Muy peligroso
        elif rsi <= 47.0:
            score = -50   # Zona de riesgo
        elif 47.0 < rsi <= 52.0:
            score = 150   # Zona segura
        elif 52.0 < rsi <= 60.0:
            score = 250   # Zona óptima
        elif rsi > 70.0:
            score = -100  # Sobrecomprado = riesgo
        
        return score

    def calculate_rsi_score_short_v2(row):
        """RSI para shorts"""
        score = 0
        rsi = row.rsi
        
        if rsi >= 75:
            score += 250  # Sobrecomprado perfecto
        elif rsi >= 65:
            score += 150
        elif rsi >= 55:
            score += 50
        elif rsi <= 30:
            score -= 300  # Sobreventa = peligro para short
        elif rsi <= 45:
            score -= 100
            
        return score

    def calculate_atr_score_v2(row):
        """NUEVO: ATR Score - Volatilidad alta = más SL inmediatos"""
        score = 0
        
        if hasattr(row, 'atr_score') and pd.notna(row.atr_score):
            atr_percentile = row.atr_score
            
            # Volatilidad extrema = evitar
            if atr_percentile > 85:
                score -= 300  # Mercado muy volátil = SL inmediato
            elif atr_percentile > 70:
                score -= 150
            elif atr_percentile > 60:
                score -= 50
            elif atr_percentile < 30:
                score += 150  # Mercado estable = mejor
            elif atr_percentile < 50:
                score += 50
                
        return score

    def calculate_support_resistance_score_v2(row):
        """NUEVO: Soporte/Resistencia - Clave para evitar SL"""
        score = 0
        
        # Soporte fuerte = menos probabilidad de SL
        if hasattr(row, 'support_touches') and pd.notna(row.support_touches):
            if row.support_touches >= 3:
                score += 200  # Soporte muy fuerte
            elif row.support_touches >= 2:
                score += 100
            elif row.support_touches >= 1:
                score += 50
                
        # Resistencia cerca = más probabilidad de SL en longs
        if hasattr(row, 'resistance_touches') and pd.notna(row.resistance_touches):
            if target_direction == LONG and row.resistance_touches >= 3:
                score -= 150  # Resistencia fuerte arriba = peligro long
            elif target_direction == SHORT and row.resistance_touches >= 3:
                score += 100  # Resistencia fuerte = bueno para short
                
        return score

    def calculate_momentum_score_v2(row):
        """NUEVO: Momentum - Momentum débil = SL rápido"""
        score = 0
        
        if hasattr(row, 'momentum_percentile') and pd.notna(row.momentum_percentile):
            momentum = row.momentum_percentile
            
            if target_direction == LONG:
                if momentum > 75:
                    score += 200  # Momentum fuerte = good
                elif momentum > 60:
                    score += 100
                elif momentum > 40:
                    score += 25
                elif momentum < 25:
                    score -= 300  # Momentum débil = SL inmediato
                elif momentum < 40:
                    score -= 150
                    
            elif target_direction == SHORT:
                if momentum < 25:
                    score += 200  # Momentum bajista fuerte
                elif momentum < 40:
                    score += 100
                elif momentum > 75:
                    score -= 300  # Momentum alcista = SL inmediato para short
                elif momentum > 60:
                    score -= 150
                    
        return score

    def calculate_volume_confirmation_score_v2(row):
        """NUEVO: Confirmación de volumen más sofisticada"""
        score = 0
        
        # Volume ratio normal
        if hasattr(row, 'volume_ratio_20') and pd.notna(row.volume_ratio_20):
            vol_ratio = row.volume_ratio_20
            
            if target_direction == LONG:
                if vol_ratio > 3.0:  # Volumen extremo
                    score -= 100  # Puede ser reversal
                elif vol_ratio > 1.5:
                    score += 150  # Volumen bueno
                elif vol_ratio > 1.2:
                    score += 100
                elif vol_ratio < 0.7:
                    score -= 200  # Volumen muy bajo = falta convicción
                    
        # Taker buy ratio refinado
        if hasattr(row, 'taker_buy_base_ratio') and pd.notna(row.taker_buy_base_ratio):
            taker = row.taker_buy_base_ratio
            
            if target_direction == LONG:
                if taker > 1.3:
                    score += 150  # Compras agresivas
                elif taker > 1.1:
                    score += 75
                elif taker < 0.9:
                    score -= 200  # Ventas dominando = peligro long
                    
            elif target_direction == SHORT:
                if taker < 0.8:
                    score += 150  # Ventas dominando = good short
                elif taker < 0.9:
                    score += 75
                elif taker > 1.2:
                    score -= 200  # Compras dominando = peligro short
                    
        return score

    # =================================================================
    # EJECUTAR CÁLCULOS
    # =================================================================
    
    if target_direction == LONG:
        ema_val = calculate_ema_score_long_v2(row)
        rsi_val = calculate_rsi_score_long_v2(row)
    elif target_direction == SHORT:
        ema_val = calculate_ema_score_short_v2(row)
        rsi_val = calculate_rsi_score_short_v2(row)
        
    # Nuevos scores (aplican para ambas direcciones)
    atr_val = calculate_atr_score_v2(row)
    support_res_val = calculate_support_resistance_score_v2(row)
    momentum_val = calculate_momentum_score_v2(row)
    volume_conf_val = calculate_volume_confirmation_score_v2(row)
    
    # Score total
    total_score = (ema_val + rsi_val + atr_val + 
                  support_res_val + momentum_val + volume_conf_val)
    
    # Actualizar scores individuales
    current_scores.update({
        'ema_score': ema_val,
        'rsi_score': rsi_val,
        'atr_score': atr_val,
        'support_resistance_score': support_res_val,
        'momentum_score': momentum_val,
        'volume_confirmation_score': volume_conf_val
    })
    
    if logger:
        logger.debug(f"Scores - EMA:{ema_val}, RSI:{rsi_val}, ATR:{atr_val}")
        logger.debug(f"Support/Res:{support_res_val}, Momentum:{momentum_val}, Volume:{volume_conf_val}")
        logger.debug(f"Total score: {total_score}")
        
    return total_score, current_scores, target_direction


import numpy as np
def determine_trade_signal(df):
    df['target_direction'] = np.where(
        (df['bullish_signal_active'] == 1) & (df['bearish_signal_active'] == 0), 1,
        np.where(
            (df['bearish_signal_active'] == 1) & (df['bullish_signal_active'] == 0), -1,
            0 # O podrías usar alguna otra lógica aquí si quieres combinar con 'last_direction'
        )
    )
    return df

def detect_rsi_divergence(df, lookback=3, rsi_threshold=3):
    bullish_divergence = np.zeros(len(df), dtype=int)
    bearish_divergence = np.zeros(len(df), dtype=int)

    support_pivot_indices = df.index[df['support_pivot'].notnull()].tolist()
    resistance_pivot_indices = df.index[df['resistance_pivot'].notnull()].tolist()

    # Detectar bullish divergence
    for i in range(1, len(support_pivot_indices)):
        current_idx = support_pivot_indices[i]
        current_price = df.loc[current_idx, 'close']
        current_rsi = df.loc[current_idx, 'rsi']

        for j in range(max(0, i - lookback), i):
            prev_idx = support_pivot_indices[j]
            prev_price = df.loc[prev_idx, 'close']
            prev_rsi = df.loc[prev_idx, 'rsi']

            if current_price < prev_price and (current_rsi - prev_rsi) > rsi_threshold:
                bullish_divergence[current_idx] = 1
                break

    # Detectar bearish divergence
    for i in range(1, len(resistance_pivot_indices)):
        current_idx = resistance_pivot_indices[i]
        current_price = df.loc[current_idx, 'close']
        current_rsi = df.loc[current_idx, 'rsi']

        for j in range(max(0, i - lookback), i):
            prev_idx = resistance_pivot_indices[j]
            prev_price = df.loc[prev_idx, 'close']
            prev_rsi = df.loc[prev_idx, 'rsi']

            if current_price > prev_price and (prev_rsi - current_rsi) > rsi_threshold:
                bearish_divergence[current_idx] = 1
                break

    df['bullish_divergence'] = bullish_divergence
    df['bearish_divergence'] = bearish_divergence
    df["bullish_signal_active"] = expand_signal_column(df["bullish_divergence"], window=5)
    df["bearish_signal_active"] = expand_signal_column(df["bearish_divergence"], window=5)

    return df
def expand_signal_column(series, window=5):
    """Expande señales en una ventana temporal."""
    series = series.reset_index(drop=True)
    signal_active = pd.Series(0, index=series.index)
    active_until = -1
    
    for i in range(len(series)):
        if series.iloc[i] == 1:
            active_until = i + window
        if i <= active_until:
            signal_active.iloc[i] = 1
    
    return signal_active

def check_trade_entry_1min_strategy(
    i, row, previous_row,
    support_touched_index, resistance_touched_index,
    support_series, resistance_series, df,
    support_touch_count, resistance_touch_count,
    logger=None
):
    """
    Lógica de entrada para estrategia 1 minuto:
    - Rebote en resistencia/soporte (100 períodos)
    - Cruce de EMA15
    - Filtro VWAP (abajo=LONG, arriba=SHORT)
    - Ratio 1:1
    """
    
    # Inicializar valores por defecto
    should_enter = False
    entry_price = 0.0
    sl = 0.0
    tp = 0.0
    be = 0.0
    original_sl = 0.0
    can_open = False
    
    # Verificar que tenemos datos suficientes
    if i < 100:  # Necesitamos 100 períodos para resistencia/soporte
        return (should_enter, entry_price, sl, tp, be, original_sl,
                support_touched_index, resistance_touched_index,
                support_touch_count, resistance_touch_count, can_open)
    
    current_price = row.close
    resistance_level = row.resistance_400
    support_level = row.support_400
    vwap_level = row.vwap
    ema15_level = row.ema15
    
    # ============================================
    # LÓGICA LONG (precio debajo VWAP)
    # ============================================
    if row.price_below_vwap and row.crosses_above_ema:
        # Verificar rebote en SOPORTE
        tolerance = row.atr * 0.5  # Tolerancia para "tocar" soporte
        
        # Buscar si tocó soporte en las últimas 3 velas
        touched_support = False
        for lookback in range(1, 4):
            if i >= lookback:
                prev_low = df.iloc[i-lookback]['low']
                if abs(prev_low - support_level) <= tolerance:
                    touched_support = True
                    break
        
        if touched_support:
            should_enter = True
            entry_price = current_price
            sl = support_level - (row.atr * 0.5)  # SL debajo del soporte
            
            # Ratio 1:1
            risk_distance = entry_price - sl
            tp = entry_price + risk_distance  # 1:1
            
            original_sl = sl
            can_open = True
            
            if logger:
                print(f"🟢 LONG Signal at {i}: Entry={entry_price:.2f}, SL={sl:.2f}, TP={tp:.2f}")
    
    # ============================================
    # LÓGICA SHORT (precio arriba VWAP) 
    # ============================================
    elif row.price_above_vwap and row.crosses_below_ema:
        # Verificar rebote en RESISTENCIA
        tolerance = row.atr * 0.5
        
        # Buscar si tocó resistencia en las últimas 3 velas
        touched_resistance = False
        for lookback in range(1, 4):
            if i >= lookback:
                prev_high = df.iloc[i-lookback]['high']
                if abs(prev_high - resistance_level) <= tolerance:
                    touched_resistance = True
                    break
        
        if touched_resistance:
            should_enter = True
            entry_price = current_price
            sl = resistance_level + (row.atr * 0.5)  # SL arriba de resistencia
            
            # Ratio 1:1
            risk_distance = sl - entry_price
            tp = entry_price - risk_distance  # 1:1
            
            original_sl = sl
            can_open = True
            
            if logger:
                print(f"🔴 SHORT Signal at {i}: Entry={entry_price:.2f}, SL={sl:.2f}, TP={tp:.2f}")
    
    return (should_enter, entry_price, sl, tp, be, original_sl,
            support_touched_index, resistance_touched_index,
            support_touch_count, resistance_touch_count, can_open)

def first(df):
    df['ema12'] = df['close'].ewm(span=12, adjust=False).mean()
    df['price_ema15_distance'] = df['close'] - df['ema15']
    df['price_ema15_distance_pct'] = df['price_ema15_distance'] / df['ema15'] * 100

    volatility_periods = {
        'vol_5min': 5, 'vol_15min': 15, 'vol_1h': 60, 'vol_4h': 240, 'vol_1d': 1440
    }
    
    for name, period in volatility_periods.items():
        if len(df) >= period:
            returns = df['close'].pct_change(1) * 100
            df[name] = returns.rolling(period).std()

    momentum_timeframes = {
        'momentum_5min': 5,
        'momentum_15min': 15, 
        'momentum_30min': 30
    }

    # Calcular momentum para cada timeframe si no existen
    for name, period in momentum_timeframes.items():
        if name not in df.columns and len(df) >= period:
            df[name] = df['close'].pct_change(period) * 100

    available_momentums = [col for col in momentum_timeframes.keys() if col in df.columns]
    if 'vol_1h' in df.columns:
        df['vol_percentile'] = df['vol_1h'].rolling(100).rank(pct=True)
        vol_regime_conditions = [
            df['vol_percentile'] > 0.7,
            df['vol_percentile'] < 0.3
        ]
        vol_regime_choices = ['high_vol', 'low_vol']
        df['vol_regime'] = np.select(vol_regime_conditions, vol_regime_choices, default='med_vol')
    if len(available_momentums) >= 2:
        # Promedio de momentum strength across timeframes
        momentum_strengths = []
        for mom_col in available_momentums:
            strength = abs(df[mom_col]) / (df[mom_col].rolling(20).std() + 0.001)
            momentum_strengths.append(strength)
        
        df['momentum_strength_avg'] = sum(momentum_strengths) / len(momentum_strengths)
        df['momentum_percentile'] = df['momentum_strength_avg'].rolling(50).rank(pct=True)
        
        df['momentum_regime'] = np.where(
            df['momentum_percentile'] > 0.6, 'strong_momentum', 'weak_momentum'
        )
    else:
        # Fallback si no hay suficientes
        df['momentum_regime'] = 'weak_momentum'
    if 'momentum_1h' in df.columns:
        df['momentum_strength'] = abs(df['momentum_1h']) / (df['momentum_1h'].rolling(50).std() + 0.001)
        df['momentum_percentile'] = df['momentum_strength'].rolling(100).rank(pct=True)

    if 'momentum_regime' in df.columns:
        momentum_multiplier = np.where(
            df['momentum_regime'] == 'strong_momentum', 1.3, 0.7
        )
    else:
        momentum_multiplier = np.ones(len(df))   

    if 'vol_regime' in df.columns:
        vol_multiplier = np.where(
            df['vol_regime'] == 'high_vol', 0.6,
            np.where(df['vol_regime'] == 'low_vol', 1.4, 1.0)
        )
    else:
        vol_multiplier = np.ones(len(df))
    
    if 'momentum_regime' in df.columns:
        momentum_multiplier = np.where(
            df['momentum_regime'] == 'strong_momentum', 1.3, 0.7
        )
    else:
        momentum_multiplier = np.ones(len(df))


    df['price_ema12_distance'] = df['close'] - df['ema12']
    df['price_ema15_distance'] = df['close'] - df['ema15']
    
    df['price_ema12_distance_pct'] = df['price_ema12_distance'] / df['ema12'] * 100
    df['price_ema15_distance_pct'] = df['price_ema15_distance'] / df['ema15'] * 100

    # Adaptive distance (scaled by regime)
    df['price_ema12_distance_adaptive'] = df['price_ema12_distance_pct'] * vol_multiplier * momentum_multiplier
    df['price_ema15_distance_adaptive'] = df['price_ema15_distance_pct'] * vol_multiplier * momentum_multiplier     
    df['ema15_slope_1'] = df['ema15'].diff(1)  # Diferencia de 1 período
    df['ema15_slope_1_adaptive'] = df['ema15_slope_1'] * vol_multiplier
    df['hl_range_pct'] = (df['high'] - df['low']) / df['close'] * 100
    df['spread_percentile'] = df['hl_range_pct'].rolling(100).rank(pct=True)

    if 'close_time' in df.columns:
        try:
            if df['close_time'].dtype in ['int64', 'float64']:
                if df['close_time'].max() > 1e10:
                    df['close_time'] = pd.to_datetime(df['close_time'], unit='ms')
                else:
                    df['close_time'] = pd.to_datetime(df['close_time'], unit='s')
            
            df['hour'] = df['close_time'].dt.hour
            df['dayofweek'] = df['close_time'].dt.dayofweek
            df['month'] = df['close_time'].dt.month
        except:
            df['hour'] = 12
            df['dayofweek'] = 1
            df['month'] = 1

    df['ema12_ema15_spread'] = df['ema12'] - df['ema15']

    df['ema_acceleration'] = df['ema12_ema15_spread'].diff(3)
    df['ema_velocity'] = df['ema12_ema15_spread'].diff(1)
    df['ema_convergence_trend'] = np.sign(df['ema_acceleration'])

    return df

def master_indicators(chunk):
    """
    FUNCIÓN MASTER: Crear todas las 102 features necesarias para el modelo v1.0
    """
    
    print(f"🚀 CREANDO TODAS LAS FEATURES PARA MODELO V1.0...")
    
        
    if 'typical_price' not in chunk.columns:
        chunk['typical_price'] = (chunk['high'] + chunk['low'] + chunk['close']) / 3
    
    if 'pv' not in chunk.columns:
        chunk['pv'] = chunk['typical_price'] * chunk['volume']
    
    # VWAP
    if 'vwap' not in chunk.columns:
        chunk['volume_price'] = chunk['typical_price'] * chunk['volume']
        chunk['vwap'] = chunk['volume_price'].rolling(100).sum() / chunk['volume'].rolling(100).sum()
    
    # ATR
    if 'atr' not in chunk.columns:
        chunk['high_low'] = chunk['high'] - chunk['low']
        chunk['high_close'] = abs(chunk['high'] - chunk['close'].shift(1))
        chunk['low_close'] = abs(chunk['low'] - chunk['close'].shift(1))
        chunk['tr'] = chunk[['high_low', 'high_close', 'low_close']].max(axis=1)
        chunk['atr'] = chunk['tr'].rolling(14).mean()
    
    # ==========================================
    # 2. EMAs (AMBAS: EMA12 Y EMA15)
    # ==========================================
    
    if 'ema12' not in chunk.columns:
        chunk['ema12'] = chunk['close'].ewm(span=12).mean()
    if 'ema15' not in chunk.columns:
        chunk['ema15'] = chunk['close'].ewm(span=15).mean()
    if 'ema200' not in chunk.columns:
        chunk['ema200'] = chunk['close'].ewm(span=200).mean()
    
    # Ratios
    chunk['price_ema12_ratio'] = chunk['close'] / chunk['ema12']
    chunk['price_ema200_ratio'] = chunk['close'] / chunk['ema200']
    chunk['ema12_ema200_ratio'] = chunk['ema12'] / chunk['ema200']
    
    # ==========================================
    # 3. INTERACCIONES EMA12 vs EMA15
    # ==========================================
    
    chunk['ema12_ema15_spread'] = chunk['ema12'] - chunk['ema15']
    chunk['ema12_ema15_ratio'] = chunk['ema12'] / (chunk['ema15'] + 0.0001)
    chunk['ema12_ema15_spread_pct'] = chunk['ema12_ema15_spread'] / chunk['ema15'] * 100
    chunk['ema_acceleration'] = chunk['ema12_ema15_spread'].diff(3)
    chunk['ema_velocity'] = chunk['ema12_ema15_spread'].diff(1)
    chunk['ema_momentum'] = chunk['ema12_ema15_spread'].rolling(5).mean()

    ema_spread_direction = np.sign(chunk['ema12_ema15_spread'])
    ema_spread_prev = np.sign(chunk['ema12_ema15_spread'].shift(5))
    chunk['ema_divergence'] = (ema_spread_direction != ema_spread_prev).astype(int)


    chunk['ema_convergence_strength'] = abs(chunk['ema12_ema15_spread']) / chunk['ema15'] * 100
    chunk['ema_convergence_trend'] = np.sign(chunk['ema_acceleration'])
    # Crossovers
    chunk['ema12_above_ema15'] = (chunk['ema12'] > chunk['ema15']).astype(int)
    crossover_diff = chunk['ema12_above_ema15'].diff().abs()
    chunk['ema12_ema15_crossover'] = crossover_diff.fillna(0).astype(int)
    
    # ==========================================
    # 4. EMA DERIVATIVES
    # ==========================================
    
    for period in [1, 3, 5, 10]:
        chunk[f'ema12_slope_{period}'] = chunk['ema12'].diff(period)
        chunk[f'ema15_slope_{period}'] = chunk['ema15'].diff(period)
    
    chunk['ema12_acceleration'] = chunk['ema12_slope_3'].diff(2)
    chunk['ema15_acceleration'] = chunk['ema15_slope_3'].diff(2)
    
    # ==========================================
    # 5. DISTANCE TO EMAs
    # ==========================================
    
    chunk['price_ema12_distance'] = chunk['close'] - chunk['ema12']
    chunk['price_ema15_distance'] = chunk['close'] - chunk['ema15']
    chunk['price_ema12_distance_pct'] = chunk['price_ema12_distance'] / chunk['ema12'] * 100
    chunk['price_ema15_distance_pct'] = chunk['price_ema15_distance'] / chunk['ema15'] * 100
    
    # Distance to VWAP
    chunk['distance_to_vwap'] = chunk['close'] - chunk['vwap']
    chunk['distance_to_vwap_pct'] = chunk['distance_to_vwap'] / chunk['vwap'] * 100
    
    # ==========================================
    # 6. MOMENTUM MULTI-TIMEFRAME
    # ==========================================
    
    momentum_periods = {
        'momentum_5min': 5, 'momentum_15min': 15, 'momentum_30min': 30,
        'momentum_1h': 60, 'momentum_2h': 120, 'momentum_4h': 240, 'momentum_1d': 1440
    }
    
    for name, period in momentum_periods.items():
        if len(chunk) >= period:
            chunk[name] = chunk['close'].pct_change(period) * 100
    
    # ==========================================
    # 7. VOLATILITY
    # ==========================================
    
    volatility_periods = {
        'vol_5min': 5, 'vol_15min': 15, 'vol_1h': 60, 'vol_4h': 240, 'vol_1d': 1440
    }
    
    for name, period in volatility_periods.items():
        if len(chunk) >= period:
            returns = chunk['close'].pct_change(1) * 100
            chunk[name] = returns.rolling(period).std()
    
    # ==========================================
    # 8. RSI
    # ==========================================
    
    if 'rsi' not in chunk.columns:
        period = 14
        delta = chunk['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        chunk['rsi'] = 100 - (100 / (1 + rs))
    
    # ==========================================
    # 9. VOLUME FEATURES
    # ==========================================
    
    chunk['avg_buy'] = chunk['taker_buy_base'] / chunk['trades']
    chunk['taker_buy_base_ratio'] = chunk['taker_buy_base'] / chunk['volume']
    chunk['volume_avg_20'] = chunk['volume'].rolling(20).mean()
    chunk['volume_ratio_20'] = chunk['volume'] / chunk['volume_avg_20']
    
    # ==========================================
    # 10. RÉGIMEN DETECTION
    # ==========================================
    
    # Volatility regime
    if 'vol_1h' in chunk.columns:
        chunk['vol_percentile'] = chunk['vol_1h'].rolling(100).rank(pct=True)
        vol_regime_conditions = [
            chunk['vol_percentile'] > 0.7,
            chunk['vol_percentile'] < 0.3
        ]
        vol_regime_choices = ['high_vol', 'low_vol']
        chunk['vol_regime'] = np.select(vol_regime_conditions, vol_regime_choices, default='med_vol')
    
    # Momentum regime
    if 'momentum_1h' in chunk.columns:
        chunk['momentum_strength'] = abs(chunk['momentum_1h']) / (chunk['momentum_1h'].rolling(50).std() + 0.001)
        chunk['momentum_percentile'] = chunk['momentum_strength'].rolling(100).rank(pct=True)

    momentum_timeframes = {
        'momentum_5min': 5,
        'momentum_15min': 15, 
        'momentum_30min': 30
    }

    # Calcular momentum para cada timeframe si no existen
    for name, period in momentum_timeframes.items():
        if name not in chunk.columns and len(chunk) >= period:
            chunk[name] = chunk['close'].pct_change(period) * 100

    # Usar consenso de los 3 timeframes para régimen
    available_momentums = [col for col in momentum_timeframes.keys() if col in chunk.columns]

    if len(available_momentums) >= 2:
        # Promedio de momentum strength across timeframes
        momentum_strengths = []
        for mom_col in available_momentums:
            strength = abs(chunk[mom_col]) / (chunk[mom_col].rolling(20).std() + 0.001)
            momentum_strengths.append(strength)
        
        chunk['momentum_strength_avg'] = sum(momentum_strengths) / len(momentum_strengths)
        chunk['momentum_percentile'] = chunk['momentum_strength_avg'].rolling(50).rank(pct=True)
        
        chunk['momentum_regime'] = np.where(
            chunk['momentum_percentile'] > 0.6, 'strong_momentum', 'weak_momentum'
        )
    else:
        # Fallback si no hay suficientes
        chunk['momentum_regime'] = 'weak_momentum'
    
    # ==========================================
    # 11. ADAPTIVE FEATURES
    # ==========================================
    
    # Multipliers
    if 'vol_regime' in chunk.columns:
        vol_multiplier = np.where(
            chunk['vol_regime'] == 'high_vol', 0.6,
            np.where(chunk['vol_regime'] == 'low_vol', 1.4, 1.0)
        )
    else:
        vol_multiplier = np.ones(len(chunk))
    
    if 'momentum_regime' in chunk.columns:
        momentum_multiplier = np.where(
            chunk['momentum_regime'] == 'strong_momentum', 1.3, 0.7
        )
    else:
        momentum_multiplier = np.ones(len(chunk))
    
    # Adaptive EMA slopes
    for period in [1, 3, 5, 10]:
        if f'ema12_slope_{period}' in chunk.columns:
            chunk[f'ema12_slope_{period}_adaptive'] = chunk[f'ema12_slope_{period}'] * vol_multiplier
        if f'ema15_slope_{period}' in chunk.columns:
            chunk[f'ema15_slope_{period}_adaptive'] = chunk[f'ema15_slope_{period}'] * vol_multiplier
    
    # Adaptive RSI
    chunk['rsi_adaptive'] = chunk['rsi'] * vol_multiplier * momentum_multiplier


    chunk['signal_strength_low_vol'] = np.where(
        chunk['vol_regime'] == 'low_vol', 
        abs(chunk['ema12_ema15_spread_pct']) * 2,  # Amplificar en low vol
        0
    )
    
    chunk['signal_strength_high_vol'] = np.where(
        chunk['vol_regime'] == 'high_vol',
        abs(chunk['ema_momentum']) * 0.5,  # Ser más conservador
        0
    )
    
    chunk['momentum_confirmation'] = np.where(
        chunk['momentum_regime'] == 'strong_momentum',
        np.sign(chunk['momentum_1h']) * np.sign(chunk['ema12_ema15_spread']),  # Alignment
        0
    )
    # ==========================================
    # 12. COMBO FEATURES
    # ==========================================
    
    # Combo score
    combo_components = []
    
    if 'rsi' in chunk.columns:
        rsi_component = (chunk['rsi'] - 50) / 50
        combo_components.append(rsi_component)
    
    if 'momentum_1h' in chunk.columns:
        momentum_component = chunk['momentum_1h'] / 2
        combo_components.append(momentum_component)
    
    if 'distance_to_vwap_pct' in chunk.columns:
        vwap_component = chunk['distance_to_vwap_pct'] / 5
        combo_components.append(vwap_component)
    
    if 'ema15_slope_5' in chunk.columns:
        ema15_component = chunk['ema15_slope_5'] * 50
        combo_components.append(ema15_component)
    
    if 'ema12_ema15_spread' in chunk.columns:
        ema_interaction = chunk['ema12_ema15_spread'] * 1000
        combo_components.append(ema_interaction)
    
    if combo_components:
        chunk['combo_score'] = sum(combo_components) / len(combo_components)
        chunk['combo_score_adaptive'] = chunk['combo_score'] * vol_multiplier * momentum_multiplier
    
    # Momentum consensus
    momentum_timeframes = ['momentum_5min', 'momentum_15min', 'momentum_1h', 'momentum_4h']
    available_momentum = [col for col in momentum_timeframes if col in chunk.columns]
    
    if len(available_momentum) >= 2:
        momentum_values = chunk[available_momentum].fillna(0)
        chunk['momentum_consensus'] = momentum_values.mean(axis=1)
        chunk['momentum_alignment'] = np.sign(momentum_values).sum(axis=1)
        chunk['momentum_consensus_adaptive'] = chunk['momentum_consensus'] * momentum_multiplier
    
    # ==========================================
    # 13. STATISTICAL FEATURES
    # ==========================================
    
    # Various rolling statistics
    chunk['hl_range_pct'] = (chunk['high'] - chunk['low']) / chunk['close'] * 100
    chunk['spread_percentile'] = chunk['hl_range_pct'].rolling(100).rank(pct=True)
    # Cumulative features si no existen
    if 'vol_cumsum_daily' not in chunk.columns:
        chunk['vol_cumsum_daily'] = chunk['volume'].rolling(1440).sum()
    if 'pv_cumsum_daily' not in chunk.columns:
        chunk['pv_cumsum_daily'] = chunk['pv'].rolling(1440).sum()

    base_threshold = 0.5
    
    chunk['dynamic_threshold_conservative'] = base_threshold + 0.1 * (vol_multiplier < 1).astype(int)
    chunk['dynamic_threshold_aggressive'] = base_threshold - 0.1 * (vol_multiplier > 1).astype(int)
    


    chunk['price_ema12_distance'] = chunk['close'] - chunk['ema12']
    chunk['price_ema15_distance'] = chunk['close'] - chunk['ema15']
    
    chunk['price_ema12_distance_pct'] = chunk['price_ema12_distance'] / chunk['ema12'] * 100
    chunk['price_ema15_distance_pct'] = chunk['price_ema15_distance'] / chunk['ema15'] * 100
    
    # Adaptive distance (scaled by regime)
    chunk['price_ema12_distance_adaptive'] = chunk['price_ema12_distance_pct'] * vol_multiplier * momentum_multiplier
    chunk['price_ema15_distance_adaptive'] = chunk['price_ema15_distance_pct'] * vol_multiplier * momentum_multiplier
    # ==========================================
    # 14. TIME FEATURES
    # ==========================================
    
    if 'close_time' in chunk.columns:
        try:
            if chunk['close_time'].dtype in ['int64', 'float64']:
                if chunk['close_time'].max() > 1e10:
                    chunk['close_time'] = pd.to_datetime(chunk['close_time'], unit='ms')
                else:
                    chunk['close_time'] = pd.to_datetime(chunk['close_time'], unit='s')
            
            chunk['hour'] = chunk['close_time'].dt.hour
            chunk['dayofweek'] = chunk['close_time'].dt.dayofweek
            chunk['month'] = chunk['close_time'].dt.month
        except:
            chunk['hour'] = 12
            chunk['dayofweek'] = 1
            chunk['month'] = 1

    numeric_cols = chunk.select_dtypes(include=[np.number]).columns
    chunk[numeric_cols] = chunk[numeric_cols].replace([np.inf, -np.inf], 0)
    chunk[numeric_cols] = chunk[numeric_cols].fillna(0)

    regime_confidence = np.where(
        (chunk['vol_regime'] == 'low_vol') & (chunk['momentum_regime'] == 'strong_momentum'), 1.2,  # Ideal conditions
        np.where(
            (chunk['vol_regime'] == 'high_vol') & (chunk['momentum_regime'] == 'weak_momentum'), 0.6,  # Poor conditions
            1.0  # Normal conditions
        )
    )
    
    chunk['regime_confidence'] = regime_confidence

    return chunk