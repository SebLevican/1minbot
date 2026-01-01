# ml/predictor.py
import pickle
import re
import time
import pandas as pd
from typing import Dict, Optional
import numpy as np

def safe_load_model(model_path):
    """Carga segura de modelos con handling de clases personalizadas"""
    try:
        with open(model_path, 'rb') as f:
            return pickle.load(f)
    except AttributeError as e:
        error_msg = str(e)
        
        # Crear clases placeholder dinámicamente
        import sys
        import re
        
        # Extraer nombre de clase faltante
        match = re.search(r"'([^']+)'", error_msg)
        if match:
            missing_class = match.group(1)
            
            # Si la clase no existe, crear placeholder
            if missing_class not in globals():
                print(f"🔧 Creando placeholder para clase: {missing_class}")
                
                # Definir clase placeholder dinámica
                placeholder = type(missing_class, (), {
                    '__init__': lambda self, **kwargs: None,
                    '__reduce__': lambda self: (type(self), ())
                })
                
                # Añadir a globals
                globals()[missing_class] = placeholder
        
        # Intentar cargar nuevamente
        try:
            with open(model_path, 'rb') as f:
                return pickle.load(f)
        except Exception as e2:
            print(f"❌ Error persistente al cargar {model_path}: {e2}")
            raise

# Añadir al inicio del archivo predictor.py
class EarlyExitPredictor:
    """Predictor especializado para Early-Exit Model"""
    
    def __init__(self, model_path: str, confidence_threshold: float = 0.5):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self._load_model()
    
    def _load_model(self):
        try:
            with open(self.model_path, 'rb') as f:
                model_package = pickle.load(f)
            
            if isinstance(model_package, dict):
                self.model = model_package['model']
                self.feature_columns = model_package['features']
                self.scaler = model_package.get('scaler')
                self.optimal_threshold = model_package.get('optimal_threshold', 0.5)
                self.config = model_package.get('config')
            else:
                raise ValueError(f"Formato modelo early-exit desconocido: {type(model_package)}")
                
            print(f"✅ Early-Exit Model cargado: {len(self.feature_columns)} features")
            print(f"   Threshold óptimo: {self.optimal_threshold}")
            
        except Exception as e:
            print(f"❌ Error cargando Early-Exit Model: {e}")
            raise
    
    def prepare_features(self, trade_data, current_price, entry_price, tp_price, sl_price):
        """Prepara features para predicción early-exit"""
        
        try:
            features = {}
            
            # Calcular profits para cada minuto (SHORT)
            profits = []
            for candle in trade_data:
                profit = (entry_price - candle['close']) / entry_price * 100
                profits.append(profit)
            
            profits = np.array(profits)
            
            # 1. Profit actual
            features['early_profit_pct'] = profits[-1] if len(profits) > 0 else 0
            
            # 2. Máximo profit alcanzado
            features['max_profit_early_pct'] = profits.max() if len(profits) > 0 else 0
            
            # 3. Mínimo profit
            features['min_profit_early_pct'] = profits.min() if len(profits) > 0 else 0
            
            # 4. Drawdown desde peak
            if features['max_profit_early_pct'] > 0:
                features['drawdown_from_peak_pct'] = (
                    (features['max_profit_early_pct'] - features['early_profit_pct']) 
                    / features['max_profit_early_pct'] * 100
                )
            else:
                features['drawdown_from_peak_pct'] = 0
            
            # 5. Volatilidad
            closes = [candle['close'] for candle in trade_data]
            returns = np.diff(closes) / closes[:-1]
            features['volatility_early'] = returns.std() * 100 if len(returns) > 0 else 0
            
            # 6. Trend slope
            if len(closes) > 1:
                x = np.arange(len(closes))
                y = np.array(closes)
                slope = np.polyfit(x, y, 1)[0]
                features['trend_slope_early'] = slope / entry_price * 100 if entry_price > 0 else 0
            else:
                features['trend_slope_early'] = 0
            
            # 7. Volume spike
            volumes = [candle['volume'] for candle in trade_data]
            avg_volume = np.mean(volumes) if volumes else 1
            max_volume = np.max(volumes) if volumes else 1
            features['volume_spike'] = max_volume / avg_volume if avg_volume > 0 else 1.0
            
            # 8. Distancia a TP restante
            features['distance_to_tp_remaining'] = abs((current_price - tp_price) / current_price * 100)
            
            # 9. Distancia a SL restante
            features['distance_to_sl_remaining'] = abs((sl_price - current_price) / current_price * 100)
            
            # 10. Profit velocity
            if len(profits) > 0:
                features['profit_velocity'] = (profits[-1] - profits[0]) / len(profits) if len(profits) > 0 else 0
            else:
                features['profit_velocity'] = 0
            
            # Crear DataFrame con las features
            feature_df = pd.DataFrame([features])
            
            # Mantener solo las features necesarias
            available_features = [f for f in self.feature_columns if f in feature_df.columns]
            missing_features = [f for f in self.feature_columns if f not in feature_df.columns]
            
            if missing_features:
                # Rellenar features faltantes con 0
                for f in missing_features:
                    feature_df[f] = 0
            
            # Reordenar features en el orden correcto
            X = feature_df[self.feature_columns]
            
            # Aplicar scaler si existe
            if self.scaler:
                X = self.scaler.transform(X)
            
            return X
            
        except Exception as e:
            print(f"⚠️ Error preparando features early-exit: {e}")
            return None
    
    def predict(self, trade_data, current_price, entry_price, tp_price, sl_price):
        """Predice si continuar o cerrar temprano"""
        
        X = self.prepare_features(trade_data, current_price, entry_price, tp_price, sl_price)
        
        if X is None:
            return {
                'should_continue': True,  # Por defecto continuar
                'confidence': 0.5,
                'predicted_class': 'ERROR',
                'reason': 'Error calculando features',
                'error': True
            }
        
        try:
            # Predecir probabilidades
            probabilities = self.model.predict_proba(X)[0]
            prob_continue = float(probabilities[1])  # Probabilidad de TP (continuar)
            
            # Usar threshold óptimo
            should_continue = prob_continue >= self.optimal_threshold
            decision = 'CONTINUE' if should_continue else 'CLOSE_EARLY'
            
            # Aplicar thresholds de decisión
            final_decision = True  # Por defecto continuar
            
            if prob_continue >= 0.70:  # HIGH confidence to continue
                final_decision = True
                confidence_level = 'HIGH'
            elif prob_continue <= 0.30:  # HIGH confidence to close
                final_decision = False
                confidence_level = 'HIGH'
            else:  # Medium confidence - use optimal threshold
                final_decision = should_continue
                confidence_level = 'MEDIUM'
            
            reason = f"Early-Exit: {prob_continue:.1%} ({decision}) - {confidence_level} confidence"
            
            return {
                'should_continue': final_decision,
                'confidence': prob_continue,
                'predicted_class': decision,
                'prob_continue': prob_continue,
                'prob_close_early': 1 - prob_continue,
                'reason': reason,
                'threshold_used': self.optimal_threshold,
                'error': False
            }
            
        except Exception as e:
            print(f"⚠️ Error predicción early-exit: {e}")
            return {
                'should_continue': True,
                'confidence': 0.5,
                'predicted_class': 'ERROR',
                'reason': f'Prediction error: {str(e)[:50]}',
                'error': True
            }



class MLPredictor:
    def __init__(self, model_path: str, confidence_threshold: float = 0.5,
                 tp_model_path: str = None, tp_threshold: float = 0.5,
                 extend_model_path: str = None, extend_threshold: float = 0.5,
                 early_exit_model_path: str = None, early_exit_threshold: float = 0.5): 
        
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self._load_model()
        
        self.tp_model_path = tp_model_path
        self.tp_threshold = tp_threshold
        self.tp_model = None
        self.tp_feature_columns = None
        self.has_tp_model = False
        
        if tp_model_path:
            self._load_tp_model()
        
        self.extend_model_path = extend_model_path
        self.extend_threshold = extend_threshold
        self.extend_model = None
        self.extend_feature_columns = None
        self.has_extend_model = False
        
        if extend_model_path:
            self._load_extend_model()

        self.early_exit_model_path = early_exit_model_path
        self.early_exit_threshold = early_exit_threshold
        self.early_exit_predictor = None
        self.has_early_exit_model = False
        
        if early_exit_model_path:
            self._load_early_exit_model()

    def _load_early_exit_model(self):
        """Cargar Early-Exit Model"""
        try:
            self.early_exit_predictor = EarlyExitPredictor(
                model_path=self.early_exit_model_path,
                confidence_threshold=self.early_exit_threshold
            )
            self.has_early_exit_model = True
            print(f"✅ Early-Exit Model cargado")
            
        except Exception as e:
            print(f"⚠️ Error cargando Early-Exit model: {e}")
            self.has_early_exit_model = False
    
    def predict_early_exit(self, trade_data, current_price, entry_price, tp_price, sl_price):
        """Predicción early-exit"""
        if not self.has_early_exit_model:
            return {
                'should_continue': True,  # Por defecto continuar
                'confidence': 0.5,
                'predicted_class': 'NO_MODEL',
                'reason': 'Early-Exit model not loaded',
                'error': True
            }
        
        return self.early_exit_predictor.predict(
            trade_data, current_price, entry_price, tp_price, sl_price
        )


    def _load_model(self):
        try:
            with open(self.model_path, 'rb') as f:
                model_package = pickle.load(f)
            
            if isinstance(model_package, dict):
                self.model = model_package['model']
                self.feature_columns = model_package['features']
            elif isinstance(model_package, tuple):
                self.model = model_package[0]
                self.feature_columns = model_package[1]
            else:
                raise ValueError(f"Formato modelo desconocido: {type(model_package)}")
                
            print(f"✅ Entry Model cargado: {len(self.feature_columns)} features")
            
        except Exception as e:
            print(f"❌ Error cargando Entry Model: {e}")
            raise
    
    def _load_tp_model(self):
        try:
            with open(self.tp_model_path, 'rb') as f:
                tp_package = pickle.load(f)
            
            self.tp_model = tp_package['model']
            self.tp_feature_columns = tp_package['features']
            self.has_tp_model = True
            print(f"✅ TP Model cargado: {len(self.tp_feature_columns)} features")
            
        except Exception as e:
            print(f"⚠️ Error cargando TP model: {e}")
            self.has_tp_model = False
    
    def _load_extend_model(self):
        try:
            with open(self.extend_model_path, 'rb') as f:
                extend_package = pickle.load(f)
            
            self.extend_model = extend_package['model']
            self.extend_feature_columns = extend_package['features']
            self.has_extend_model = True
            print(f"✅ Extension Model cargado: {len(self.extend_feature_columns)} features")
            
        except Exception as e:
            print(f"⚠️ Error cargando Extension model: {e}")
            self.has_extend_model = False
    
    def _clean_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        clean_cols = {}
        for col in df.columns:
            clean_name = re.sub(r'[^A-Za-z0-9_]', '_', str(col))
            clean_name = re.sub(r'_+', '_', clean_name)
            clean_name = clean_name.strip('_')
            clean_cols[col] = clean_name
        return df.rename(columns=clean_cols)
    

    
    def predict(self, df_candle: pd.DataFrame) -> Dict:
        """Predicción con entry model (original)"""
        if self.has_tp_model:
            print(f"🎯 Using TWO-STAGE ML (Entry + TP)")  # ← AGREGAR
            return self._predict_two_stage(df_candle)
        else:
            print(f"🔹 Using ENTRY-ONLY ML")  # ← AGREGAR
            return self._predict_entry_only(df_candle)
    
    #def predict_ensemble_binary(self, df_candle: pd.DataFrame) -> Dict:
    def _predict_entry_only(self, df_candle: pd.DataFrame) -> Dict:
        """
        Predict method adaptado para ensemble binario (SL vs TP)
        Compatible con tu BacktestEngine
        """
        start_time = time.time()
        # Verificar features faltantes
        missing_features = [f for f in self.feature_columns if f not in df_candle.columns]
        # Agregar debug al ensemble
        # En _predict_entry_only, agregar después de cargar el model:


        if missing_features:
            missing_str = ", ".join(missing_features) if len(missing_features) <= 3 else \
                        f"{', '.join(missing_features[:3])} (y {len(missing_features)-3} más)"
            
            return {
                'should_trade': False,
                'confidence': 0.0,
                'predicted_class': 'ERROR',
                'probabilities': {
                    'P(SL)': 0.0,
                    'P(No Trade)': 0.0,  # Mantener para compatibilidad
                    'P(TP)': 0.0
                },
                'reason': f'Faltan features: {missing_str}',
                'threshold': self.confidence_threshold,
                'missing_features': missing_features,
                'error': True
            }
        
        # Limpiar nombres de columnas
        clean_time = time.time()
        df_clean = self._clean_column_names(df_candle)
        clean_elapsed = time.time() - clean_time
        
        # Seleccionar features en el ORDEN CORRECTO
        try:
            select_time = time.time()
            X = df_clean[self.feature_columns]
            select_elapsed = time.time() - select_time
            
            # ✅ VERIFICAR ORDEN CON ENSEMBLE
            if hasattr(self.model, 'estimators_'):  # Es un VotingClassifier
                # Usar el primer estimador para verificar features
                first_estimator = self.model.estimators_[0]
                if hasattr(first_estimator, 'feature_names_in_'):
                    model_expects = list(first_estimator.feature_names_in_)
                    df_has = list(X.columns)
                    
                    if model_expects != df_has and set(model_expects) == set(df_has):
                        print("🔧 Reordenando features para ensemble...")
                        X = X[model_expects]
                        
        except KeyError as e:
            return {
                'should_trade': False,
                'confidence': 0.0,
                'predicted_class': 'ERROR',
                'probabilities': {'P(SL)': 0.0, 'P(No Trade)': 0.0, 'P(TP)': 0.0},
                'reason': f'Error features: {str(e)}',
                'threshold': self.confidence_threshold,
                'error': True
            }
        
        # Verificar NaN
        if X.isna().any().any():
            nan_cols = X.columns[X.isna().any()].tolist()
            return {
                'should_trade': False,
                'confidence': 0.0,
                'predicted_class': 'ERROR',
                'probabilities': {'P(SL)': 0.0, 'P(No Trade)': 0.0, 'P(TP)': 0.0},
                'reason': f'NaN en features: {nan_cols}',
                'threshold': self.confidence_threshold,
                'error': True
            }
        
        # ✅ PREDECIR CON ENSEMBLE
        model_time = time.time()
        probabilities = self.model.predict_proba(X)[0]
        model_elapsed = time.time() - model_time
        
        # BINARIO: [P(SL=0), P(TP=1)]  
        prob_sl = float(probabilities[0])
        prob_tp = float(probabilities[1])
        
        # ✅ USAR EL THRESHOLD OPTIMIZADO (0.55)
        # Recordar: prob_tp >= threshold significa "abrir trade"
        predicted_class = 1 if prob_tp >= self.confidence_threshold else 0
        predicted_class_name = 'TP' if predicted_class == 1 else 'SL'
        confidence = prob_tp  # Confidence = probabilidad de éxito
        
        # ✅ DECISIÓN: Abrir solo si predice TP con suficiente confianza
        should_trade = (predicted_class == 1)
        
        reason = f"Predicción: {predicted_class_name} (P(TP)={prob_tp:.2%})" if should_trade else \
                f"Rechazado: P(TP)={prob_tp:.2%} < {self.confidence_threshold:.0%}"
        total_elapsed = time.time() - start_time
        if total_elapsed > 0.015:
            print(f"🔍 Slow predict breakdown: clean={clean_elapsed:.4f}s, select={select_elapsed:.4f}s, model={model_elapsed:.4f}s")
    
        return {
            'should_trade': should_trade,
            'confidence': confidence,
            'predicted_class': predicted_class_name,
            'probabilities': {
                'P(SL)': prob_sl,
                'P(No Trade)': 1 - prob_tp,  # Para compatibilidad 
                'P(TP)': prob_tp
            },
            'reason': reason,
            'threshold': self.confidence_threshold,
            'error': False
        }
    
    def _predict_two_stage(self, df_candle: pd.DataFrame) -> Dict:
        """Nueva función con ambos modelos - MANEJO COMPLETO DE FEATURES"""
        
        # ═══════ STAGE 1: Entry Model ═══════
        print(f"📋 STAGE 1: Entry Model...")  #
        entry_result = self._predict_entry_only(df_candle)
        
        if not entry_result['should_trade'] or entry_result.get('error', False):
            print(f"❌ Entry model REJECTED, skipping TP model")  # ← AGREGAR
            return entry_result  # Si entry rechaza o error, terminar aquí
        
        print(f"✅ Entry model APPROVED, running TP model...")  # ← AG
        # ═══════ STAGE 2: TP Model ═══════
        try:
            # Verificar features TP faltantes (mismo approach que entry)
            missing_tp_features = [f for f in self.tp_feature_columns if f not in df_candle.columns]
            
            if missing_tp_features:
                missing_str = ", ".join(missing_tp_features) if len(missing_tp_features) <= 3 else \
                            f"{', '.join(missing_tp_features[:3])} (y {len(missing_tp_features)-3} más)"
                
                # Fallback: usar solo entry model si TP model falla
                entry_result['reason'] += f" | TP model: faltan features ({missing_str})"
                entry_result['tp_probability'] = 0.5  # Neutral
                entry_result['tp_decision'] = True    # Mantener decisión de entry
                return entry_result
            
            # Limpiar nombres (igual que entry)
            df_clean = self._clean_column_names(df_candle)
            
            # Seleccionar features TP en ORDEN CORRECTO
            X_tp = df_clean[self.tp_feature_columns]
            
            # ✅ VERIFICAR ORDEN CON TP ENSEMBLE (igual que entry)
            if hasattr(self.tp_model, 'models_list'):  # Es WeightedVotingEnsemble
                # Usar el primer modelo para verificar features
                first_tp_model = self.tp_model.models_list[0]['model']
                if hasattr(first_tp_model, 'feature_names_in_'):
                    tp_model_expects = list(first_tp_model.feature_names_in_)
                    tp_df_has = list(X_tp.columns)
                    
                    if tp_model_expects != tp_df_has and set(tp_model_expects) == set(tp_df_has):
                        print("🔧 Reordenando features para TP ensemble...")
                        X_tp = X_tp[tp_model_expects]
            
            # Verificar NaN en TP features
            if X_tp.isna().any().any():
                nan_cols = X_tp.columns[X_tp.isna().any()].tolist()
                entry_result['reason'] += f" | TP model: NaN en {nan_cols}"
                entry_result['tp_probability'] = 0.5
                entry_result['tp_decision'] = True
                return entry_result
            
            # ✅ PREDECIR CON TP ENSEMBLE
            tp_probabilities = self.tp_model.predict_proba(X_tp)[0]
            tp_proba = float(tp_probabilities[1])  # Probabilidad de TP
            tp_decision = tp_proba >= self.tp_threshold
            print(f"📊 TP Model result: {tp_proba:.1%} ({'APPROVED' if tp_decision else 'REJECTED'})")  # ← AGREGAR
    
            
            # ═══════ COMBINAR RESULTADOS ═══════
            # Decisión final: Entry debe aprobar Y TP debe tener probabilidad suficiente
            final_decision = entry_result['should_trade'] and tp_decision
            
            return {
                'should_trade': final_decision,
                'confidence': entry_result['confidence'],
                'predicted_class': entry_result['predicted_class'],
                'probabilities': entry_result['probabilities'],
                
                # ← NUEVAS MÉTRICAS TP
                'tp_probability': tp_proba,
                'tp_decision': tp_decision,
                'tp_threshold': self.tp_threshold,
                
                'reason': f"{entry_result['reason']} | TP: {tp_proba:.1%} ({'✅' if tp_decision else '❌'})",
                'threshold': self.confidence_threshold,
                'error': False,
                'two_stage': True  # Flag para identificar que usó ambos modelos
            }
            
        except Exception as e:
            # Si TP model falla completamente, usar solo entry
            print(f"⚠️ TP Model error: {e}")
            entry_result['reason'] += f" | TP model error: {str(e)[:50]}"
            entry_result['tp_probability'] = 0.5
            entry_result['tp_decision'] = True  # No bloquear por error TP
            entry_result['two_stage'] = False
            return entry_result

    def predict_extension(self, df_candle: pd.DataFrame) -> Dict:
        """Función completa para predecir extensiones con reordenamiento"""
        
        print(f"🔍 Extension prediction debug:")
        print(f"   has_extend_model: {self.has_extend_model}")
        print(f"   df_candle shape: {df_candle.shape}")
        print(f"   df_candle columns: {len(df_candle.columns)}")
        
        if not self.has_extend_model:
            return {
                'should_extend': True,  # Default: usar trailing tradicional
                'extend_probability': 0.5,
                'reason': 'Extension model not loaded',
                'error': True
            }
        
        try:
            # Verificar features faltantes
            missing_features = [f for f in self.extend_feature_columns if f not in df_candle.columns]
            print(f"   Expected features: {len(self.extend_feature_columns)}")
            print(f"   Missing features: {len(missing_features)}")
            if missing_features:
                print(f"   First 3 missing: {missing_features[:3]}")
                missing_str = ", ".join(missing_features) if len(missing_features) <= 3 else \
                            f"{', '.join(missing_features[:3])} (y {len(missing_features)-3} más)"
                
                return {
                    'should_extend': True,  # Fallback a trailing tradicional
                    'extend_probability': 0.5,
                    'reason': f'Missing features: {missing_str}',
                    'missing_features': missing_features,
                    'error': True
                }
            
            # Limpiar nombres de columnas
            df_clean = self._clean_column_names(df_candle)
            print(f"   After cleaning: {df_clean.shape}")
            # Seleccionar features en el ORDEN CORRECTO
            X = df_clean[self.extend_feature_columns]
            print(f"   Selected features shape: {X.shape}")
            # ✅ REORDENAR FEATURES PARA COMPATIBILIDAD CON ENSEMBLE
            if hasattr(self.extend_model, 'estimators_'):  # Es un VotingClassifier
                # Usar el primer estimador para verificar features
                first_estimator = self.extend_model.estimators_[0]
                if hasattr(first_estimator, 'feature_names_in_'):
                    model_expects = list(first_estimator.feature_names_in_)
                    df_has = list(X.columns)
                    
                    if model_expects != df_has and set(model_expects) == set(df_has):
                        print("🔧 Reordenando features para Extension ensemble...")
                        X = X[model_expects]
            
            # ✅ MANEJO PARA OTROS TIPOS DE MODELOS
            elif hasattr(self.extend_model, 'feature_names_in_'):  # LogisticRegression, RandomForest, etc.
                model_expects = list(self.extend_model.feature_names_in_)
                df_has = list(X.columns)
                
                if model_expects != df_has and set(model_expects) == set(df_has):
                    print("🔧 Reordenando features para Extension model...")
                    X = X[model_expects]
            
            # ✅ MANEJO PARA ENSEMBLE CUSTOM (si tienes WeightedVotingEnsemble)
            elif hasattr(self.extend_model, 'models_list'):  # Tu ensemble personalizado
                # Usar el primer modelo para verificar features
                first_extend_model = self.extend_model.models_list[0]['model']
                if hasattr(first_extend_model, 'feature_names_in_'):
                    model_expects = list(first_extend_model.feature_names_in_)
                    df_has = list(X.columns)
                    
                    if model_expects != df_has and set(model_expects) == set(df_has):
                        print("🔧 Reordenando features para Extension ensemble personalizado...")
                        X = X[model_expects]
            
            # Verificar NaN después del reordenamiento
            if X.isna().any().any():
                nan_cols = X.columns[X.isna().any()].tolist()
                return {
                    'should_extend': True,
                    'extend_probability': 0.5,
                    'reason': f'NaN in features: {nan_cols}',
                    'error': True
                }
            
            # ✅ PREDICCIÓN
            probabilities = self.extend_model.predict_proba(X)[0]
            extend_proba = float(probabilities[1])  # Probabilidad de extensión exitosa
            should_extend = extend_proba >= self.extend_threshold
            print(f"   Prediction successful: {extend_proba:.3f}")
            
            reason = f"Extension: {extend_proba:.1%} ({'✅ MANTENER' if should_extend else '❌ CERRAR'})"
            
            return {
                'should_extend': should_extend,
                'extend_probability': extend_proba,
                'threshold': self.extend_threshold,
                'reason': reason,
                'predicted_class': 'EXTEND' if should_extend else 'CLOSE',
                'error': False
            }
            
        except KeyError as e:
            return {
                'should_extend': True,  # Fallback conservador
                'extend_probability': 0.5,
                'reason': f'KeyError in features: {str(e)}',
                'error': True
            }
        except Exception as e:
            print(f"⚠️ Extension prediction error: {e}")
            return {
                'should_extend': True,  # Fallback conservador
                'extend_probability': 0.5,
                'reason': f'Extension error: {str(e)[:50]}',
                'error': True
            }