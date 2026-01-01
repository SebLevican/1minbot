import pandas as pd
import numpy as np
from typing import Dict, List, Callable, Set
import warnings
warnings.filterwarnings('ignore')


def calculate_with_backfill(df, column_name, calculation_func, window=3):
    """
    Calcula un indicador solo para filas con NaN, usando datos históricos
    
    Args:
        df: DataFrame
        column_name: Nombre de la columna a calcular
        calculation_func: Función que recibe un DataFrame y devuelve valores
        window: Tamaño de ventana necesaria para el cálculo
    """
    if column_name not in df.columns:
        df[column_name] = np.nan
    
    # Identificar filas con NaN
    nan_indices = df[df[column_name].isna()].index
    
    if len(nan_indices) == 0:
        return df
    
    print(f"🔧 Backfilling {column_name} para {len(nan_indices)} filas...")
    
    for idx in nan_indices:
        # Determinar cuántas filas hacia atrás necesitamos
        start_idx = max(0, idx - window + 1)
        
        # Extraer ventana de datos
        window_df = df.loc[start_idx:idx].copy()
        
        try:
            # Calcular usando la función proporcionada
            value = calculation_func(window_df)
            df.at[idx, column_name] = value
        except Exception as e:
            # Si falla, usar el último valor válido o 0
            prev_valid = df[column_name].iloc[:idx].last_valid_index()
            if prev_valid is not None:
                df.at[idx, column_name] = df.at[prev_valid, column_name]
            else:
                df.at[idx, column_name] = 0
    
    return df

class SmartIndicatorPool:
    """
    Sistema inteligente de indicadores que calcula solo lo necesario
    basado en dependencias automáticas
    """
    
    def __init__(self):
        self.indicators = {}  # Registry de funciones
        self.dependencies = {}  # Mapa de dependencias
        self.calculated = set()  # Indicadores ya calculados
        self.df = None
        
    def register(self, name: str, dependencies: List[str] = None):
        """
        Decorator para registrar indicadores con sus dependencias
        """
        def decorator(func: Callable):
            self.indicators[name] = func
            self.dependencies[name] = dependencies or []
            return func
        return decorator
    
    def calculate_needed(self, df: pd.DataFrame, required_indicators: List[str]) -> pd.DataFrame:
        """
        Calcula solo los indicadores necesarios y sus dependencias
        """
        self.df = df.copy()
        self.calculated = set()
        
        print(f"🎯 Calculando indicadores necesarios...")
        print(f"📝 Requeridos: {required_indicators}")
        
        # Calcular cada indicador requerido (y sus dependencias)
        for indicator in required_indicators:
            self._calculate_with_dependencies(indicator)
        
        print(f"✅ Calculados: {sorted(self.calculated)}")
        return self.df
    
    # indicator_pool.py - agrega al inicio del archivo


    
    def _calculate_with_dependencies(self, indicator_name: str):
        """
        Calcula un indicador y todas sus dependencias recursivamente
        """
        # Si ya está calculado, skip
        if indicator_name in self.calculated:
            return
        
        # Si no existe el indicador, skip con warning
        if indicator_name not in self.indicators:
            print(f"⚠️ Indicador '{indicator_name}' no encontrado en el pool")
            return
        
        # Calcular dependencias primero
        deps = self.dependencies.get(indicator_name, [])
        for dep in deps:
            self._calculate_with_dependencies(dep)
        
        # Calcular el indicador actual
        print(f"🔧 Calculando: {indicator_name}")
        try:
            self.indicators[indicator_name](self.df)
            self.calculated.add(indicator_name)
        except Exception as e:
            print(f"❌ Error calculando {indicator_name}: {e}")
    
    def get_available_indicators(self) -> List[str]:
        """Retorna lista de indicadores disponibles"""
        return sorted(self.indicators.keys())
    
    def get_dependencies(self, indicator_name: str) -> List[str]:
        """Retorna dependencias de un indicador"""
        return self.dependencies.get(indicator_name, [])

# Crear instancia global del pool
indicator_pool = SmartIndicatorPool()

# =====================================================
# REGISTRAR INDICADORES CON DEPENDENCIAS
# =====================================================

import numpy as np
import pandas as pd

# Assuming indicator_pool is imported or defined elsewhere
# from your_module import indicator_pool

# ==========================================
# 1. BASIC PRICE AND VOLUME FEATURES
# ==========================================

@indicator_pool.register('typical_price')
def calculate_typical_price(df):
    """Typical price (HLC/3)"""
    if 'typical_price' not in df.columns:
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3

@indicator_pool.register('pv', dependencies=['typical_price'])
def calculate_pv(df):
    """Price * Volume"""
    if 'pv' not in df.columns:
        df['pv'] = df['typical_price'] * df['volume']

@indicator_pool.register('volume_price', dependencies=['typical_price'])
def calculate_volume_price(df):
    """Volume weighted by price"""
    if 'volume_price' not in df.columns:
        df['volume_price'] = df['typical_price'] * df['volume']

@indicator_pool.register('vwap', dependencies=['volume_price'])
def calculate_vwap(df):
    """Volume Weighted Average Price"""
    if 'vwap' not in df.columns:
        df['vwap'] = df['volume_price'].rolling(100).sum() / df['volume'].rolling(100).sum()

@indicator_pool.register('distance_to_vwap', dependencies=['vwap'])
def calculate_distance_to_vwap(df):
    """Distance to VWAP"""
    if 'distance_to_vwap' not in df.columns:
        df['distance_to_vwap'] = df['close'] - df['vwap']

@indicator_pool.register('distance_to_vwap_pct', dependencies=['distance_to_vwap','vwap'])
def calculate_distance_to_vwap_pct(df):
    """Distance to VWAP in percentage"""
    if 'distance_to_vwap_pct' not in df.columns:
        df['distance_to_vwap_pct'] = df['distance_to_vwap'] / df['vwap'] * 100

# ==========================================
# 2. ATR (AVERAGE TRUE RANGE)
# ==========================================

@indicator_pool.register('atr')
def calculate_atr(df, period=14):
    """Average True Range"""
    if 'atr' not in df.columns:
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        
        true_range = np.maximum(high_low, np.maximum(high_close, low_close))
        df['atr'] = true_range.rolling(window=period).mean()

# ==========================================
# 3. EMAs (12, 15, 50, 100, 200)
# ==========================================

@indicator_pool.register('ema12')
def calculate_ema12(df):
    """EMA de 12 períodos"""
    if 'ema12' not in df.columns:
        df['ema12'] = df['close'].ewm(span=12).mean()

@indicator_pool.register('ema15')
def calculate_ema15(df):
    """EMA de 15 períodos"""
    if 'ema15' not in df.columns:
        df['ema15'] = df['close'].ewm(span=15).mean()

@indicator_pool.register('ema50')
def calculate_ema50(df):
    """EMA de 50 períodos"""
    if 'ema50' not in df.columns:
        df['ema50'] = df['close'].ewm(span=50).mean()

@indicator_pool.register('ema100')
def calculate_ema100(df):
    """EMA de 100 períodos"""
    if 'ema100' not in df.columns:
        df['ema100'] = df['close'].ewm(span=100).mean()

@indicator_pool.register('ema200')
def calculate_ema200(df):
    """EMA de 200 períodos"""
    if 'ema200' not in df.columns:
        df['ema200'] = df['close'].ewm(span=200).mean()

# ==========================================
# 4. EMA RATIOS
# ==========================================

@indicator_pool.register('price_ema12_ratio', dependencies=['ema12'])
def calculate_price_ema12_ratio(df):
    """Price to EMA12 ratio"""
    if 'price_ema12_ratio' not in df.columns:
        df['price_ema12_ratio'] = df['close'] / df['ema12']

@indicator_pool.register('price_ema200_ratio', dependencies=['ema200'])
def calculate_price_ema200_ratio(df):
    """Price to EMA200 ratio"""
    if 'price_ema200_ratio' not in df.columns:
        df['price_ema200_ratio'] = df['close'] / df['ema200']

@indicator_pool.register('ema12_ema200_ratio', dependencies=['ema12', 'ema200'])
def calculate_ema12_ema200_ratio(df):
    """EMA12 to EMA200 ratio"""
    if 'ema12_ema200_ratio' not in df.columns:
        df['ema12_ema200_ratio'] = df['ema12'] / df['ema200']

# ==========================================
# 5. EMA12 vs EMA15 INTERACTIONS
# ==========================================

@indicator_pool.register('ema12_ema15_spread', dependencies=['ema12', 'ema15'])
def calculate_ema12_ema15_spread(df):
    """Spread between EMA12 and EMA15"""
    if 'ema12_ema15_spread' not in df.columns:
        df['ema12_ema15_spread'] = df['ema12'] - df['ema15']

@indicator_pool.register('ema12_ema15_ratio', dependencies=['ema12', 'ema15'])
def calculate_ema12_ema15_ratio(df):
    """Ratio between EMA12 and EMA15"""
    if 'ema12_ema15_ratio' not in df.columns:
        df['ema12_ema15_ratio'] = df['ema12'] / (df['ema15'] + 0.0001)

@indicator_pool.register('ema12_ema15_spread_pct', dependencies=['ema12_ema15_spread', 'ema15'])
def calculate_ema12_ema15_spread_pct(df):
    """EMA12-EMA15 spread as percentage of EMA15"""
    if 'ema12_ema15_spread_pct' not in df.columns:
        df['ema12_ema15_spread_pct'] = df['ema12_ema15_spread'] / df['ema15'] * 100

@indicator_pool.register('ema_acceleration', dependencies=['ema12_ema15_spread'])
def calculate_ema_acceleration(df):
    """EMA acceleration (change in spread over 3 periods)"""
    if 'ema_acceleration' not in df.columns:
        df['ema_acceleration'] = df['ema12_ema15_spread'].diff(3)

@indicator_pool.register('ema_velocity', dependencies=['ema12_ema15_spread'])
def calculate_ema_velocity(df):
    """EMA velocity (change in spread over 1 period)"""
    if 'ema_velocity' not in df.columns:
        df['ema_velocity'] = df['ema12_ema15_spread'].diff(1)

@indicator_pool.register('ema_momentum', dependencies=['ema12_ema15_spread'])
def calculate_ema_momentum(df):
    """EMA momentum (5-period rolling mean of spread)"""
    if 'ema_momentum' not in df.columns:
        df['ema_momentum'] = df['ema12_ema15_spread'].rolling(5).mean()

@indicator_pool.register('ema_divergence', dependencies=['ema12_ema15_spread'])
def calculate_ema_divergence(df):
    """EMA divergence detection"""
    if 'ema_divergence' not in df.columns:
        ema_spread_direction = np.sign(df['ema12_ema15_spread'])
        ema_spread_prev = np.sign(df['ema12_ema15_spread'].shift(5))
        df['ema_divergence'] = (ema_spread_direction != ema_spread_prev).astype(int)

@indicator_pool.register('ema_convergence_strength', dependencies=['ema12_ema15_spread', 'ema15'])
def calculate_ema_convergence_strength(df):
    """EMA convergence strength"""
    if 'ema_convergence_strength' not in df.columns:
        df['ema_convergence_strength'] = abs(df['ema12_ema15_spread']) / df['ema15'] * 100

@indicator_pool.register('ema_convergence_trend', dependencies=['ema_acceleration'])
def calculate_ema_convergence_trend(df):
    """EMA convergence trend direction"""
    if 'ema_convergence_trend' not in df.columns:
        df['ema_convergence_trend'] = np.sign(df['ema_acceleration'])

@indicator_pool.register('ema12_above_ema15', dependencies=['ema12', 'ema15'])
def calculate_ema12_above_ema15(df):
    """Binary indicator: EMA12 above EMA15"""
    if 'ema12_above_ema15' not in df.columns:
        df['ema12_above_ema15'] = (df['ema12'] > df['ema15']).astype(int)

@indicator_pool.register('ema12_ema15_crossover', dependencies=['ema12_above_ema15'])
def calculate_ema12_ema15_crossover(df):
    """EMA12-EMA15 crossover detection"""
    if 'ema12_ema15_crossover' not in df.columns:
        crossover_diff = df['ema12_above_ema15'].diff().abs()
        df['ema12_ema15_crossover'] = crossover_diff.fillna(0).astype(int)

# ==========================================
# 6. EMA SLOPES (Multiple periods)
# ==========================================

@indicator_pool.register('ema12_slope_1', dependencies=['ema12'])
def calculate_ema12_slope_1(df):
    """EMA12 slope over 1 period"""
    if 'ema12_slope_1' not in df.columns:
        df['ema12_slope_1'] = df['ema12'].diff(1)

@indicator_pool.register('ema12_slope_3', dependencies=['ema12'])
def calculate_ema12_slope_3(df):
    """EMA12 slope over 3 periods"""
    if 'ema12_slope_3' not in df.columns:
        df['ema12_slope_3'] = df['ema12'].diff(3)

@indicator_pool.register('ema12_slope_5', dependencies=['ema12'])
def calculate_ema12_slope_5(df):
    """EMA12 slope over 5 periods"""
    if 'ema12_slope_5' not in df.columns:
        df['ema12_slope_5'] = df['ema12'].diff(5)

@indicator_pool.register('ema12_slope_10', dependencies=['ema12'])
def calculate_ema12_slope_10(df):
    """EMA12 slope over 10 periods"""
    if 'ema12_slope_10' not in df.columns:
        df['ema12_slope_10'] = df['ema12'].diff(10)

@indicator_pool.register('ema15_slope', dependencies=['ema15'])
def calculate_ema15_slope(df):
    """EMA15 slope over 1 period"""
    if 'ema15_slope' not in df.columns:
        df['ema15_slope'] = df['ema15'].pct_change(5) * 100

@indicator_pool.register('ema15_slope_1', dependencies=['ema15'])
def calculate_ema15_slope_1(df):
    """EMA15 slope over 1 period"""
    if 'ema15_slope_1' not in df.columns:
        df['ema15_slope_1'] = df['ema15'].diff(1)

@indicator_pool.register('ema15_slope_3', dependencies=['ema15'])
def calculate_ema15_slope_3(df):
    """EMA15 slope over 3 periods"""
    if 'ema15_slope_3' not in df.columns:
        df['ema15_slope_3'] = df['ema15'].diff(3)

@indicator_pool.register('ema15_slope_5', dependencies=['ema15'])
def calculate_ema15_slope_5(df):
    """EMA15 slope over 5 periods"""
    if 'ema15_slope_5' not in df.columns:
        df['ema15_slope_5'] = df['ema15'].pct_change(5) * 100

@indicator_pool.register('ema15_slope_10', dependencies=['ema15'])
def calculate_ema15_slope_10(df):
    """EMA15 slope over 10 periods"""
    if 'ema15_slope_10' not in df.columns:
        df['ema15_slope_10'] = df['ema15'].diff(10)

@indicator_pool.register('ema100_slope_10', dependencies=['ema100'])
def calculate_ema100_slope_10(df):
    """EMA100 slope over 10 periods"""
    if 'ema100_slope_10' not in df.columns:
        df['ema100_slope_10'] = df['ema100'].pct_change(10) * 100

@indicator_pool.register('ema12_acceleration', dependencies=['ema12_slope_3'])
def calculate_ema12_acceleration(df):
    """EMA12 acceleration"""
    if 'ema12_acceleration' not in df.columns:
        df['ema12_acceleration'] = df['ema12_slope_3'].diff(2)

@indicator_pool.register('ema15_acceleration', dependencies=['ema15_slope_3'])
def calculate_ema15_acceleration(df):
    """EMA15 acceleration"""
    if 'ema15_acceleration' not in df.columns:
        df['ema15_acceleration'] = df['ema15_slope_3'].diff(2)

# ==========================================
# 7. PRICE DISTANCES TO EMAs
# ==========================================



@indicator_pool.register('price_ema15_distance', dependencies=['ema15'])
def calculate_price_ema15_distance(df):
    """Distance from price to EMA15"""
    if 'price_ema15_distance' not in df.columns:
        df['price_ema15_distance'] = df['close'] - df['ema15']

@indicator_pool.register('price_ema12_distance_pct', dependencies=['price_ema12_distance', 'ema12'])
def calculate_price_ema12_distance_pct(df):
    """Distance from price to EMA12 as percentage"""
    if 'price_ema12_distance_pct' not in df.columns:
        df['price_ema12_distance_pct'] = df['price_ema12_distance'] / df['ema12'] * 100

@indicator_pool.register('price_ema15_distance_pct', dependencies=['price_ema15_distance', 'ema15'])
def calculate_price_ema15_distance_pct(df):
    """Distance from price to EMA15 as percentage"""
    if 'price_ema15_distance_pct' not in df.columns:
        df['price_ema15_distance_pct'] = df['price_ema15_distance'] / df['ema15'] * 100

# ==========================================
# 8. MOMENTUM (Multiple timeframes)
# ==========================================

@indicator_pool.register('momentum_5min')
def calculate_momentum_5min(df):
    """Momentum over 5 minutes"""
    if 'momentum_5min' not in df.columns and len(df) >= 5:
        df['momentum_5min'] = df['close'].pct_change(5) * 100

@indicator_pool.register('momentum_15min')
def calculate_momentum_15min(df):
    """Momentum over 15 minutes"""
    if 'momentum_15min' not in df.columns and len(df) >= 15:
        df['momentum_15min'] = df['close'].pct_change(15) * 100

@indicator_pool.register('momentum_30min')
def calculate_momentum_30min(df):
    """Momentum over 30 minutes"""
    if 'momentum_30min' not in df.columns and len(df) >= 30:
        df['momentum_30min'] = df['close'].pct_change(30) * 100

@indicator_pool.register('momentum_3')
def calculate_momentum_3min(df):
    """Momentum over 30 minutes"""
    if 'momentum_3' not in df.columns and len(df) >= 3:
        df['momentum_3'] = df['close'].pct_change(3) * 100

@indicator_pool.register('momentum_1h')
def calculate_momentum_1h(df):
    """Momentum over 1 hour (60 periods)"""
    if 'momentum_1h' not in df.columns and len(df) >= 60:
        df['momentum_1h'] = df['close'].pct_change(60) * 100

@indicator_pool.register('momentum_2h')
def calculate_momentum_2h(df):
    """Momentum over 2 hours (120 periods)"""
    if 'momentum_2h' not in df.columns and len(df) >= 120:
        df['momentum_2h'] = df['close'].pct_change(120) * 100

@indicator_pool.register('momentum_4h')
def calculate_momentum_4h(df):
    """Momentum over 4 hours (240 periods)"""
    if 'momentum_4h' not in df.columns and len(df) >= 240:
        df['momentum_4h'] = df['close'].pct_change(240) * 100

@indicator_pool.register('momentum_1d')
def calculate_momentum_1d(df):
    """Momentum over 1 day (1440 periods)"""
    if 'momentum_1d' not in df.columns and len(df) >= 1440:
        df['momentum_1d'] = df['close'].pct_change(1440) * 100

# ==========================================
# 9. VOLATILITY (Multiple timeframes)
# ==========================================

@indicator_pool.register('vol_5min')
def calculate_vol_5min(df):
    """Volatility over 5 minutes"""
    if 'vol_5min' not in df.columns and len(df) >= 5:
        returns = df['close'].pct_change(1) * 100
        df['vol_5min'] = returns.rolling(5).std()

@indicator_pool.register('volatility_10min')
def calculate_vol_10min(df):
    """Volatility over 5 minutes"""
    if 'volatility_10min' not in df.columns and len(df) >= 5:
        returns = df['close'].pct_change()
        df['volatility_10min'] = returns.rolling(10).std() * 100

@indicator_pool.register('vol_15min')
def calculate_vol_15min(df):
    """Volatility over 15 minutes"""
    if 'vol_15min' not in df.columns and len(df) >= 15:
        returns = df['close'].pct_change(1) * 100
        df['vol_15min'] = returns.rolling(15).std()

@indicator_pool.register('vol_1h')
def calculate_vol_1h(df):
    """Volatility over 1 hour"""
    if 'vol_1h' not in df.columns and len(df) >= 60:
        returns = df['close'].pct_change(1) * 100
        df['vol_1h'] = returns.rolling(60).std()

@indicator_pool.register('vol_4h')
def calculate_vol_4h(df):
    """Volatility over 4 hours"""
    if 'vol_4h' not in df.columns and len(df) >= 240:
        returns = df['close'].pct_change(1) * 100
        df['vol_4h'] = returns.rolling(240).std()

@indicator_pool.register('vol_1d')
def calculate_vol_1d(df):
    """Volatility over 1 day"""
    if 'vol_1d' not in df.columns and len(df) >= 1440:
        returns = df['close'].pct_change(1) * 100
        df['vol_1d'] = returns.rolling(1440).std()

@indicator_pool.register('realized_vol_15m')
def calculate_realized_vol_15m(df):
    """Realized volatility over 15 minutes (annualized)"""
    if 'realized_vol_15m' not in df.columns:
        returns = df['close'].pct_change()
        df['realized_vol_15m'] = returns.rolling(15).std() * np.sqrt(288)

@indicator_pool.register('realized_vol_15')
def calculate_realized_vol_15(df):
    """Volatility over 15 minutes"""
    if 'realized_vol_15' not in df.columns and len(df) >= 15:
        returns = df['close'].pct_change()
        df['realized_vol_15'] = returns.rolling(15).std() * np.sqrt(288)

# ==========================================
# 10. RSI
# ==========================================

@indicator_pool.register('rsi')
def calculate_rsi(df, period=14):
    """RSI standard"""
    if 'rsi' not in df.columns:
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))

# ==========================================
# 11. VOLUME FEATURES
# ==========================================

@indicator_pool.register('taker_buy_base_ratio')
def calculate_taker_buy_base_ratio(df):
    """Ratio of taker buy base to volume"""
    if 'taker_buy_base_ratio' not in df.columns:
        df['taker_buy_base_ratio'] = df['taker_buy_base'] / df['volume']

@indicator_pool.register('avg_buy')
def calculate_avg_buy(df):
    """Average buy per trade"""
    if 'avg_buy' not in df.columns:
        df['avg_buy'] = df['taker_buy_base'] / df['trades']

@indicator_pool.register('volume_avg_20')
def calculate_volume_avg_20(df):
    """20-period volume average"""
    if 'volume_avg_20' not in df.columns:
        df['volume_avg_20'] = df['volume'].rolling(20).mean()

@indicator_pool.register('volume_ratio_20', dependencies=['volume_avg_20'])
def calculate_volume_ratio_20(df):
    """Volume ratio vs 20-period average"""
    if 'volume_ratio_20' not in df.columns:
        df['volume_ratio_20'] = df['volume'] / df['volume_avg_20']

@indicator_pool.register('vol_cv_20')
def calculate_vol_cv_20(df):
    """Volume coefficient of variation over 20 periods"""
    if 'vol_cv_20' not in df.columns:
        df['vol_cv_20'] = df['volume'].rolling(20).std() / df['volume'].rolling(20).mean()

@indicator_pool.register('vol_cumsum_daily')
def calculate_vol_cumsum_daily(df):
    """Daily cumulative volume"""
    if 'vol_cumsum_daily' not in df.columns:
        df['vol_cumsum_daily'] = df['volume'].rolling(1440).sum()

@indicator_pool.register('pv_cumsum_daily', dependencies=['pv'])
def calculate_pv_cumsum_daily(df):
    """Daily cumulative price*volume"""
    if 'pv_cumsum_daily' not in df.columns:
        df['pv_cumsum_daily'] = df['pv'].rolling(1440).sum()

# ==========================================
# 12. VOLATILITY AND MOMENTUM REGIMES
# ==========================================

@indicator_pool.register('vol_percentile', dependencies=['vol_1h'])
def calculate_vol_regime(df):
    """Volatility regime (categorical)"""
    if 'vol_percentile' not in df.columns:
        df['vol_percentile'] = df['vol_1h'].rolling(100).rank(pct=True)
        vol_regime_conditions = [
            df['vol_percentile'] > 0.7,
            df['vol_percentile'] < 0.3
        ]
        vol_regime_choices = ['high_vol', 'low_vol']
        df['vol_regime'] = np.select(vol_regime_conditions, vol_regime_choices, default='med_vol')

@indicator_pool.register('vol_regime', dependencies=['vol_1h'])
def calculate_vol_regime(df):
    """Volatility regime (categorical)"""
    if 'vol_regime' not in df.columns:
        df['vol_percentile'] = df['vol_1h'].rolling(100).rank(pct=True)
        vol_regime_conditions = [
            df['vol_percentile'] > 0.7,
            df['vol_percentile'] < 0.3
        ]
        vol_regime_choices = ['high_vol', 'low_vol']
        df['vol_regime'] = np.select(vol_regime_conditions, vol_regime_choices, default='med_vol')

@indicator_pool.register('vol_regime_numeric', dependencies=['vol_1h'])
def calculate_vol_regime_numeric(df):
    """Volatility regime (numeric)"""
    if 'vol_regime_numeric' not in df.columns:
        vol_percentile = df['vol_1h'].rolling(100).rank(pct=True)
        df['vol_regime_numeric'] = np.where(
            vol_percentile > 0.7, 2,
            np.where(vol_percentile < 0.3, 0, 1)
        )

@indicator_pool.register('momentum_strength', dependencies=['momentum_1h'])
def calculate_momentum_strength(df):
    """Momentum strength based on 1h momentum"""
    if 'momentum_strength' not in df.columns:
        df['momentum_strength'] = abs(df['momentum_1h']) / (df['momentum_1h'].rolling(50).std() + 0.001)

@indicator_pool.register('momentum_strength_avg', 
                        dependencies=['momentum_5min', 'momentum_15min', 'momentum_30min'])
def calculate_momentum_strength_avg(df):
    """Average momentum strength across multiple timeframes"""
    if 'momentum_strength_avg' not in df.columns:
        momentum_cols = ['momentum_5min', 'momentum_15min', 'momentum_30min']
        available_momentums = [col for col in momentum_cols if col in df.columns]
        
        if len(available_momentums) >= 2:
            momentum_strengths = []
            for mom_col in available_momentums:
                strength = abs(df[mom_col]) / (df[mom_col].rolling(20).std() + 0.001)
                momentum_strengths.append(strength)
            df['momentum_strength_avg'] = sum(momentum_strengths) / len(momentum_strengths)
        else:
            df['momentum_strength_avg'] = 1.0

@indicator_pool.register('momentum_regime', dependencies=['momentum_strength_avg'])
def calculate_momentum_regime(df):
    """Momentum regime based on percentiles"""
    if 'momentum_regime' not in df.columns:
        df['momentum_percentile'] = df['momentum_strength_avg'].rolling(50).rank(pct=True)
        df['momentum_regime'] = np.where(
            df['momentum_percentile'] > 0.6, 'strong_momentum', 'weak_momentum'
        )


@indicator_pool.register('momentum_percentile', dependencies=['momentum_strength'])
def calculate_momentum_regime(df):
    """Momentum regime based on percentiles"""
    if 'momentum_percentile' not in df.columns:
        df['momentum_percentile'] = df['momentum_strength'].rolling(100).rank(pct=True)

# ==========================================
# 13. REGIME MULTIPLIERS
# ==========================================

@indicator_pool.register('vol_multiplier', dependencies=['vol_regime'])
def calculate_vol_multiplier(df):
    """Volatility-based multiplier"""
    if 'vol_multiplier' not in df.columns:
        df['vol_multiplier'] = np.where(
            df['vol_regime'] == 'high_vol', 0.6,
            np.where(df['vol_regime'] == 'low_vol', 1.4, 1.0)
        )

@indicator_pool.register('momentum_multiplier', dependencies=['momentum_regime'])
def calculate_momentum_multiplier(df):
    """Momentum-based multiplier"""
    if 'momentum_multiplier' not in df.columns:
        df['momentum_multiplier'] = np.where(
            df['momentum_regime'] == 'strong_momentum', 1.3, 0.7
        )

@indicator_pool.register('regime_confidence', dependencies=['vol_regime', 'momentum_regime'])
def calculate_regime_confidence(df):
    """Combined regime confidence score"""
    if 'regime_confidence' not in df.columns:
        df['regime_confidence'] = np.where(
            (df['vol_regime'] == 'low_vol') & (df['momentum_regime'] == 'strong_momentum'), 1.2,
            np.where(
                (df['vol_regime'] == 'high_vol') & (df['momentum_regime'] == 'weak_momentum'), 0.6,
                1.0
            )
        )

# ==========================================
# 14. ADAPTIVE FEATURES
# ==========================================

@indicator_pool.register('ema15_slope_1_adaptive', dependencies=['ema15', 'vol_regime_numeric'])
def calculate_ema15_slope_1_adaptive(df):
    """EMA15 slope adaptive to volatility (1 period)"""
    if 'ema15_slope_1_adaptive' not in df.columns:
        ema15_slope_1 = df['ema15'].diff(1)
        vol_multiplier = np.where(
            df['vol_regime_numeric'] == 2, 0.6,
            np.where(df['vol_regime_numeric'] == 0, 1.4, 1.0)
        )
        df['ema15_slope_1_adaptive'] = ema15_slope_1 * vol_multiplier

@indicator_pool.register('ema15_slope_10_adaptive', dependencies=['ema15_slope_10', 'vol_regime_numeric'])
def calculate_ema15_slope_10_adaptive(df):
    """EMA15 slope adaptive to volatility (10 periods)"""
    if 'ema15_slope_10_adaptive' not in df.columns:
        vol_multiplier = np.where(
            df['vol_regime_numeric'] == 2, 0.6,
            np.where(df['vol_regime_numeric'] == 0, 1.4, 1.0)
        )
        df['ema15_slope_10_adaptive'] = df['ema15_slope_10'] * vol_multiplier

# Generate adaptive slopes for all EMA periods
@indicator_pool.register('ema12_slope_1_adaptive', dependencies=['ema12_slope_1', 'vol_multiplier'])
def calculate_ema12_slope_1_adaptive(df):
    """EMA12 slope 1 adaptive"""
    if 'ema12_slope_1_adaptive' not in df.columns:
        df['ema12_slope_1_adaptive'] = df['ema12_slope_1'] * df['vol_multiplier']

@indicator_pool.register('ema12_slope_3_adaptive', dependencies=['ema12_slope_3', 'vol_multiplier'])
def calculate_ema12_slope_3_adaptive(df):
    """EMA12 slope 3 adaptive"""
    if 'ema12_slope_3_adaptive' not in df.columns:
        df['ema12_slope_3_adaptive'] = df['ema12_slope_3'] * df['vol_multiplier']

@indicator_pool.register('ema12_slope_5_adaptive', dependencies=['ema12_slope_5', 'vol_multiplier'])
def calculate_ema12_slope_5_adaptive(df):
    """EMA12 slope 5 adaptive"""
    if 'ema12_slope_5_adaptive' not in df.columns:
        df['ema12_slope_5_adaptive'] = df['ema12_slope_5'] * df['vol_multiplier']

@indicator_pool.register('ema12_slope_10_adaptive', dependencies=['ema12_slope_10', 'vol_multiplier'])
def calculate_ema12_slope_10_adaptive(df):
    """EMA12 slope 10 adaptive"""
    if 'ema12_slope_10_adaptive' not in df.columns:
        df['ema12_slope_10_adaptive'] = df['ema12_slope_10'] * df['vol_multiplier']

@indicator_pool.register('ema15_slope_3_adaptive', dependencies=['ema15_slope_3', 'vol_multiplier'])
def calculate_ema15_slope_3_adaptive(df):
    """EMA15 slope 3 adaptive"""
    if 'ema15_slope_3_adaptive' not in df.columns:
        df['ema15_slope_3_adaptive'] = df['ema15_slope_3'] * df['vol_multiplier']

@indicator_pool.register('ema15_slope_5_adaptive', dependencies=['ema15_slope_5', 'vol_multiplier'])
def calculate_ema15_slope_5_adaptive(df):
    """EMA15 slope 5 adaptive"""
    if 'ema15_slope_5_adaptive' not in df.columns:
        df['ema15_slope_5_adaptive'] = df['ema15_slope_5'] * df['vol_multiplier']

@indicator_pool.register('price_ema15_distance_adaptive', dependencies=['price_ema15_distance', 'vol_regime_numeric'])
def calculate_price_ema15_distance_adaptive(df):
    """Price-EMA15 distance adaptive to volatility"""
    if 'price_ema15_distance_adaptive' not in df.columns:
        vol_multiplier = np.where(
            df['vol_regime_numeric'] == 2, 0.6,
            np.where(df['vol_regime_numeric'] == 0, 1.4, 1.0)
        )
        df['price_ema15_distance_adaptive'] = df['price_ema15_distance'] * vol_multiplier

@indicator_pool.register('price_ema12_distance_adaptive', 
                        dependencies=['price_ema12_distance_pct', 'vol_multiplier', 'momentum_multiplier'])
def calculate_price_ema12_distance_adaptive(df):
    """Price-EMA12 distance adaptive to volatility and momentum"""
    if 'price_ema12_distance_adaptive' not in df.columns:
        df['price_ema12_distance_adaptive'] = (
            df['price_ema12_distance_pct'] * 
            df['vol_multiplier'] * 
            df['momentum_multiplier']
        )

@indicator_pool.register('price_ema15_distance_adaptive_full', 
                        dependencies=['price_ema15_distance_pct', 'vol_multiplier', 'momentum_multiplier'])
def calculate_price_ema15_distance_adaptive_full(df):
    """Price-EMA15 distance adaptive to both volatility and momentum"""
    if 'price_ema15_distance_adaptive_full' not in df.columns:
        df['price_ema15_distance_adaptive_full'] = (
            df['price_ema15_distance_pct'] * 
            df['vol_multiplier'] * 
            df['momentum_multiplier']
        )

@indicator_pool.register('rsi_adaptive', 
                        dependencies=['rsi', 'vol_multiplier', 'momentum_multiplier'])
def calculate_rsi_adaptive(df):
    """RSI adaptive to volatility and momentum"""
    if 'rsi_adaptive' not in df.columns:
        df['rsi_adaptive'] = df['rsi'] * df['vol_multiplier'] * df['momentum_multiplier']

# ==========================================
# 15. SIGNAL STRENGTH FEATURES
# ==========================================


@indicator_pool.register('realized_vol_5m')
def calculate_realized_vol_5m(df):
    """RSI adaptive to volatility and momentum"""
    if 'realized_vol_5m' not in df.columns:
        df['realized_vol_5m'] = df['close'].pct_change().rolling(5).std() * np.sqrt(288)

@indicator_pool.register('datetime')
def calculate_datetime(df):
    """RSI adaptive to volatility and momentum"""
    if 'hour' not in df.columns:
        df['datetime'] = pd.to_datetime(df['timestamp'])


@indicator_pool.register('hour', dependencies=['datetime'])
def calculate_hour(df):
    """RSI adaptive to volatility and momentum"""
    if 'hour' not in df.columns:
        df['hour'] = df['datetime'].dt.hour

@indicator_pool.register('volume_delta_ratio')
def calculate_volume_delta_ratio(df):
    """RSI adaptive to volatility and momentum"""
    if 'volume_delta_ratio' not in df.columns:
        df['volume_delta_ratio'] = df['taker_buy_base'] / (df['volume'] - df['taker_buy_base'])
    

@indicator_pool.register('signal_strength_low_vol', dependencies=['vol_regime', 'ema12_ema15_spread_pct'])
def calculate_signal_strength_low_vol(df):
    """Signal strength in low volatility regime"""
    if 'signal_strength_low_vol' not in df.columns:
        df['signal_strength_low_vol'] = np.where(
            df['vol_regime'] == 'low_vol', 
            abs(df['ema12_ema15_spread_pct']) * 2,
            0
        )

@indicator_pool.register('signal_strength_high_vol', dependencies=['vol_regime', 'ema_momentum'])
def calculate_signal_strength_high_vol(df):
    """Signal strength in high volatility regime"""
    if 'signal_strength_high_vol' not in df.columns:
        df['signal_strength_high_vol'] = np.where(
            df['vol_regime'] == 'high_vol',
            abs(df['ema_momentum']) * 0.5,
            0
        )

@indicator_pool.register('momentum_confirmation', dependencies=['momentum_regime', 'momentum_1h', 'ema12_ema15_spread'])
def calculate_momentum_confirmation(df):
    """Momentum confirmation signal"""
    if 'momentum_confirmation' not in df.columns:
        df['momentum_confirmation'] = np.where(
            df['momentum_regime'] == 'strong_momentum',
            np.sign(df['momentum_1h']) * np.sign(df['ema12_ema15_spread']),
            0
        )



@indicator_pool.register('choppiness', dependencies=[]) # Añade dependencias si las usas (ej: 'high', 'low')
def calculate_choppiness(df):
    """
    Choppiness Index (CI): Detecta mercado en rango vs tendencia.
    Valores > 61.8 indican mercado lateral (choppy).
    Valores < 38.2 indican tendencia fuerte.
    """
    period = 14 # Puedes definir el periodo estándar aquí
    
    if 'choppiness' not in df.columns and len(df) >= period:
        # 1. Calcular True Range (TR)
        tr1 = df['high'] - df['low']
        tr2 = (df['high'] - df['close'].shift(1)).abs()
        tr3 = (df['low'] - df['close'].shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        # 2. Suma del ATR en el periodo
        atr_sum = tr.rolling(period).sum()
        
        # 3. Rango High-Low del periodo completo
        high_low = df['high'].rolling(period).max() - df['low'].rolling(period).min()
        
        # 4. Cálculo del Choppiness Index (Fórmula logarítmica)
        with np.errstate(divide='ignore', invalid='ignore'):
            df['choppiness'] = 100 * np.log10(atr_sum / high_low) / np.log10(period)
        
        # 5. Limpieza de datos
        df['choppiness'] = df['choppiness'].replace([np.inf, -np.inf], np.nan).fillna(50)
        
        # 6. Clasificación binaria (Opcional, pero muy útil para filtros de entrada)
        df['is_choppy'] = (df['choppiness'] > 61.8).astype(int)
        df['is_trending'] = (df['choppiness'] < 38.2).astype(int)
        
    return df
# ==========================================
# 16. COMBO FEATURES
# ==========================================

@indicator_pool.register('combo_score', dependencies=['rsi', 'momentum_1h', 'distance_to_vwap_pct', 'ema15_slope_5', 'ema12_ema15_spread'])
def calculate_combo_score(df):
    """Combined momentum score from multiple indicators"""
    if 'combo_score' not in df.columns:
        combo_components = []
        
        if 'rsi' in df.columns:
            rsi_component = (df['rsi'] - 50) / 50
            combo_components.append(rsi_component)
        
        if 'momentum_1h' in df.columns:
            momentum_component = df['momentum_1h'] / 2
            combo_components.append(momentum_component)
        
        if 'distance_to_vwap_pct' in df.columns:
            vwap_component = df['distance_to_vwap_pct'] / 5
            combo_components.append(vwap_component)
        
        if 'ema15_slope_5' in df.columns:
            ema15_component = df['ema15_slope_5'] * 50
            combo_components.append(ema15_component)
        
        if 'ema12_ema15_spread' in df.columns:
            ema_interaction = df['ema12_ema15_spread'] * 1000
            combo_components.append(ema_interaction)
        
        if combo_components:
            df['combo_score'] = sum(combo_components) / len(combo_components)
        else:
            df['combo_score'] = 0

@indicator_pool.register('combo_score_adaptive', dependencies=['combo_score', 'vol_multiplier', 'momentum_multiplier'])
def calculate_combo_score_adaptive(df):
    """Adaptive combo score"""
    if 'combo_score_adaptive' not in df.columns:
        df['combo_score_adaptive'] = df['combo_score'] * df['vol_multiplier'] * df['momentum_multiplier']

@indicator_pool.register('momentum_consensus', dependencies=['momentum_5min', 'momentum_15min', 'momentum_1h', 'momentum_4h'])
def calculate_momentum_consensus(df):
    """Consensus momentum across timeframes"""
    if 'momentum_consensus' not in df.columns:
        momentum_timeframes = ['momentum_5min', 'momentum_15min', 'momentum_1h', 'momentum_4h']
        available_momentum = [col for col in momentum_timeframes if col in df.columns]
        
        if len(available_momentum) >= 2:
            momentum_values = df[available_momentum].fillna(0)
            df['momentum_consensus'] = momentum_values.mean(axis=1)
        else:
            df['momentum_consensus'] = 0

@indicator_pool.register('momentum_alignment', dependencies=['momentum_5min', 'momentum_15min', 'momentum_1h', 'momentum_4h'])
def calculate_momentum_alignment(df):
    """Momentum alignment across timeframes"""
    if 'momentum_alignment' not in df.columns:
        momentum_timeframes = ['momentum_5min', 'momentum_15min', 'momentum_1h', 'momentum_4h']
        available_momentum = [col for col in momentum_timeframes if col in df.columns]
        
        if len(available_momentum) >= 2:
            momentum_values = df[available_momentum].fillna(0)
            df['momentum_alignment'] = np.sign(momentum_values).sum(axis=1)
        else:
            df['momentum_alignment'] = 0

@indicator_pool.register('momentum_consensus_adaptive', dependencies=['momentum_consensus', 'momentum_multiplier'])
def calculate_momentum_consensus_adaptive(df):
    """Adaptive momentum consensus"""
    if 'momentum_consensus_adaptive' not in df.columns:
        df['momentum_consensus_adaptive'] = df['momentum_consensus'] * df['momentum_multiplier']

# ==========================================
# 17. STATISTICAL FEATURES
# ==========================================

@indicator_pool.register('returns_zscore_20')
def calculate_returns_zscore_20(df):
    """20-period z-score of returns"""
    if 'returns_zscore_20' not in df.columns:
        returns = df['close'].pct_change()
        df['returns_zscore_20'] = (returns - returns.rolling(20).mean()) / returns.rolling(20).std()

@indicator_pool.register('hl_range_pct')
def calculate_hl_range_pct(df):
    """High-Low range as percentage of close"""
    if 'hl_range_pct' not in df.columns:
        df['hl_range_pct'] = (df['high'] - df['low']) / df['close'] * 100

@indicator_pool.register('spread_percentile', dependencies=['hl_range_pct'])
def calculate_spread_percentile(df):
    """Percentile of spread range"""
    if 'spread_percentile' not in df.columns:
        df['spread_percentile'] = df['hl_range_pct'].rolling(100).rank(pct=True)

# ==========================================
# 18. DYNAMIC THRESHOLDS
# ==========================================

@indicator_pool.register('dynamic_threshold_conservative', dependencies=['vol_multiplier'])
def calculate_dynamic_threshold_conservative(df):
    """Conservative dynamic threshold"""
    if 'dynamic_threshold_conservative' not in df.columns:
        base_threshold = 0.5
        df['dynamic_threshold_conservative'] = base_threshold + 0.1 * (df['vol_multiplier'] < 1).astype(int)

@indicator_pool.register('dynamic_threshold_aggressive', dependencies=['vol_multiplier'])
def calculate_dynamic_threshold_aggressive(df):
    """Aggressive dynamic threshold"""
    if 'dynamic_threshold_aggressive' not in df.columns:
        base_threshold = 0.5
        df['dynamic_threshold_aggressive'] = base_threshold - 0.1 * (df['vol_multiplier'] > 1).astype(int)


@indicator_pool.register('rsi_smoothed', dependencies=['rsi'])
def calculate_rsi_smoothed(df):
    """RSI suavizado con mediana de 3 períodos"""
    if 'rsi_smoothed' not in df.columns:
        df['rsi_smoothed'] = df['rsi'].rolling(3, center=True).median()

# ==========================================
# 19. TIME FEATURES
# ==========================================

@indicator_pool.register('hour')
def calculate_hour(df):
    """Hour from timestamp"""
    if 'hour' not in df.columns:
        try:
            if 'close_time' in df.columns:
                if df['close_time'].dtype in ['int64', 'float64']:
                    if df['close_time'].max() > 1e10:
                        df['datetime'] = pd.to_datetime(df['close_time'], unit='ms')
                    else:
                        df['datetime'] = pd.to_datetime(df['close_time'], unit='s')
                else:
                    df['datetime'] = pd.to_datetime(df['close_time'])
            else:
                df['datetime'] = pd.to_datetime(df['timestamp'])
            df['hour'] = df['datetime'].dt.hour
        except:
            df['hour'] = 12  # Default value

@indicator_pool.register('hour_sin', dependencies=['hour'])
def calculate_hour_sin(df):
    """Cyclical encoding of hour (sin)"""
    if 'hour_sin' not in df.columns:
        df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)

@indicator_pool.register('hour_cos', dependencies=['hour'])
def calculate_hour_cos(df):
    """Cyclical encoding of hour (cos)"""
    if 'hour_cos' not in df.columns:
        df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)

@indicator_pool.register('dayofweek', dependencies=['hour'])
def calculate_dayofweek(df):
    """Day of week from datetime"""
    if 'dayofweek' not in df.columns:
        try:
            if 'datetime' in df.columns:
                df['dayofweek'] = df['datetime'].dt.dayofweek
            else:
                df['dayofweek'] = 1  # Default Monday
        except:
            df['dayofweek'] = 1

@indicator_pool.register('month', dependencies=['hour'])
def calculate_month(df):
    """Month from datetime"""
    if 'month' not in df.columns:
        try:
            if 'datetime' in df.columns:
                df['month'] = df['datetime'].dt.month
            else:
                df['month'] = 1  # Default January
        except:
            df['month'] = 1

@indicator_pool.register('momentum_5')
def calculate_momentum5(df):
    if 'momentum_5' not in df.columns:
        df['momentum_5'] = df['close'].pct_change(5) * 100

@indicator_pool.register('momentum_10')
def calculate_momentum10(df):
    if 'momentum_10' not in df.columns:
        df['momentum_10'] = df['close'].pct_change(10) * 100

@indicator_pool.register('price_ema12_distance', dependencies=['ema15'])
def calculate_price_ema12_distance(df):
    if 'price_ema12_distance' not in df.columns:
        df['price_ema12_distance'] = ((df['close'] - df['ema15']) / df['ema15']) * 100


@indicator_pool.register('price_ema12_dist_pct', dependencies=['ema12'])
def calculate_price_ema12_dist_pct(df):
    if 'price_ema12_dist_pct' not in df.columns:
        df['price_ema12_dist_pct'] = ((df['close'] - df['ema12']) / df['ema12']) * 100

@indicator_pool.register('price_ema200_distance', dependencies=['ema200'])
def calculate_price_ema200_distance(df):
    if 'price_ema200_distance' not in df.columns:
        df['price_ema200_distance'] = ((df['close'] - df['ema200']) / df['ema200']) * 100


@indicator_pool.register('ema15_slope', dependencies=['ema15'])
def calculate_ema15_slope(df):
    if 'ema15_slope' not in df.columns:
        df['ema15_slope'] = df['ema15'].pct_change(5) * 100

@indicator_pool.register('ema200_slope', dependencies=['ema15'])
def calculate_ema200_slope(df):
    if 'ema200_slope' not in df.columns:
        df['ema200_slope'] = df['ema200'].pct_change(10) * 100


@indicator_pool.register('atr_pct', dependencies=['atr'])
def calculate_atr_pct(df):
    if 'atr_pct' not in df.columns:
        df['atr_pct'] = (df['atr'] / df['close']) * 100


@indicator_pool.register('volatility_10')
def calculate_volatility_10(df):
    if 'volatility_10' not in df.columns:
        df['volatility_10'] = df['close'].pct_change().rolling(10).std() * 100

@indicator_pool.register('realized_vol_60')
def calculate_realized_vol_60(df):
    if 'realized_vol_60' not in df.columns:
        returns = df['close'].pct_change()
        df['realized_vol_60'] = returns.rolling(60).std() * np.sqrt(288)

@indicator_pool.register('volatility_5min')
def calculate_volatility_5min(df):
    if 'volatility_5min' not in df.columns:
        returns = df['close'].pct_change()
        df['volatility_5min'] = returns.rolling(5).std() * 100


@indicator_pool.register('range_pct',dependencies=['price_range_20'])
def calculate_range_pct(df):
    if 'range_pct' not in df.columns:
        returns = df['close'].pct_change()
        df['range_pct'] = (df['price_range_20'] / df['close']) * 100

@indicator_pool.register('pre_entry_rsi_momentum',dependencies=['momentum_5'])
def calculate_pre_entry_rsi_momentum(df):
    if 'pre_entry_rsi_momentum' not in df.columns:
        df['pre_entry_rsi_momentum'] = df['rsi'] * df['momentum_5']

@indicator_pool.register('signal_strength_vs_vol',dependencies=['atr_pct'])
def calculate_signal_strength_vs_vol(df):
    if 'signal_strength_vs_vol' not in df.columns:
        df['signal_strength_vs_vol'] = df['signal_score'] / (df['atr_pct'] + 0.001)

@indicator_pool.register('tp_distance_atr_ratio',dependencies=['atr_pct'])
def calculate_tp_distance_atr_ratio(df):
    if 'tp_distance_atr_ratio' not in df.columns:
        df['tp_distance_atr_ratio'] = (df['trade_take_profit'] - df['entry_price']) / (df['close'] * df['atr_pct'] / 100)

@indicator_pool.register('entry_volatility_ratio',dependencies=['atr_pct'])
def calculate_entry_volatility_ratio(df):
    if 'entry_volatility_ratio' not in df.columns:
        df['entry_volatility_ratio'] = df['atr_pct'] / df['atr_pct'].rolling(20).mean()

@indicator_pool.register('volume_price_momentum',dependencies=['volume_ratio_20','price_ema12_distance','momentum_5'])
def calculate_volume_price_momentum(df):
    if 'volume_price_momentum' not in df.columns:
        df['volume_price_momentum'] = df['volume_ratio_20'] * df['price_ema12_distance'] * df['momentum_5']

@indicator_pool.register('bullish_confluence',dependencies=['price_ema12_distance','ema15_slope','rsi','momentum_5','volume_ratio_20'])
def calculate_bullish_confluence(df):
    if 'bullish_confluence' not in df.columns:
        df['bullish_confluence'] = (
            (df['price_ema12_distance'] > 0).astype(int) +
            (df['ema15_slope'] > 0).astype(int) +
            (df['rsi'] > 50).astype(int) +
            (df['momentum_5'] > 0).astype(int) +
            (df['volume_ratio_20'] > 1).astype(int)
        )

@indicator_pool.register('trend_consistency',dependencies=['ema15_slope'])
def calculate_trend_consistency(df):
    if 'trend_consistency' not in df.columns:
        df['trend_consistency'] = df['ema15_slope'].rolling(5).mean()


@indicator_pool.register('volatility_vs_recent',dependencies=['atr_pct'])
def calculate_volatility_vs_recent(df):
    if 'volatility_vs_recent' not in df.columns:
        df['volatility_vs_recent'] = df['atr_pct'] / (df['atr_pct'].rolling(20).mean() + 0.001)


@indicator_pool.register('momentum_consistency',dependencies=['momentum_5'])
def calculate_momentum_consistency(df):
    if 'momentum_consistency' not in df.columns:
        df['momentum_consistency'] = (
            df['momentum_5'].rolling(5).std().fillna(0)
        )

@indicator_pool.register('volume_ma_3',dependencies=['volume_ratio_20'])
def calculate_volume_ma_3(df):
    if 'volume_ma_3' not in df.columns:
        df['volume_ma_3'] = df['volume_ratio_20'].rolling(3).mean()


@indicator_pool.register('volume_ma_5',dependencies=['volume_ratio_20'])
def calculate_volume_ma_5(df):
    if 'volume_ma_5' not in df.columns:
        df['volume_ma_5'] = df['volume_ratio_20'].rolling(5).mean()


@indicator_pool.register('volume_acceleration',dependencies=['volume_ma_3','volume_ma_5'])
def calculate_volume_acceleration(df):
    if 'volume_acceleration' not in df.columns:
        df['volume_acceleration'] = (
            df['volume_ma_3'] - df['volume_ma_5']
        ).fillna(0)

@indicator_pool.register('near_support')
def calculate_near_support(df):
    if 'near_support' not in df.columns:
        df['near_support'] = 0

@indicator_pool.register('near_resistance')
def calculate_near_resistance(df):
    if 'near_resistance' not in df.columns:
        df['near_resistance'] = 0

@indicator_pool.register('momentum_acceleration', dependencies=['momentum_5min','momentum_15min'])
def calculate_momentum_acceleration(df):
    """Momentum over 5 minutes"""
    if 'momentum_acceleration' not in df.columns:
        df['momentum_acceleration'] = df['momentum_5min'] - df['momentum_15min']

@indicator_pool.register('price_range_20')
def calculate_price_range_20(df):
    """Momentum over 5 minutes"""
    if 'price_range_20' not in df.columns:
        df['price_range_20'] = df['close'].rolling(20).max() - df['close'].rolling(20).min()


@indicator_pool.register('range_percentage', dependencies=['price_range_20'])
def calculate_range_percentage(df):
    """Momentum over 5 minutes"""
    if 'range_percentage' not in df.columns:
        df['range_percentage'] = df['price_range_20'] / df['close'] * 100

@indicator_pool.register('buying_pressure')
def calculate_buying_pressure(df):
    """Momentum over 5 minutes"""
    if 'buying_pressure' not in df.columns:
        df['buying_pressure'] = df['taker_buy_base_ratio'].rolling(10).mean()


@indicator_pool.register('market_context_favor')
def calculate_market_context_favor(df):
    """Momentum over 5 minutes"""
    if 'market_context_favor' not in df.columns:
        df['market_context_favor'] = (
            (df['price_above_vwap'] == 1).astype(int) +
            (df['distance_to_vwap_pct'] > -0.1).astype(int)
        )

@indicator_pool.register('vol_cumsum_daily_1440')
def calculate_vol_cumsum_daily_1440(df):
    """Momentum over 5 minutes"""
    if 'vol_cumsum_daily_1440' not in df.columns:
        df['vol_cumsum_daily_1440'] = df['volume'].rolling(1440).sum()

@indicator_pool.register('ema50_slope_5', dependencies=['ema50'])
def calculate_ema50_slope_5(df):
    """Momentum over 5 minutes"""
    if 'ema50_slope_5' not in df.columns:
        df['ema50_slope_5'] = df['ema50'].pct_change(5) * 100


@indicator_pool.register('volume_trend_3', dependencies=['volume_ratio_20','volume_ma_3'])
def calculate_volume_trend_3(df):
    """Momentum over 5 minutes"""
    if 'volume_trend_3' not in df.columns:
        df['volume_trend_3'] = df['volume_ratio_20'] / (df['volume_ma_3'] + 0.01)


@indicator_pool.register('momentum_reliability', dependencies=['momentum_consistency'])
def calculate_momentum_reliability(df):
    """Momentum over 5 minutes"""
    if 'momentum_reliability' not in df.columns:
            df['momentum_reliability'] = (
            1 / (df['momentum_consistency'] + 0.001)
        )

@indicator_pool.register('trend_acceleration', dependencies=['ema15_slope'])
def calculate_trend_acceleration(df):
    """Momentum over 5 minutes"""
    if 'trend_acceleration' not in df.columns:
        df['trend_acceleration'] = (
            df['ema15_slope'] - df['ema15_slope'].shift(3)
        ).fillna(0)

@indicator_pool.register('volatility_percentile', dependencies=['vol_1h'])
def calculate_volatility_percentile(df):
    """Momentum over 5 minutes"""
    if 'volatility_percentile' not in df.columns:
        df['volatility_percentile'] = df['vol_1h'].rolling(100).rank(pct=True)

@indicator_pool.register('taker_trend')
def calculate_taker_trend(df):
    """Momentum over 5 minutes"""
    if 'taker_trend' not in df.columns:
        df['taker_trend'] = df['taker_buy_base_ratio'].rolling(3).mean()

@indicator_pool.register('breakout_power',dependencies=['distance_to_vwap_pct','volume_ratio_20'])
def calculate_breakout_power(df):
    """Momentum over 5 minutes"""
    if 'breakout_power' not in df.columns:
        df['breakout_power'] = (
            df['momentum_5'] * df['volume_ratio_20'] * 
            (df['distance_to_vwap_pct'] + 0.1)  # Distancia desde VWAP
        )

@indicator_pool.register('momentum_acceleration_3', dependencies=['momentum_5'])
def calculate_momentum_acceleration_3(df):
    """Momentum over 5 minutes"""
    if 'momentum_acceleration_3' not in df.columns:
        df['momentum_acceleration_3'] = (
            df['momentum_5'] - df['momentum_5'].shift(3)
        ).fillna(0)

@indicator_pool.register('taker_trend')
def calculate_taker_trend(df):
    """Momentum over 5 minutes"""
    if 'taker_trend' not in df.columns:
        df['taker_trend'] = df['taker_buy_base_ratio'].rolling(3).mean()

@indicator_pool.register('breakout_power', dependencies=['volume_ratio_20','distance_to_vwap_pct','momentum_5'])
def calculate_breakout_power(df):
    """Momentum over 5 minutes"""
    if 'breakout_power' not in df.columns:
        df['breakout_power'] = (
            df['momentum_5'] * df['volume_ratio_20'] * 
            (df['distance_to_vwap_pct'] + 0.1)  # Distancia desde VWAP
        )

@indicator_pool.register('momentum_jerk',dependencies=['momentum_acceleration_3'])
def calculate_momentum_jerk(df):
    """Momentum over 5 minutes"""
    if 'momentum_jerk' not in df.columns:
        df['momentum_jerk'] = (  # Aceleración de la aceleración
            df['momentum_acceleration_3'] - df['momentum_acceleration_3'].shift(2)
        ).fillna(0)


# =====================================================
# FUNCIÓN PRINCIPAL PARA USAR EL SISTEMA
# =====================================================

def calculate_required_indicators(df: pd.DataFrame, required_features: List[str]) -> pd.DataFrame:
    """
    Función principal para calcular solo los indicadores necesarios
    
    Args:
        df: DataFrame base con OHLCV
        required_features: Lista de features que necesita el modelo ML
    
    Returns:
        DataFrame con solo los indicadores requeridos calculados
    """
    print(f"🎯 SISTEMA INTELIGENTE DE INDICADORES")
    print(f"=" * 50)
    
    # Filtrar solo los indicadores que están en el pool
    available_indicators = indicator_pool.get_available_indicators()
    needed_indicators = [feat for feat in required_features if feat in available_indicators]

    # ✅ MOSTRAR CUÁLES FALTAN
    missing_indicators = [feat for feat in required_features if feat not in available_indicators]

    print(f"📝 Features solicitadas: {len(required_features)}")
    print(f"🔧 Indicadores a calcular: {len(needed_indicators)}")
    print(f"⚠️ No encontrados: {len(missing_indicators)}")

    # ✅ LISTAR LAS COLUMNAS FALTANTES
    if missing_indicators:
        print(f"❌ Columnas faltantes:")
        for i, missing_feat in enumerate(missing_indicators, 1):
            print(f"   {i:2d}. {missing_feat}")
        print()  # Línea en blanco para separar

    # ✅ LISTAR LAS COLUMNAS DISPONIBLES (opcional)
    if needed_indicators:
        print(f"✅ Columnas disponibles para calcular:")
        for i, available_feat in enumerate(needed_indicators, 1):
            print(f"   {i:2d}. {available_feat}")
        print()  # Línea en blanco

    if len(needed_indicators) == 0:
        print("❌ No hay indicadores que calcular")
        return df

    # Calcular solo lo necesario
    result_df = indicator_pool.calculate_needed(df, needed_indicators)
    print(f"✅ Proceso completado!")
    return result_df

# =====================================================
# EJEMPLO DE USO
# =====================================================

if __name__ == "__main__":
    # Ejemplo de features requeridas por un modelo ML
    model_features = [
        'rsi',
        'price_ema15_distance_pct', 
        'price_ema15_distance_adaptive',
        'rsi_adaptive',
        'ema15_slope_1_adaptive',
        'hour_sin',
        'hour_cos',
        'atr',
        'volume_ratio_20'
    ]
    
    print("🔧 Para usar el sistema:")
    print("df_with_indicators = calculate_required_indicators(df, model_features)")
    print("\n📊 Indicadores disponibles:")
    for indicator in indicator_pool.get_available_indicators():
        deps = indicator_pool.get_dependencies(indicator)
        print(f"   {indicator} {f'-> {deps}' if deps else ''}")