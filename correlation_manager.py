import json
import os
from datetime import datetime
from typing import List

class CorrelationManager:
    def __init__(self, config=None, json_path='correlations.json'):
        self.json_path = json_path
        self.config = config or {
            'min_correlation': 0.15,
            'max_adjustment': 5,
            'normalization_factor': 0.5,
            'tp_weight': 0.7,
            'sl_weight': 0.3
        }
        self.correlation_matrices = self._load_correlations_from_json() or self._load_default_correlations()


    def _convert_direction(self, direction):
        """Normaliza el formato de la dirección"""
        if isinstance(direction, str):
            return direction.lower()
        return 'long' if direction == 1 else 'short'
    
    def _load_correlations_from_json(self):
        """Carga correlaciones desde un archivo JSON si existe"""
        if os.path.exists(self.json_path):
            with open(self.json_path, 'r') as f:
                return json.load(f)
        return None

    
    def _load_default_correlations(self):
        """Carga las correlaciones predeterminadas con la nueva estructura"""
        return {
            'short': {
                'increase_tp': {
                    'bearish_signal_active': 0.633,
                    'signal_line': 0.469,
                    'resistance_touches': 0.392,
                    'macd': 0.474,
                    'rsi': 0.463,
                    'last_direction': 0.392,
                    'fh_trend_num': 0.201  # Correlación moderada
                },
                'reduce_sl': {
                    'bullish_signal_active': -0.643,
                    'target_direction': -0.695,
                    'trade_direction_at_open': -0.764,
                    'support_touches': -0.445,
                    'volume_ma_20': -0.149,
                    'bearish_signal_active': -0.634
                }
            },
            'long': {
                'increase_tp': {  # Factores que correlacionan con TP_LONG (1)
                    'trade_direction_at_open': 0.433,
                    'target_direction': 0.400,
                    'bullish_signal_active': 0.380,
                    'future_return': 0.261,
                    'support_touches': 0.243,
                    'atr': 0.101,          # Nuevo - gestión de riesgo
                    'atr_14': 0.101,       # Nuevo
                    'volume': 0.077         # Nuevo - confirmación de volumen
                },
                'reduce_sl': {  # Factores que correlacionan NEGATIVAMENTE con SL_LONG (-2)
                    'bearish_signal_active': -0.621,
                    'signal_line': -0.437,
                    'macd': -0.437,
                    'resistance_touches': -0.372,
                    'rsi': -0.381,
                    'last_direction': -0.398,
                    'fh_trend_num': -0.192,  # Correlación negativa moderada
                    'bullish_divergence': -0.215  # Divergencia bajista reduce SL
                }
            } }
        
    
    def _calculate_component_score(self, indicators, component_type, direction):
        direction = self._convert_direction(direction)
        weights = self.calculate_weights(direction)
        
        score = 0
        for indicator, value in indicators.items():
            weight_info = weights.get(indicator)
            if weight_info and weight_info['component'] == component_type:
                weight = weight_info['weight']
                score += weight * (1 if value > 0 else -1)
        return score

    def calculate_weights(self, direction):
        """Calcula pesos normalizados para cada indicador"""
        direction = self._convert_direction(direction)
        weights = {}
        
        for component in ['increase_tp', 'reduce_sl']:
            component_data = self.correlation_matrices[direction][component]
            total = sum(abs(v) for v in component_data.values()) or 1  # Evitar división por cero
            
            for indicator, corr in component_data.items():
                weights[indicator] = {
                    'weight': abs(corr)/total,
                    'component': component,
                    'effect': 'positive' if corr > 0 else 'negative'
                }
        
        return weights
    
    def save_correlations_to_json(self):
        """Guarda las correlaciones actuales en un archivo JSON"""
        with open(self.json_path, 'w') as f:
            json.dump(self.correlation_matrices, f, indent=4)

    def update_correlations(self, new_correlations):
        """
        Reemplaza las correlaciones actuales con nuevas (por ejemplo, después de un backtest)
        
        new_correlations: dict con misma estructura que `correlation_matrices`
        """
        self.correlation_matrices = new_correlations
        self.save_correlations_to_json()

    def calculate_dynamic_thresholds(self, indicators, direction, base_threshold=30):
        """
        Sistema simple: threshold fijo más bajo para generar más trades
        """
        direction = self._convert_direction(direction)
        
        # Thresholds bajos para generar más señales
        long_threshold = 30   # Fácil de pasar
        short_threshold = 1
        
        # Ajustes mínimos basados en señales claras
        if direction == 'long':
            if indicators.get('bearish_signal_active', 0) == 1:
                long_threshold += 50  # Solo rechazar si hay señal contraria fuerte
        
        elif direction == 'short':
            if indicators.get('bullish_signal_active', 0) == 1:
                short_threshold += 50
        
        adjustments = {
            'direction': direction,
            'long_threshold': long_threshold,
            'short_threshold': short_threshold,
            'strategy': 'simple'
        }
        
        return short_threshold, long_threshold, adjustments
    

    def add_trade(self, direction: int, price: float, timestamp: datetime = None):
        """
        Registra un nuevo trade
        
        Args:
            direction: 1 para LONG, -1 para SHORT
            price: Precio de entrada
            timestamp: Timestamp del trade (default: ahora)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        self.recent_trades.append((timestamp, direction, price))
        
        # Limpiar trades antiguos (fuera de la ventana de tiempo)
        self._cleanup_old_trades()
    
    def is_correlated_with_recent(self, direction: int, price: float) -> bool:
        """
        Verifica si un trade propuesto está muy correlacionado con uno reciente
        
        Args:
            direction: 1 para LONG, -1 para SHORT
            price: Precio propuesto
        
        Returns:
            True si está muy correlacionado (debería rechazarse)
        """
        self._cleanup_old_trades()
        
        for trade_time, trade_direction, trade_price in self.recent_trades:
            # Solo comparar con trades de la misma dirección
            if trade_direction != direction:
                continue
            
            # Calcular diferencia de precio porcentual
            price_diff_pct = abs((price - trade_price) / trade_price) * 100
            
            # Si está dentro del threshold, está correlacionado
            if price_diff_pct <= self.price_threshold_pct:
                print(f"⚠️ Trade correlacionado detectado:")
                print(f"   Propuesto: {'LONG' if direction == 1 else 'SHORT'} @ ${price:.2f}")
                print(f"   Reciente:  {'LONG' if trade_direction == 1 else 'SHORT'} @ ${trade_price:.2f}")
                print(f"   Diferencia: {price_diff_pct:.2f}% (threshold: {self.price_threshold_pct}%)")
                return True
        
        return False
    
    def _cleanup_old_trades(self):
        """Elimina trades fuera de la ventana de tiempo"""
        cutoff_time = datetime.now() - timedelta(minutes=self.time_window_minutes)
        self.recent_trades = [
            (ts, direction, price) 
            for ts, direction, price in self.recent_trades 
            if ts > cutoff_time
        ]
    
    def clear(self):
        """Limpia todos los trades registrados"""
        self.recent_trades = []
    
    def get_recent_count(self) -> int:
        """Retorna el número de trades recientes"""
        self._cleanup_old_trades()
        return len(self.recent_trades)
    
    def get_recent_trades_info(self) -> List[dict]:
        """
        Retorna información de trades recientes
        
        Returns:
            Lista de dicts con info de cada trade
        """
        self._cleanup_old_trades()
        
        return [
            {
                'timestamp': ts.strftime('%Y-%m-%d %H:%M:%S'),
                'direction': 'LONG' if direction == 1 else 'SHORT',
                'price': price,
                'minutes_ago': (datetime.now() - ts).total_seconds() / 60
            }
            for ts, direction, price in self.recent_trades
        ]

    # def calculate_dynamic_thresholds(self, indicators, direction, base_long=50, base_short=50):
    #     """
    #     Calcula thresholds dinámicos más simples y efectivos
        
    #     Args:
    #         indicators: Dict con valores de indicadores
    #         direction: 1 (LONG) o -1 (SHORT)
    #         base_long: Threshold base para LONG
    #         base_short: Threshold base para SHORT
            
    #     Returns:
    #         tuple: (short_threshold, long_threshold, adjustments_dict)
    #     """
    #     direction = self._convert_direction(direction)
        
    #     # Valores por defecto
    #     long_threshold = base_long
    #     short_threshold = base_short
        
    #     # Obtener indicadores clave
    #     atr = indicators.get('atr', 50)
    #     bullish_signal = indicators.get('bullish_signal_active', 0)
    #     bearish_signal = indicators.get('bearish_signal_active', 0)
    #     rsi = indicators.get('rsi', 50)
        
    #     # ============================================
    #     # AJUSTES PARA LONG
    #     # ============================================
    #     if direction == 'long':
    #         # Bonificaciones (reducir threshold = más fácil entrar)
    #         if bullish_signal == 1:
    #             long_threshold -= 20  # Señal alcista fuerte
            
    #         if rsi < 40:
    #             long_threshold -= 15  # RSI bajo = sobreventa
            
    #         if atr > 50:
    #             long_threshold -= 10  # Alta volatilidad = oportunidad
            
    #         # Penalizaciones (aumentar threshold = más difícil entrar)
    #         if bearish_signal == 1:
    #             long_threshold += 30  # Señal bajista activa
            
    #         if rsi > 70:
    #             long_threshold += 20  # RSI alto = sobrecompra
            
    #         if atr < 30:
    #             long_threshold += 15  # Baja volatilidad = poco movimiento
        
    #     # ============================================
    #     # AJUSTES PARA SHORT
    #     # ============================================
    #     elif direction == 'short':
    #         # Bonificaciones
    #         if bearish_signal == 1:
    #             short_threshold -= 20
            
    #         if rsi > 60:
    #             short_threshold -= 15
            
    #         if atr > 50:
    #             short_threshold -= 10
            
    #         # Penalizaciones
    #         if bullish_signal == 1:
    #             short_threshold += 30
            
    #         if rsi < 30:
    #             short_threshold += 20
            
    #         if atr < 30:
    #             short_threshold += 15
        
    #     # Límites mínimos y máximos
    #     long_threshold = max(5, min(long_threshold, 150))  # Entre 5 y 150
    #     short_threshold = max(5, min(short_threshold, 150))
        
    #     adjustments = {
    #         'direction': direction,
    #         'base_long': base_long,
    #         'base_short': base_short,
    #         'final_long': long_threshold,
    #         'final_short': short_threshold,
    #         'atr': atr,
    #         'rsi': rsi,
    #         'bullish_signal': bullish_signal,
    #         'bearish_signal': bearish_signal
    #     }
        
    #     return short_threshold, long_threshold, adjustments