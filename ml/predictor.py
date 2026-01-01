# ml/predictor.py
import pickle
import re
import time
import pandas as pd
import numpy as np
from typing import Dict, Optional


class MLPredictor:
    """Predictor unificado para todos los modelos ML del backtester"""
    
    def __init__(
        self,
        model_path: str,
        confidence_threshold: float = 0.5,
        tp_model_path: Optional[str] = None,
        tp_threshold: float = 0.5,
        extend_model_path: Optional[str] = None,
        extend_threshold: float = 0.5,
        early_exit_model_path: Optional[str] = None,
        early_exit_threshold: float = 0.5
    ):
        # Entry Model
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.feature_columns = None
        self._load_entry_model()
        
        # TP Model
        self.tp_model_path = tp_model_path
        self.tp_threshold = tp_threshold
        self.tp_model = None
        self.tp_feature_columns = None
        self.has_tp_model = False
        if tp_model_path:
            self._load_tp_model()
        
        # Extend Model
        self.extend_model_path = extend_model_path
        self.extend_threshold = extend_threshold
        self.extend_model = None
        self.extend_feature_columns = None
        self.has_extend_model = False
        if extend_model_path:
            self._load_extend_model()
        
        # Early-Exit Model
        self.early_exit_model_path = early_exit_model_path
        self.early_exit_threshold = early_exit_threshold
        self.early_exit_model = None
        self.early_exit_features = None
        self.early_exit_scaler = None
        self.has_early_exit_model = False
        if early_exit_model_path:
            self._load_early_exit_model()
    
    # ==================== MODEL LOADING ====================
    
    def _load_entry_model(self):
        """Carga Entry Model"""
        try:
            with open(self.model_path, 'rb') as f:
                model_pkg = pickle.load(f)
            
            if isinstance(model_pkg, dict):
                self.model = model_pkg['model']
                self.feature_columns = model_pkg['features']
            elif isinstance(model_pkg, tuple):
                self.model, self.feature_columns = model_pkg[0], model_pkg[1]
            else:
                raise ValueError(f"Formato Entry Model desconocido: {type(model_pkg)}")
            
            print(f"✅ Entry Model: {len(self.feature_columns)} features")
            
        except Exception as e:
            print(f"❌ Error cargando Entry Model: {e}")
            raise
    
    def _load_tp_model(self):
        """Carga TP Model"""
        try:
            with open(self.tp_model_path, 'rb') as f:
                tp_pkg = pickle.load(f)
            
            if isinstance(tp_pkg, dict):
                self.tp_model = tp_pkg['model']
                self.tp_feature_columns = tp_pkg['features']
            elif isinstance(tp_pkg, tuple):
                self.tp_model, self.tp_feature_columns = tp_pkg[0], tp_pkg[1]
            else:
                raise ValueError(f"Formato TP Model desconocido: {type(tp_pkg)}")
            
            #self.has_tp_model = True
            print(f"✅ TP Model: {len(self.tp_feature_columns)} features")
            
        except Exception as e:
            print(f"⚠️ Error TP Model: {e}")
            self.has_tp_model = False
    
    def _load_extend_model(self):
        """Carga Extension Model"""
        try:
            with open(self.extend_model_path, 'rb') as f:
                extend_pkg = pickle.load(f)
            
            if isinstance(extend_pkg, dict):
                self.extend_model = extend_pkg['model']
                self.extend_feature_columns = extend_pkg['features']
            elif isinstance(extend_pkg, tuple):
                self.extend_model, self.extend_feature_columns = extend_pkg[0], extend_pkg[1]
            else:
                raise ValueError(f"Formato Extension Model desconocido: {type(extend_pkg)}")
            
            self.has_extend_model = True
            print(f"✅ Extension Model: {len(self.extend_feature_columns)} features")
            
        except Exception as e:
            print(f"⚠️ Error Extension Model: {e}")
            self.has_extend_model = False
    
    def _load_early_exit_model(self):
        """Carga Early-Exit Model con workaround para config class"""
        try:
            with open(self.early_exit_model_path, 'rb') as f:
                early_pkg = pickle.load(f)
            
            if isinstance(early_pkg, dict):
                self.early_exit_model = early_pkg['model']
                self.early_exit_features = early_pkg['features']
                self.early_exit_scaler = early_pkg.get('scaler')
            elif isinstance(early_pkg, tuple):
                self.early_exit_model, self.early_exit_features, self.early_exit_scaler = early_pkg
            else:
                raise ValueError(f"Formato Early-Exit Model desconocido: {type(early_pkg)}")
            
            self.has_early_exit_model = True
            print(f"✅ Early-Exit Model: {len(self.early_exit_features)} features")
            
        except AttributeError as e:
            error_msg = str(e)
            
            # Detectar qué clase falta
            if "EarlyExitModelConfig" in error_msg or "ImprovedSLConfig" in error_msg:
                print(f"⚠️ Modelo con config class, usando workaround...")
                
                # Crear clases dummy
                import sys
                
                class DummyConfig:
                    pass
                
                # Agregar ambas posibles clases
                sys.modules['__main__'].EarlyExitModelConfig = DummyConfig
                sys.modules['__main__'].ImprovedSLConfig = DummyConfig
                
                # Reintentar
                with open(self.early_exit_model_path, 'rb') as f:
                    early_pkg = pickle.load(f)
                
                self.early_exit_model = early_pkg['model']
                self.early_exit_features = early_pkg['features']
                self.early_exit_scaler = early_pkg.get('scaler')
                self.has_early_exit_model = True
                
                print(f"✅ Early-Exit Model (workaround): {len(self.early_exit_features)} features")
            else:
                raise
                
        except Exception as e:
            print(f"⚠️ Error Early-Exit Model: {e}")
            self.has_early_exit_model = False
    
    # ==================== UTILITIES ====================
    
    def _clean_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        """Limpia nombres de columnas"""
        clean_cols = {}
        for col in df.columns:
            clean_name = re.sub(r'[^A-Za-z0-9_]', '_', str(col))
            clean_name = re.sub(r'_+', '_', clean_name)
            clean_name = clean_name.strip('_')
            clean_cols[col] = clean_name
        return df.rename(columns=clean_cols)
    
    # ==================== ENTRY MODEL PREDICTION ====================
    
    def predict(self, df_candle: pd.DataFrame) -> Dict:
        """Predicción Entry Model (con o sin TP Model)"""
        if self.has_tp_model:
            return self._predict_two_stage(df_candle)
        else:
            return self._predict_entry_only(df_candle)
    
    def _predict_entry_only(self, df_candle: pd.DataFrame) -> Dict:
        """Predicción solo con Entry Model"""
        
        # Verificar features faltantes
        missing_features = [f for f in self.feature_columns if f not in df_candle.columns]
        
        if missing_features:
            missing_str = ", ".join(missing_features[:3])
            if len(missing_features) > 3:
                missing_str += f" (y {len(missing_features)-3} más)"
            
            return {
                'should_trade': False,
                'confidence': 0.0,
                'predicted_class': 'ERROR',
                'reason': f'Faltan features: {missing_str}',
                'error': True
            }
        
        # Limpiar y seleccionar features
        df_clean = self._clean_column_names(df_candle)
        
        try:
            X = df_clean[self.feature_columns]
        except KeyError as e:
            return {
                'should_trade': False,
                'confidence': 0.0,
                'predicted_class': 'ERROR',
                'reason': f'Error features: {str(e)}',
                'error': True
            }
        
        # Verificar NaN
        if X.isna().any().any():
            nan_cols = X.columns[X.isna().any()].tolist()
            return {
                'should_trade': False,
                'confidence': 0.0,
                'predicted_class': 'ERROR',
                'reason': f'NaN en: {nan_cols}',
                'error': True
            }
        
        # Predecir
        probabilities = self.model.predict_proba(X)[0]
        prob_sl = float(probabilities[0])
        prob_tp = float(probabilities[1])
        
        # Decisión
        should_trade = prob_tp >= self.confidence_threshold
        predicted_class = 'TP' if should_trade else 'SL'
        
        reason = f"Entry: {predicted_class} ({prob_tp:.1%})"
        
        return {
            'should_trade': should_trade,
            'confidence': prob_tp,
            'predicted_class': predicted_class,
            'probabilities': {'P(SL)': prob_sl, 'P(TP)': prob_tp},
            'reason': reason,
            'threshold': self.confidence_threshold,
            'error': False
        }
    
    def _predict_two_stage(self, df_candle: pd.DataFrame) -> Dict:
        """Predicción con Entry + TP Model"""
        
        # Stage 1: Entry Model
        entry_result = self._predict_entry_only(df_candle)
        
        if not entry_result['should_trade'] or entry_result.get('error', False):
            return entry_result
        
        # Stage 2: TP Model
        try:
            missing_tp = [f for f in self.tp_feature_columns if f not in df_candle.columns]
            
            if missing_tp:
                entry_result['reason'] += f" | TP: faltan features"
                entry_result['tp_probability'] = 0.5
                entry_result['tp_decision'] = True
                return entry_result
            
            df_clean = self._clean_column_names(df_candle)
            X_tp = df_clean[self.tp_feature_columns]
            
            if X_tp.isna().any().any():
                entry_result['reason'] += f" | TP: NaN detectados"
                entry_result['tp_probability'] = 0.5
                entry_result['tp_decision'] = True
                return entry_result
            
            # Predecir TP
            tp_probs = self.tp_model.predict_proba(X_tp)[0]
            tp_proba = float(tp_probs[1])
            tp_decision = tp_proba >= self.tp_threshold
            
            # Combinar
            final_decision = entry_result['should_trade'] and tp_decision
            
            return {
                'should_trade': final_decision,
                'confidence': entry_result['confidence'],
                'predicted_class': entry_result['predicted_class'],
                'probabilities': entry_result['probabilities'],
                'tp_probability': tp_proba,
                'tp_decision': tp_decision,
                'tp_threshold': self.tp_threshold,
                'reason': f"{entry_result['reason']} | TP: {tp_proba:.1%} ({'✅' if tp_decision else '❌'})",
                'threshold': self.confidence_threshold,
                'error': False,
                'two_stage': True
            }
            
        except Exception as e:
            entry_result['reason'] += f" | TP error: {str(e)[:30]}"
            entry_result['tp_probability'] = 0.5
            entry_result['tp_decision'] = True
            return entry_result
    
    # ==================== EARLY-EXIT MODEL ====================
    
    def predict_early_exit(self, trade_candles_df, entry_price, tp_price, sl_price):
        """SL Detector: Cierra si alta probabilidad de SL"""
        
        if not self.has_early_exit_model:
            return {'should_close': False, 'confidence': 0.0, 'reason': 'no_model'}
        
        if len(trade_candles_df) < 3:
            return {'should_close': False, 'confidence': 0.0, 'reason': 'insufficient_data'}
        
        try:
            # Calcular features (ahora con 20 features mejoradas)
            features = self._calculate_early_exit_features(
                trade_candles_df, entry_price, tp_price, sl_price
            )
            
            if features is None:
                return {'should_close': False, 'confidence': 0.0, 'reason': 'feature_error'}
            
            # Preparar
            feature_values = [features.get(f, 0.0) for f in self.early_exit_features]
            X = pd.DataFrame([feature_values], columns=self.early_exit_features)
            
            if self.early_exit_scaler:
                X_scaled = self.early_exit_scaler.transform(X)
                X = pd.DataFrame(X_scaled, columns=self.early_exit_features)
            
            # Predecir
            proba = self.early_exit_model.predict_proba(X)[0]
            prob_sl = proba[1]  # Probabilidad de ir a SL (target=1)
            
            # ========== DECISIÓN: Cerrar si prob_SL >= threshold ==========
            should_close = prob_sl >= self.early_exit_threshold  # 0.586
            
            reason = f'sl_prob_{prob_sl:.3f}_{"close" if should_close else "continue"}'
            
            return {
                'should_close': should_close,
                'confidence': prob_sl,
                'reason': reason
            }
            
        except Exception as e:
            print(f"⚠️ Error SL Detector: {e}")
            return {'should_close': False, 'confidence': 0.0, 'reason': 'error'}
    
    def _calculate_early_exit_features(self, trade_candles, entry_price, tp_price, sl_price):
        """Calcula las 20 features mejoradas del SL Detector"""
        
        if len(trade_candles) < 3:
            return None
        
        # Solo primeros 3 minutos
        early_data = trade_candles.iloc[:3].copy()
        
        # Extraer entry_time si está disponible
        entry_time = None
        if 'timestamp' in early_data.columns:
            entry_time = early_data.iloc[0]['timestamp']
        
        try:
            features = {}
            current_price = early_data.iloc[-1]['close']
            current_high = early_data.iloc[-1]['high']
            current_low = early_data.iloc[-1]['low']
            
            # ========== 1. DISTANCIA Y POSICIÓN ==========
            features['distance_to_sl_pct'] = abs(sl_price - current_price) / current_price * 100
            features['distance_to_entry_pct'] = abs(current_price - entry_price) / entry_price * 100
            
            if current_high != current_low:
                features['price_position_in_range'] = (current_price - current_low) / (current_high - current_low)
            else:
                features['price_position_in_range'] = 0.5
            
            # ========== 2. MOMENTUM Y DIRECCIÓN ==========
            price_change = (current_price - entry_price) / entry_price * 100
            features['momentum_towards_sl'] = max(0, price_change)
            
            if len(early_data) >= 3:
                momentum_3min = (current_price - early_data.iloc[0]['close']) / early_data.iloc[0]['close'] * 100
                features['momentum_3min'] = momentum_3min
                
                # Fuerza de tendencia (R²)
                x = np.arange(len(early_data))
                y = early_data['close'].values
                slope, intercept = np.polyfit(x, y, 1)
                y_pred = slope * x + intercept
                ss_res = np.sum((y - y_pred) ** 2)
                ss_tot = np.sum((y - np.mean(y)) ** 2)
                features['trend_strength'] = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
                
                # Señales de reversión
                highs = early_data['high'].values
                lows = early_data['low'].values
                higher_highs = sum(highs[i] > highs[i-1] for i in range(1, len(highs)))
                higher_lows = sum(lows[i] > lows[i-1] for i in range(1, len(lows)))
                features['reversal_signals'] = higher_highs + higher_lows
            else:
                features['momentum_3min'] = 0
                features['trend_strength'] = 0
                features['reversal_signals'] = 0
            
            # ========== 3. VOLATILIDAD Y RIESGO ==========
            returns = early_data['close'].pct_change().dropna()
            features['volatility_3min'] = returns.std() * 100 if len(returns) > 0 else 0
            
            prices = early_data['close'].values
            drawdowns = (prices - entry_price) / entry_price * 100
            features['max_drawdown_pct'] = drawdowns.max()
            features['current_drawdown_pct'] = drawdowns[-1]
            
            # Risk/Reward
            current_risk = abs(sl_price - current_price) / current_price * 100
            current_reward = abs(tp_price - current_price) / current_price * 100
            features['risk_reward_current'] = current_risk / current_reward if current_reward > 0 else 10
            
            # ========== 4. VOLUMEN ==========
            bullish_candles = early_data[early_data['close'] > early_data['open']]
            total_volume = early_data['volume'].sum()
            features['volume_ratio_bullish'] = bullish_candles['volume'].sum() / total_volume if total_volume > 0 else 0
            
            avg_volume = early_data['volume'].mean()
            max_volume = early_data['volume'].max()
            features['volume_spike_ratio'] = max_volume / avg_volume if avg_volume > 0 else 1
            
            if len(early_data) >= 2:
                volume_trend = (early_data.iloc[-1]['volume'] - early_data.iloc[0]['volume']) / early_data.iloc[0]['volume']
                features['volume_trend'] = volume_trend
            else:
                features['volume_trend'] = 0
            
            # ========== 5. PRICE ACTION ==========
            pattern_score = 0
            wick_ratios = []
            body_ratios = []
            
            for i in range(len(early_data)):
                candle = early_data.iloc[i]
                open_price = candle['open']
                close_price = candle['close']
                high_price = candle['high']
                low_price = candle['low']
                
                body_size = abs(close_price - open_price)
                total_range = high_price - low_price
                
                if total_range > 0:
                    upper_wick = high_price - max(open_price, close_price)
                    wick_ratio = upper_wick / total_range
                    wick_ratios.append(wick_ratio)
                    
                    body_ratio = body_size / total_range
                    body_ratios.append(body_ratio)
                
                # Patrones
                if close_price > open_price and body_size > total_range * 0.7:
                    pattern_score += 2
                elif body_size < total_range * 0.1:
                    pattern_score -= 1
                elif total_range > 0 and (high_price - max(open_price, close_price)) > body_size * 2:
                    pattern_score -= 2
            
            features['candle_pattern_score'] = pattern_score
            features['wick_ratio_avg'] = np.mean(wick_ratios) if wick_ratios else 0
            features['body_size_ratio'] = np.mean(body_ratios) if body_ratios else 0
            
            # ========== 6. TEMPORAL ==========
            features['time_since_entry_min'] = len(early_data)
            
            if entry_time is not None:
                try:
                    hour = pd.to_datetime(entry_time).hour
                    if (0 <= hour < 4) or (12 <= hour < 16):
                        features['best_time_of_day'] = 1
                    else:
                        features['best_time_of_day'] = 0
                except:
                    features['best_time_of_day'] = 0.5
            else:
                features['best_time_of_day'] = 0.5
            
            # ========== 7. MARKET CONTEXT ==========
            if features['volatility_3min'] > 0.2:
                features['market_condition'] = 2
            elif features['volatility_3min'] < 0.05:
                features['market_condition'] = 0
            else:
                features['market_condition'] = 1
            
            if len(early_data) >= 5:
                recent_high = early_data['high'].max()
                recent_low = early_data['low'].min()
                
                dist_to_resistance = abs(recent_high - current_price) / current_price * 100
                dist_to_support = abs(current_price - recent_low) / current_price * 100
                
                features['support_resistance_distance'] = min(dist_to_resistance, dist_to_support)
            else:
                features['support_resistance_distance'] = 0
            
            return features
            
        except Exception as e:
            print(f"⚠️ Error calculando features SL Detector: {e}")
            return None
    # ==================== EXTENSION MODEL ====================
    
    def predict_extension(self, df_candle: pd.DataFrame) -> Dict:
        """Predicción Extension Model"""
        
        if not self.has_extend_model:
            return {
                'should_extend': True,
                'extend_probability': 0.5,
                'reason': 'Extension model not loaded',
                'error': True
            }
        
        try:
            # Verificar features
            missing = [f for f in self.extend_feature_columns if f not in df_candle.columns]
            
            if missing:
                missing_str = ", ".join(missing[:3])
                if len(missing) > 3:
                    missing_str += f" (y {len(missing)-3} más)"
                
                return {
                    'should_extend': True,
                    'extend_probability': 0.5,
                    'reason': f'Missing: {missing_str}',
                    'error': True
                }
            
            # Limpiar y seleccionar
            df_clean = self._clean_column_names(df_candle)
            X = df_clean[self.extend_feature_columns]
            
            # Verificar NaN
            if X.isna().any().any():
                nan_cols = X.columns[X.isna().any()].tolist()
                return {
                    'should_extend': True,
                    'extend_probability': 0.5,
                    'reason': f'NaN en: {nan_cols}',
                    'error': True
                }
            
            # Predecir
            probabilities = self.extend_model.predict_proba(X)[0]
            extend_proba = float(probabilities[1])
            should_extend = extend_proba >= self.extend_threshold
            
            reason = f"Extension: {extend_proba:.1%} ({'✅' if should_extend else '❌'})"
            
            return {
                'should_extend': should_extend,
                'extend_probability': extend_proba,
                'threshold': self.extend_threshold,
                'reason': reason,
                'predicted_class': 'EXTEND' if should_extend else 'CLOSE',
                'error': False
            }
            
        except Exception as e:
            print(f"⚠️ Extension error: {e}")
            return {
                'should_extend': True,
                'extend_probability': 0.5,
                'reason': f'Error: {str(e)[:30]}',
                'error': True
            }