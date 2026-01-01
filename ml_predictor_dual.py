# ml_predictor_dual.py
"""
MLPredictor con soporte para modelos separados de LONG y SHORT
"""
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, List
from domain import TradeDirection
import sys

class MLPredictorDual:
    def __init__(
        self,
        model_long_path: Optional[str] = None,
        model_short_path: Optional[str] = None,
        confidence_threshold_long: float = 0.45,
        confidence_threshold_short: float = 0.63,
        tp_model_long_path: Optional[str] = None,
        tp_model_short_path: Optional[str] = None,
        tp_threshold_long: float = 0.50,
        tp_threshold_short: float = 0.50,
        extend_model_long_path: Optional[str] = None,
        extend_model_short_path: Optional[str] = None,
        extend_threshold_long: float = 0.50,
        extend_threshold_short: float = 0.50,
        early_exit_model_path: Optional[str] = None,
        early_exit_threshold: float = 0.50
    ):
        """
        Inicializa el predictor con modelos y thresholds separados por dirección
        """

        print(f"🔧 Inicializando MLPredictorDual...")
        print(f"   Importando MLPredictor...")
        
        try:
            from ml.predictor import MLPredictor
            print(f"   ✅ MLPredictor importado correctamente")
        except ImportError as e:
            print(f"❌ Error importando MLPredictor: {e}")
            print(f"   Ruta de búsqueda: {sys.path}")
            MLPredictor = None

        
        self.MLPredictor = MLPredictor
        self.confidence_threshold_long = confidence_threshold_long
        self.confidence_threshold_short = confidence_threshold_short
        
        self.predictor_long = None
        self.predictor_short = None
        if MLPredictor is None:
            print(f"⚠️ MLPredictor no disponible, no se cargarán modelos")
            return
        # LONG predictor
        if model_long_path and MLPredictor:
            try:
                self.predictor_long = MLPredictor(
                    model_path=model_long_path,
                    confidence_threshold=confidence_threshold_long,
                    tp_model_path=tp_model_long_path,
                    tp_threshold=tp_threshold_long,
                    extend_model_path=extend_model_long_path,
                    extend_threshold=extend_threshold_long,
                    early_exit_model_path=early_exit_model_path,
                    early_exit_threshold=early_exit_threshold
                )
                print(f"✅ Modelo LONG cargado: {model_long_path} (threshold: {confidence_threshold_long})")
            except Exception as e:
                print(f"❌ Error cargando modelo LONG: {e}")
                import traceback
                traceback.print_exc()
        
        # SHORT predictor
        if model_short_path and MLPredictor:
            try:
                self.predictor_short = MLPredictor(
                    model_path=model_short_path,
                    confidence_threshold=confidence_threshold_short,
                    tp_model_path=tp_model_short_path,
                    tp_threshold=tp_threshold_short,
                    extend_model_path=extend_model_short_path,
                    extend_threshold=extend_threshold_short,
                    early_exit_model_path=early_exit_model_path,
                    early_exit_threshold=early_exit_threshold
                )
                print(f"✅ Modelo SHORT cargado: {model_short_path} (threshold: {confidence_threshold_short})")
            except Exception as e:
                print(f"❌ Error cargando modelo SHORT: {e}")
                import traceback
                traceback.print_exc()
        
        if not self.predictor_long and not self.predictor_short:
            print("⚠️ Advertencia: No se cargó ningún modelo ML")
    
    def get_all_required_features(self) -> List[str]:
        """
        Obtiene todas las features requeridas por ambos modelos
        
        Returns:
            Lista con todas las features únicas necesarias
        """
        all_features = set()
        
        print(f"🔍 Extrayendo features de modelos ML...")
        
        # Método mejorado para extraer features de un predictor
        def extract_features_from_predictor(predictor, predictor_name=""):
            features = []
            
            if predictor is None:
                return features
            
            try:
                # 1. Si tiene feature_names directamente
                if hasattr(predictor, 'feature_names'):
                    if isinstance(predictor.feature_names, (list, tuple, np.ndarray)):
                        features.extend(list(predictor.feature_names))
                        print(f"   ✓ {predictor_name}: {len(predictor.feature_names)} features de feature_names")
                        return features
                
                # 2. Si tiene modelo scikit-learn con feature_names_in_
                if hasattr(predictor, 'model') and predictor.model is not None:
                    if hasattr(predictor.model, 'feature_names_in_'):
                        if predictor.model.feature_names_in_ is not None:
                            features.extend(list(predictor.model.feature_names_in_))
                            print(f"   ✓ {predictor_name}: {len(predictor.model.feature_names_in_)} features de model.feature_names_in_")
                            return features
                    
                    # 3. Si el modelo es un pipeline
                    if hasattr(predictor.model, 'steps') and isinstance(predictor.model.steps, list):
                        for step_name, step in predictor.model.steps:
                            if hasattr(step, 'feature_names_in_'):
                                features.extend(list(step.feature_names_in_))
                                print(f"   ✓ {predictor_name}: {len(step.feature_names_in_)} features de pipeline.{step_name}")
                                return features
                
                # 4. Si tiene feature_columns
                if hasattr(predictor, 'feature_columns'):
                    features.extend(list(predictor.feature_columns))
                    print(f"   ✓ {predictor_name}: {len(predictor.feature_columns)} features de feature_columns")
                    return features
                
                # 5. Si el predictor tiene un método para obtener features
                if hasattr(predictor, 'get_features'):
                    predictor_features = predictor.get_features()
                    if predictor_features:
                        features.extend(list(predictor_features))
                        print(f"   ✓ {predictor_name}: {len(predictor_features)} features de get_features()")
                        return features
                
                print(f"   ⚠️ {predictor_name}: No se pudieron extraer features automáticamente")
                
            except Exception as e:
                print(f"   ⚠️ {predictor_name}: Error extrayendo features: {e}")
            
            return features
        
        # Features del modelo LONG
        if self.predictor_long:
            long_features = extract_features_from_predictor(self.predictor_long, "LONG")
            all_features.update(long_features)
            if long_features:
                print(f"   📊 Total features LONG: {len(long_features)}")
        
        # Features del modelo SHORT
        if self.predictor_short:
            short_features = extract_features_from_predictor(self.predictor_short, "SHORT")
            all_features.update(short_features)
            if short_features:
                print(f"   📊 Total features SHORT: {len(short_features)}")
        
        # Si no se pudieron extraer features, intentar método alternativo
        if not all_features:
            print(f"⚠️ No se pudieron extraer features automáticamente")
            
            # Intentar inspeccionar el primer predictor disponible más profundamente
            predictor = self.predictor_long or self.predictor_short
            if predictor:
                print(f"🔧 Intentando métodos alternativos...")
                
                # Inspeccionar atributos del predictor
                attrs = [attr for attr in dir(predictor) if not attr.startswith('_')]
                print(f"   Atributos disponibles: {', '.join(attrs[:10])}")
                
                # Buscar cualquier atributo que parezca contener features
                for attr in attrs:
                    try:
                        value = getattr(predictor, attr)
                        if isinstance(value, (list, tuple, np.ndarray)):
                            if len(value) > 0 and isinstance(value[0], str):
                                # Posible lista de features
                                print(f"   🔍 Encontrado posible lista de features en '{attr}': {len(value)} items")
                                if 'feature' in attr.lower() or 'column' in attr.lower():
                                    all_features.update(value)
                                    print(f"   ✓ Usando {len(value)} features de '{attr}'")
                                    break
                    except:
                        pass
        
        # Si aún no hay features, usar un conjunto básico común
        if not all_features:
            print(f"⚠️ Usando features básicas como fallback")
            common_ml_features = [
                # Features básicas de precio
                'close', 'high', 'low', 'open', 'volume',
                
                # Features de volatilidad
                'atr', 'atr_pct', 'range_pct', 'realized_vol_15', 'realized_vol_60',
                'volatility_5min', 'volatility_10min', 'vol_cv_20',
                
                # Features de momentum
                'momentum_3', 'momentum_5', 'momentum_15', 'momentum_30',
                'ema15_slope_5', 'ema50_slope_5', 'ema100_slope_10',
                
                # Features de RSI
                'rsi', 'rsi_smoothed',
                
                # Features de EMAs
                'ema12', 'ema15', 'ema50', 'ema100', 'ema200',
                'ema12_ema15_spread', 'price_ema12_dist_pct', 'price_ema15_distance_pct',
                
                # Features de VWAP
                'vwap', 'distance_to_vwap', 'distance_to_vwap_pct',
                
                # Features de volumen
                'volume_ratio_20', 'volume_ma_3', 'volume_ma_5',
                'avg_buy', 'taker_buy_base_ratio',
                
                # Features de choppiness
                'choppiness',
                
                # Features temporales
                'hour_sin', 'hour_cos'
            ]
            all_features.update(common_ml_features)
            print(f"   ⚠️ Agregadas {len(common_ml_features)} features básicas")
        
        result = list(all_features)
        print(f"✅ Total features únicas requeridas: {len(result)}")
        if result:
            print(f"📋 Primeras 10 features: {result[:10]}")
        
        return result
    
    def _get_predictor_for_direction(self, direction: int) -> Optional[Any]:
        """
        Obtiene el predictor apropiado según la dirección
        
        Args:
            direction: 1 para LONG, -1 para SHORT
        
        Returns:
            Predictor correspondiente o None
        """
        if direction == 1 or direction == TradeDirection.LONG:
            return self.predictor_long
        elif direction == -1 or direction == TradeDirection.SHORT:
            return self.predictor_short
        else:
            print(f"⚠️ Dirección desconocida: {direction}")
            return None
    
    def predict(self, df_candle: pd.DataFrame, direction: int = None) -> Dict[str, Any]:
        """
        Realiza predicción usando el modelo apropiado
        
        Args:
            df_candle: DataFrame con la vela actual
            direction: Dirección del trade (1=LONG, -1=SHORT)
        
        Returns:
            Dict con resultado de la predicción
        """
        # Si no se proporciona dirección, intentar extraerla del DataFrame
        if direction is None:
            if 'target_direction' in df_candle.columns:
                direction = df_candle.iloc[0]['target_direction']
            else:
                return {
                    'error': True,
                    'reason': 'No se proporcionó dirección y no se encuentra en el DataFrame',
                    'should_trade': False
                }
        
        # Obtener predictor apropiado
        predictor = self._get_predictor_for_direction(direction)
        
        if predictor is None:
            direction_name = "LONG" if direction == 1 else "SHORT"
            return {
                'error': True,
                'reason': f'No hay modelo cargado para {direction_name}',
                'should_trade': False
            }
        
        # Realizar predicción
        try:
            result = predictor.predict(df_candle)
            return result
        except Exception as e:
            return {
                'error': True,
                'reason': f'Error en predicción: {str(e)}',
                'should_trade': False
            }
    
    def predict_early_exit(self, trade_candles: pd.DataFrame, entry_price: float, 
                          take_profit: float, stop_loss: float) -> Dict[str, Any]:
        """
        Predicción de early exit (usa cualquier predictor que tenga el modelo)
        """
        # Intentar con el predictor LONG primero
        if self.predictor_long and hasattr(self.predictor_long, 'early_exit_model'):
            if self.predictor_long.early_exit_model is not None:
                try:
                    return self.predictor_long.predict_early_exit(
                        trade_candles, entry_price, take_profit, stop_loss
                    )
                except Exception as e:
                    print(f"⚠️ Error en early_exit (LONG): {e}")
        
        # Si no, intentar con SHORT
        if self.predictor_short and hasattr(self.predictor_short, 'early_exit_model'):
            if self.predictor_short.early_exit_model is not None:
                try:
                    return self.predictor_short.predict_early_exit(
                        trade_candles, entry_price, take_profit, stop_loss
                    )
                except Exception as e:
                    print(f"⚠️ Error en early_exit (SHORT): {e}")
        
        # Sin modelo de early exit
        return {
            'should_close': False,
            'reason': 'No early exit model loaded',
            'confidence': 0.0
        }
    
    def has_model_for_direction(self, direction: int) -> bool:
        """
        Verifica si existe modelo para una dirección
        """
        return self._get_predictor_for_direction(direction) is not None
    
    def get_model_info(self) -> Dict[str, any]:
        """
        Retorna información sobre qué modelos están cargados
        """
        info = {
            'has_long_model': self.predictor_long is not None,
            'has_short_model': self.predictor_short is not None,
            'has_early_exit': (
                (self.predictor_long and hasattr(self.predictor_long, 'early_exit_model') 
                 and self.predictor_long.early_exit_model is not None) or
                (self.predictor_short and hasattr(self.predictor_short, 'early_exit_model') 
                 and self.predictor_short.early_exit_model is not None)
            )
        }
        
        # Agregar features de cada modelo
        if self.predictor_long and hasattr(self.predictor_long, 'feature_names'):
            info['long_features'] = self.predictor_long.feature_names
        
        if self.predictor_short and hasattr(self.predictor_short, 'feature_names'):
            info['short_features'] = self.predictor_short.feature_names
        
        return info