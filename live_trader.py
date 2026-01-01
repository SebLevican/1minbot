# live_trader.py
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
import sys
import os

# Importar módulos del backtest
from get_data import get_latest_klines
from state_manager import TradingStateManager
from domain import TradeDirection, TradeStatus
from ml_predictor_dual import MLPredictorDual  # Usar el predictor dual
from ml_predictions_manager import MLPredictionsManager  # ⭐ NUEVO
import config

# Importar funciones de trading desde sus archivos originales
try:
    from indicators_test import (
        check_trade_entry_1min_strategy as check_trade_entry,
        calculate_signal_score,
        check_trade_exit,
        should_close_remaining_partial
    )
    from trade_utils import manage_open_trade
    from correlation_manager import CorrelationManager
except ImportError as e:
    print(f"❌ Error importando funciones de trading: {e}")
    print("Asegúrate de tener estos archivos:")
    print("  - indicators_test.py")
    print("  - trade_utils.py")
    print("  - correlation_manager.py")
    sys.exit(1)


class LiveTrader:
    """Gestiona el trading en vivo usando la lógica del backtest"""
    
    def __init__(self, state_manager: TradingStateManager):
        self.state = state_manager
        self.correlation = CorrelationManager()
        
        # Contadores de pivotes (como en el backtest)
        self.support_touch_count = 0
        self.resistance_touch_count = 0
        self.support_touched_index = -100
        self.resistance_touched_index = -100
        
        # ⭐ Inicializar ML Predictions Manager
        self.ml_predictions = MLPredictionsManager(predictions_file='data/ml_predictions_log.csv')
        
        # ✅ Inicializar ML Predictor con modelos separados
        self.ml_predictor = None
        if config.USE_ML:
            try:
                self.ml_predictor = MLPredictorDual(
                    model_long_path=config.ML_MODEL_LONG_PATH,
                    model_short_path=config.ML_MODEL_SHORT_PATH,
                    confidence_threshold_long=config.ML_CONFIDENCE_THRESHOLD_LONG,    # ⭐ Separado
                    confidence_threshold_short=config.ML_CONFIDENCE_THRESHOLD_SHORT,  # ⭐ Separado
                    tp_model_long_path=config.TP_MODEL_LONG_PATH if config.USE_TP_MODEL else None,
                    tp_model_short_path=config.TP_MODEL_SHORT_PATH if config.USE_TP_MODEL else None,
                    tp_threshold_long=config.TP_CONFIDENCE_THRESHOLD_LONG,    # ⭐ Separado
                    tp_threshold_short=config.TP_CONFIDENCE_THRESHOLD_SHORT,  # ⭐ Separado
                    extend_model_long_path=config.EXTEND_MODEL_LONG_PATH if config.USE_EXTEND_MODEL else None,
                    extend_model_short_path=config.EXTEND_MODEL_SHORT_PATH if config.USE_EXTEND_MODEL else None,
                    extend_threshold_long=config.EXTEND_THRESHOLD_LONG,    # ⭐ Separado
                    extend_threshold_short=config.EXTEND_THRESHOLD_SHORT,  # ⭐ Separado
                    early_exit_model_path=config.EARLY_EXIT_MODEL_PATH if config.USE_EARLY_EXIT else None,
                    early_exit_threshold=config.EARLY_EXIT_THRESHOLD
                )
                

                print(f"🔍 Verificando predictores creados:")
                print(f"   - predictor_long: {'✅' if self.ml_predictor.predictor_long else '❌'}")
                print(f"   - predictor_short: {'✅' if self.ml_predictor.predictor_short else '❌'}")
                
                # Mostrar info de modelos cargados
                if self.ml_predictor:
                    model_info = self.ml_predictor.get_model_info()
                    print("📊 Modelos ML cargados:")
                    print(f"   - LONG: {'✅' if model_info['has_long_model'] else '❌'}")
                    print(f"   - SHORT: {'✅' if model_info['has_short_model'] else '❌'}")
                    if model_info['has_early_exit']:
                        print(f"   - Early Exit: ✅")
                
            except Exception as e:
                print(f"⚠️ Error inicializando ML Predictor: {e}")
                self.ml_predictor = None
    
    def initialize_data(self) -> Tuple[bool, str]:
        """
        Inicializa los datos al arrancar el bot
        - Si no existe el archivo: Descarga últimos 5 días
        - Si existe: Actualiza desde la última timestamp hasta ahora
        
        Returns:
            (success, message)
        """
        try:
            if not os.path.exists(config.DATA_FILE):
                print("📥 Archivo de datos no encontrado, descargando últimos 5 días...")
                
                # Calcular timestamp de hace 5 días
                from datetime import timedelta
                five_days_ago = datetime.now() - timedelta(days=5)
                five_days_ago_pd = pd.Timestamp(five_days_ago)
                
                # Usar get_latest_klines con timestamp de hace 5 días
                df = get_latest_klines(
                    last_timestamp_in_csv=five_days_ago_pd,
                    symbol='BTCUSDT',
                    interval='1m',  # Cambiado a 1 minuto
                    limit=1000
                )
                
                if df.empty:
                    return False, "❌ No se pudo descargar datos históricos"
                
                # Guardar
                df.to_csv(config.DATA_FILE, index=False)
                print(f"✅ Descargados {len(df)} velas (últimos 5 días)")
                
                return True, f"✅ Datos inicializados: {len(df)} velas"
            
            else:
                print("📊 Archivo de datos encontrado, actualizando...")
                
                # Leer datos existentes
                df_existing = pd.read_csv(config.DATA_FILE)
                
                # ⭐ LIMPIAR COLUMNAS DUPLICADAS
                df_existing = self._clean_duplicate_columns(df_existing)
                
                df_existing['timestamp'] = pd.to_datetime(df_existing['timestamp'])
                last_timestamp = df_existing['timestamp'].max()
                
                print(f"   Última vela: {last_timestamp}")
                
                # Calcular cuánto tiempo ha pasado
                time_diff = datetime.now() - last_timestamp.to_pydatetime()
                minutes_diff = int(time_diff.total_seconds() / 60)
                
                if minutes_diff <= 1:
                    print(f"   Datos al día (hace {minutes_diff} min)")
                    return True, f"✅ Datos actuales: {len(df_existing)} velas"
                
                print(f"   Descargando {minutes_diff} velas nuevas...")
                
                # Obtener datos nuevos desde última timestamp
                df_new = get_latest_klines(last_timestamp)
                
                if df_new.empty:
                    print("   No hay datos nuevos disponibles")
                    return True, f"✅ Datos actuales: {len(df_existing)} velas"
                
                # Filtrar duplicados
                df_new_filtered = df_new[df_new['timestamp'] > last_timestamp]
                
                if df_new_filtered.empty:
                    print("   No hay velas nuevas (sin duplicados)")
                    return True, f"✅ Datos actuales: {len(df_existing)} velas"
                
                # Concatenar
                df_updated = pd.concat([df_existing, df_new_filtered], ignore_index=True)
                
                # Mantener límite de filas (máximo 7200 = 5 días)
                max_rows = 7200
                if len(df_updated) > max_rows:
                    print(f"   Manteniendo límite de {max_rows} velas")
                    df_updated = df_updated.tail(max_rows).reset_index(drop=True)
                
                # Guardar
                df_updated.to_csv(config.DATA_FILE, index=False)
                
                print(f"✅ Agregadas {len(df_new_filtered)} velas nuevas")
                print(f"   Total: {len(df_updated)} velas")
                
                return True, f"✅ Datos actualizados: +{len(df_new_filtered)} velas (total: {len(df_updated)})"
                
        except Exception as e:
            import traceback
            error_msg = f"❌ Error inicializando datos: {str(e)}"
            print(error_msg)
            traceback.print_exc()
            return False, error_msg
    
    def initialize_all_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calcula TODOS los indicadores para el DF completo"""
        print(f"🎯 INICIALIZANDO INDICADORES")
        print(f"📊 Filas: {len(df)}")
        
        # Features ML
        all_features = set()
        if self.ml_predictor is not None:
            ml_features = self.ml_predictor.get_all_required_features()
            all_features.update(ml_features)
            print(f"📋 Features ML: {len(ml_features)}")
        
        # Features estrategia
        strategy_features = [
            'support_pivot', 'resistance_pivot', 'ema200', 'ema15', 'vwap',
            'atr', 'rsi', 'price_above_vwap', 'price_below_vwap',
            'crosses_above_ema', 'crosses_below_ema', 'target_direction'
        ]
        all_features.update(strategy_features)
        
        print(f"🔧 Total: {len(all_features)} features")
        
        # Calcular TODO
        from indicator_pool import calculate_required_indicators
        df = calculate_required_indicators(df, list(all_features))
        
        # Adicionales
        from indicators_test import add_indicators, determine_trade_signal
        df = add_indicators(df)
        df = determine_trade_signal(df)
        
        # Limpiar duplicados
        df = self._clean_duplicate_columns(df)
        
        print(f"✅ Indicadores calculados")
        return df

    def process_new_candle(self, df: pd.DataFrame, new_candle_index: int) -> pd.DataFrame:
        """Procesa nueva vela - recalcula en DF completo"""
        print(f"🔧 Nueva vela {new_candle_index}")
        
        # Features necesarias
        all_features = set()
        if self.ml_predictor is not None:
            all_features.update(self.ml_predictor.get_all_required_features())
        
        all_features.update([
            'support_pivot', 'resistance_pivot', 'ema200', 'ema15', 'vwap',
            'atr', 'rsi', 'price_above_vwap', 'price_below_vwap',
            'crosses_above_ema', 'crosses_below_ema', 'target_direction'
        ])
        
        # Recalcular (indicator_pool solo calcula lo faltante)
        from indicator_pool import calculate_required_indicators
        df = calculate_required_indicators(df, list(all_features))
        
        # Adicionales
        from indicators_test import add_indicators, determine_trade_signal
        df = add_indicators(df)
        df = determine_trade_signal(df)
        
        print(f"✅ Vela procesada")
        return df

    def _clean_duplicate_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Limpia columnas duplicadas que pandas genera con sufijos .1, .2, etc.
        Mantiene solo la columna original (sin sufijo).
        
        Args:
            df: DataFrame con posibles columnas duplicadas
            
        Returns:
            DataFrame con columnas limpias
        """
        # Identificar columnas duplicadas (con sufijos .1, .2, .3, etc)
        duplicate_cols = []
        base_cols = set()
        
        for col in df.columns:
            # Verificar si la columna tiene sufijo .N
            if '.' in col:
                base_name = col.rsplit('.', 1)[0]  # Nombre sin sufijo
                suffix = col.rsplit('.', 1)[1]      # El sufijo
                
                # Verificar si el sufijo es un número
                if suffix.isdigit():
                    duplicate_cols.append(col)
                    base_cols.add(base_name)
        
        if duplicate_cols:
            print(f"🧹 Limpiando {len(duplicate_cols)} columnas duplicadas...")
            print(f"   Columnas base afectadas: {sorted(list(base_cols)[:5])}...")
            
            # Eliminar columnas duplicadas
            df = df.drop(columns=duplicate_cols)
            
            print(f"✅ Columnas duplicadas eliminadas")
        
        return df
    
    def _log_ml_prediction(
        self,
        timestamp,
        direction: str,
        entry_price: float,
        should_trade: bool,
        confidence: float,
        reason: str,
        signal_score: float,
        row_data: dict = None  # ⭐ NUEVO: datos completos de la vela
    ):
        """
        Guarda log de predicciones ML usando MLPredictionsManager
        
        Args:
            timestamp: Timestamp de la vela
            direction: LONG o SHORT
            entry_price: Precio de entrada propuesto
            should_trade: Si ML aprueba el trade
            confidence: Probabilidad ML
            reason: Razón de la decisión
            signal_score: Score de la señal
            row_data: Dict con datos completos de la vela (opcional)
        """
        try:
            # Determinar threshold usado
            threshold_used = (config.ML_CONFIDENCE_THRESHOLD_LONG if direction == "LONG" 
                             else config.ML_CONFIDENCE_THRESHOLD_SHORT)
            
            # Preparar candle_data (usar row_data si está disponible)
            if row_data:
                candle_data = {
                    'close': row_data.get('close', entry_price),
                    'ema_fast': row_data.get('ema15', row_data.get('ema12', 0.0)),
                    'ema_slow': row_data.get('ema50', row_data.get('ema100', 0.0)),
                    'rsi': row_data.get('rsi', 0.0),
                    'volume': row_data.get('volume', 0.0),
                }
                
                # Preparar features limitadas (primeras 50 columnas más relevantes)
                features = {}
                feature_keys = [k for k in row_data.keys() if k not in ['timestamp', 'open_time']][:50]
                for key in feature_keys:
                    try:
                        features[key] = float(row_data[key])
                    except:
                        pass
            else:
                # Fallback si no hay row_data
                candle_data = {
                    'close': entry_price,
                    'ema_fast': 0.0,
                    'ema_slow': 0.0,
                    'rsi': 0.0,
                    'volume': 0.0,
                }
                features = {}
            
            # Determinar path del modelo
            model_path = (config.ML_MODEL_LONG_PATH if direction == "LONG" 
                         else config.ML_MODEL_SHORT_PATH)
            
            # Crear notas informativas
            notes = f"Score: {signal_score:.2f} | Reason: {reason}"
            
            # Guardar usando el nuevo manager
            self.ml_predictions.log_prediction(
                timestamp=pd.to_datetime(timestamp),
                direction=direction,
                probability=confidence if confidence is not None else 0.0,
                threshold_used=threshold_used,
                signal_generated=should_trade,
                candle_data=candle_data,
                features=features,
                model_path=model_path,
                notes=notes
            )
            
        except Exception as e:
            print(f"⚠️ Error en _log_ml_prediction: {e}")
            # Fallback al método antiguo si falla
            import csv
            from pathlib import Path
            
            log_file = Path("ml_predictions_fallback.csv")
            
            if not log_file.exists():
                with open(log_file, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        'timestamp', 'direction', 'entry_price', 'should_trade',
                        'confidence', 'reason', 'signal_score', 'logged_at', 'error'
                    ])
            
            with open(log_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    str(timestamp), direction, f"{entry_price:.2f}", should_trade,
                    f"{confidence:.4f}" if confidence is not None else "N/A",
                    reason, f"{signal_score:.2f}",
                    datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    str(e)[:100]
                ])
    
    def update_data(self) -> Tuple[bool, str]:
        """
        Actualiza los datos incrementalmente (solo último minuto)
        Se ejecuta cada 60 segundos
        
        Returns:
            (success, message)
        """
        try:
            # Verificar que existe el archivo
            if not os.path.exists(config.DATA_FILE):
                return False, f"❌ Archivo {config.DATA_FILE} no encontrado. Ejecuta initialize_data() primero."
            
            # Cargar datos existentes
            df_existing = pd.read_csv(config.DATA_FILE)
            
            # ⭐ LIMPIAR COLUMNAS DUPLICADAS ANTES DE PROCESAR
            df_existing = self._clean_duplicate_columns(df_existing)
            
            df_existing['timestamp'] = pd.to_datetime(df_existing['timestamp'])
            last_timestamp = df_existing['timestamp'].max()
            
            # Obtener solo datos nuevos (último minuto)
            df_new = get_latest_klines(last_timestamp)
            
            if df_new.empty:
                # No hay datos nuevos disponibles
                return True, "✅ Sin datos nuevos"
            
            # Filtrar solo velas que sean más recientes que la última
            df_new_filtered = df_new[df_new['timestamp'] > last_timestamp]
            
            if df_new_filtered.empty:
                # No hay velas realmente nuevas (todo eran duplicados)
                return True, "✅ Sin velas nuevas"
            
            # Concatenar solo las velas nuevas
            df_updated = pd.concat([df_existing, df_new_filtered], ignore_index=True)
            
            # Mantener límite de filas (máximo 7200 velas = 5 días)
            max_rows = 7200
            if len(df_updated) > max_rows:
                # Eliminar las velas más antiguas
                rows_to_remove = len(df_updated) - max_rows
                df_updated = df_updated.tail(max_rows).reset_index(drop=True)
                print(f"🗑️ Eliminadas {rows_to_remove} velas antiguas (límite: {max_rows})")
            
            # Guardar solo si hay cambios
            df_updated.to_csv(config.DATA_FILE, index=False)
            
            self.state.update_last_data_update()
            
            new_count = len(df_new_filtered)
            return True, f"✅ +{new_count} vela{'s' if new_count > 1 else ''} (total: {len(df_updated)})"
            
        except Exception as e:
            import traceback
            error_msg = f"❌ Error actualizando datos: {str(e)}"
            print(error_msg)
            traceback.print_exc()
            return False, error_msg
    
    def check_for_signal(self, df: pd.DataFrame) -> Optional[Dict[str, Any]]:
        """
        Verifica si hay una nueva señal de trading
        Returns:
            Dict con datos de la señal o None
        """
        # Obtener últimas 2 velas
        if len(df) < 2:
            return None
        
        i = len(df) - 1
        row = df.iloc[i]
        previous_row = df.iloc[i-1]
        
        # Verificar condiciones de entrada
        should_enter, entry_price, sl, tp, be, original_sl, \
        updated_support_idx, updated_resistance_idx, \
        support_count, resistance_count, can_open = check_trade_entry(
            i, row, previous_row,
            self.support_touched_index,
            self.resistance_touched_index,
            support_series=df['support_pivot'],
            resistance_series=df['resistance_pivot'],
            df=df,
            support_touch_count=self.support_touch_count,
            resistance_touch_count=self.resistance_touch_count,
            logger=None
        )
        
        # Actualizar contadores
        self.support_touch_count = support_count
        self.resistance_touch_count = resistance_count
        self.support_touched_index = updated_support_idx
        self.resistance_touched_index = updated_resistance_idx
        
        if not should_enter:
            return None
        
        # Calcular score
        signal_score, individual_scores, _ = calculate_signal_score(
            df, i, row, logger=None
        )
        
        # Determinar dirección
        if row.price_below_vwap and row.crosses_above_ema:
            direction = TradeDirection.LONG
        elif row.price_above_vwap and row.crosses_below_ema:
            direction = TradeDirection.SHORT
        else:
            return None
        
        # Validar umbral
        row_data = {
            'regularBear': getattr(row, 'regularBear', False),
            'hiddenBull': getattr(row, 'hiddenBull', False),
            'close': row.close,
            'ema200': row.ema200,
            'atr': row.atr,
            'target_direction': row.target_direction,
            # ⭐ Agregar más campos para logging ML
            'timestamp': row.timestamp,
            'open': getattr(row, 'open', 0),
            'high': getattr(row, 'high', 0),
            'low': getattr(row, 'low', 0),
            'volume': getattr(row, 'volume', 0),
            'ema12': getattr(row, 'ema12', 0),
            'ema15': getattr(row, 'ema15', 0),
            'ema50': getattr(row, 'ema50', 0),
            'ema100': getattr(row, 'ema100', 0),
            'rsi': getattr(row, 'rsi', 0),
            'vwap': getattr(row, 'vwap', 0),
        }
        
        short_threshold, long_threshold, _ = self.correlation.calculate_dynamic_thresholds(
            indicators=row_data, 
            direction=row_data['target_direction']
        )
        
        threshold = long_threshold
        
        if abs(signal_score) < 1:
            return None
        
        # Calcular invalid_tp_level
        if direction == TradeDirection.LONG:
            invalid_tp = entry_price + 1.3 * abs(entry_price - sl)
        else:
            invalid_tp = entry_price - 1.3 * abs(entry_price - sl)
        
        # ✅ VALIDAR CON ML ANTES DE CREAR LA SEÑAL
        ml_approved = True
        ml_confidence = None
        ml_reason = None
        
        if config.USE_ML and self.ml_predictor is not None:
            # Verificar que existe modelo para esta dirección
            if not self.ml_predictor.has_model_for_direction(direction.value):
                direction_name = "LONG" if direction == TradeDirection.LONG else "SHORT"
                print(f"⚠️ No hay modelo ML para {direction_name}, rechazando señal")
                
                # ⭐ LOG ML PREDICTION (rechazado por falta de modelo)
                self._log_ml_prediction(
                    timestamp=row.timestamp,
                    direction=direction_name,
                    entry_price=entry_price,
                    should_trade=False,
                    confidence=0.0,
                    reason="no_model_available",
                    signal_score=signal_score,
                    row_data=row_data  # ⭐ AGREGAR row_data
                )
                return None
            
            # Preparar datos para predicción
            df_candle = df.iloc[i:i+1].copy()
            
            # Realizar predicción con el modelo correcto
            ml_result = self.ml_predictor.predict(df_candle, direction=direction.value)
            
            # Verificar resultado
            if ml_result.get('error', False):
                reason = ml_result.get('reason', 'unknown')
                print(f"❌ ML Error: {reason}")
                
                # ⭐ LOG ML PREDICTION (error)
                self._log_ml_prediction(
                    timestamp=row.timestamp,
                    direction=direction.name,
                    entry_price=entry_price,
                    should_trade=False,
                    confidence=0.0,
                    reason=f"error: {reason}",
                    signal_score=signal_score,
                    row_data=row_data  # ⭐ AGREGAR row_data
                )
                return None
            
            should_trade = ml_result.get('should_trade', False)
            ml_confidence = ml_result.get('confidence', None)
            ml_reason = ml_result.get('reason', 'unknown')
            
            if not should_trade:
                print(f"❌ ML rechazó señal {direction.name}:")
                print(f"   Confianza: {ml_confidence:.2%}")
                print(f"   Razón: {ml_reason}")
                
                # ⭐ LOG ML PREDICTION (rechazado)
                self._log_ml_prediction(
                    timestamp=row.timestamp,
                    direction=direction.name,
                    entry_price=entry_price,
                    should_trade=False,
                    confidence=ml_confidence,
                    reason=ml_reason,
                    signal_score=signal_score,
                    row_data=row_data  # ⭐ AGREGAR row_data
                )
                return None
            
            # ⭐ LOG ML PREDICTION (aprobado)
            self._log_ml_prediction(
                timestamp=row.timestamp,
                direction=direction.name,
                entry_price=entry_price,
                should_trade=True,
                confidence=ml_confidence,
                reason=ml_reason,
                signal_score=signal_score,
                row_data=row_data  # ⭐ AGREGAR row_data
            )
            
            print(f"✅ ML aprobó señal {direction.name}:")
            print(f"   Confianza: {ml_confidence:.2%}")
            print(f"   Razón: {ml_reason}")
        
        # Crear señal
        signal_data = {
            'direction': direction.value,
            'entry_price': float(entry_price),
            'stop_loss': float(sl),
            'take_profit': float(tp),
            'original_sl': float(original_sl),
            'invalid_tp_level': float(invalid_tp),
            'score': float(signal_score),
            'ml_confidence': float(ml_confidence) if ml_confidence else None,
            'index': i,
            'timestamp': str(df.iloc[i]['timestamp']),
            'candles_since_created': 0
        }
        
        return signal_data
    
    def check_signal_activation(self, df: pd.DataFrame, signal: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Verifica si una señal pendiente debe activarse
        Returns:
            (should_activate, reason)
        """
        i = len(df) - 1
        row = df.iloc[i]
        
        direction = TradeDirection(signal['direction'])
        
        # Verificar cruce de EMA
        can_activate = False
        if direction == TradeDirection.LONG and row.crosses_above_ema:
            can_activate = True
        elif direction == TradeDirection.SHORT and row.crosses_below_ema:
            can_activate = True
        
        if not can_activate:
            return False, "No cruza EMA"
        
        # Verificar slippage
        price_diff_pct = abs(row.close - signal['entry_price']) / signal['entry_price']
        if price_diff_pct > config.SLIPPAGE_LIMIT_PCT:
            return False, f"Slippage muy alto: {price_diff_pct*100:.2f}%"
        
        return True, None
    
    def check_signal_invalidation(self, df: pd.DataFrame, signal: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Verifica si una señal debe invalidarse
        Returns:
            (is_invalid, reason)
        """
        i = len(df) - 1
        row = df.iloc[i]
        
        direction = signal['direction']
        invalid_level = signal['invalid_tp_level']
        
        # Verificar si alcanzó el nivel inválido
        if direction == 1 and row.high >= invalid_level:
            return True, f"Alcanzó invalid TP level: {invalid_level:.2f}"
        elif direction == -1 and row.low <= invalid_level:
            return True, f"Alcanzó invalid TP level: {invalid_level:.2f}"
        
        # Verificar expiración (12 velas por defecto)
        signal['candles_since_created'] += 1
        if signal['candles_since_created'] > 12:
            return True, "Señal expirada (>12 velas)"
        
        return False, None
    
    def check_trade_status(self, df: pd.DataFrame, trade: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Verifica el estado de un trade activo
        Returns:
            (should_close, exit_data)
        """
        i = len(df) - 1
        row = df.iloc[i]
        
        direction = trade['direction']
        entry_price = trade['entry_price']
        stop_loss = trade.get('current_sl', trade['stop_loss'])  # Usar SL actualizado
        take_profit = trade['take_profit']
        original_tp = trade['take_profit']
        original_sl = trade['original_sl']
        entry_index = trade.get('entry_index', i - trade.get('candles_in_trade', 1))
        
        # Obtener flags de estado
        breakeven_triggered = trade.get('breakeven_triggered', False)
        partial_tp_achieved = trade.get('partial_tp_achieved', False)
        
        # Llamar a manage_open_trade
        trade_closed, partial_open, partial_price, partial_dir, \
        new_sl, breakeven_triggered, partial_tp, pnl, \
        exit_reason, exit_price = manage_open_trade(
            df,
            i,
            row,
            direction,
            entry_price,
            stop_loss,
            take_profit,
            None,
            check_trade_exit,
            None,  # logger
            original_tp,
            original_sl,
            entry_price,
            breakeven_triggered,
            partial_tp_achieved
        )
        
        # Actualizar SL si cambió
        if new_sl != stop_loss:
            trade['current_sl'] = float(new_sl)
        
        # Actualizar flags
        trade['breakeven_triggered'] = breakeven_triggered
        trade['partial_tp_achieved'] = partial_tp
        
        # Incrementar contador de velas en trade
        trade['candles_in_trade'] = trade.get('candles_in_trade', 0) + 1
        
        # Procesar partial TP
        if partial_open:
            trade['is_partial'] = True
            trade['partial_entry_price'] = entry_price  # Mantener entry original
            
            # Calcular PNL del partial cerrado
            if direction == 1:
                partial_pnl = (partial_price - entry_price) / entry_price
            else:
                partial_pnl = (entry_price - partial_price) / entry_price
            
            partial_pnl -= config.COMMISSION_RATE
            
            return False, {
                'partial_closed': True,
                'partial_pnl': partial_pnl,
                'partial_price': partial_price,
                'message': f"🎯 Partial TP alcanzado: 50% cerrado en {partial_price:.2f} (PnL: {partial_pnl*100:+.2f}%)"
            }
        
        # Si no cierra, retornar info de actualización
        if not trade_closed:
            # Calcular PNL actual
            if exit_price is None:
                exit_price = row.close
            
            if direction == 1:
                current_pnl = (exit_price - entry_price) / entry_price
            else:
                current_pnl = (entry_price - exit_price) / entry_price
            
            return False, {
                'current_pnl': current_pnl,
                'current_price': float(row.close),
                'sl_updated': new_sl != stop_loss
            }
        
        # Trade cerrado
        if exit_price is None:
            exit_price = row.close
        
        # Recategorizar razón de salida si es breakeven
        if exit_reason == 'stop_loss' and breakeven_triggered:
            if abs(exit_price - entry_price) < 1.0:
                exit_reason = 'breakeven'
        
        # Calcular PNL final
        if direction == 1:
            gross_pnl = (exit_price - entry_price) / entry_price
        else:
            gross_pnl = (entry_price - exit_price) / entry_price
        
        net_pnl = gross_pnl - config.COMMISSION_RATE
        
        exit_data = {
            'exit_price': float(exit_price),
            'exit_reason': exit_reason,
            'pnl_pct': float(net_pnl),
            'exit_timestamp': str(df.iloc[i]['timestamp'])
        }
        
        return True, exit_data
    
    def check_partial_trade_status(self, df: pd.DataFrame, trade: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Verifica el estado de un trade parcial
        Returns:
            (should_close, exit_data)
        """
        i = len(df) - 1
        row = df.iloc[i]
        
        direction = trade['direction']
        partial_entry = trade.get('partial_entry_price', trade['entry_price'])
        stop_loss = trade.get('current_sl', trade['stop_loss'])
        take_profit = trade['take_profit']
        
        # Llamar a should_close_remaining_partial
        result = should_close_remaining_partial(
            df,
            i,
            row,
            None,  # trade object (no lo tenemos aquí)
            direction,
            partial_entry,
            stop_loss,
            ml_predictor=None,
            use_extend_model=config.USE_EXTEND_MODEL
        )
        
        # Manejar resultado
        close_decision = False
        exit_reason = "unknown"
        exit_price = row.close
        
        if isinstance(result, tuple):
            close_decision, exit_reason, exit_price = result
            
            # Recategorizar como breakeven si aplica
            if exit_reason == 'partial_close':
                if direction == 1:
                    pnl_pct = (exit_price - partial_entry) / partial_entry
                else:
                    pnl_pct = (partial_entry - exit_price) / partial_entry
                
                if abs(pnl_pct) < 0.0001:
                    exit_reason = 'breakeven'
                    exit_price = trade['entry_price']
            
            elif exit_reason == 'stop_loss':
                if abs(stop_loss - trade['entry_price']) < 1.0:
                    exit_reason = 'breakeven'
                    exit_price = trade['entry_price']
            
            elif exit_reason == 'breakeven':
                exit_price = trade['entry_price']
        else:
            close_decision = result
        
        if not close_decision:
            return False, None
        
        # Calcular PNL final
        if direction == 1:
            gross_pnl = (exit_price - partial_entry) / partial_entry
        else:
            gross_pnl = (partial_entry - exit_price) / partial_entry
        
        net_pnl = gross_pnl - config.COMMISSION_RATE
        
        exit_data = {
            'exit_price': float(exit_price),
            'exit_reason': exit_reason,
            'pnl_pct': float(net_pnl),
            'exit_timestamp': str(df.iloc[i]['timestamp'])
        }
        
        return True, exit_data