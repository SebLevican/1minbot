# ml_predictions_manager.py
"""
Manager para guardar todas las predicciones ML generadas automáticamente
Permite análisis posterior y debugging de inconsistencias
"""
import polars as pl
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
import json


class MLPredictionsManager:
    """
    Gestiona el guardado de predicciones ML para análisis posterior
    
    Guarda TODAS las predicciones generadas durante el monitoreo automático,
    no las predicciones manuales del comando !predict
    """
    
    def __init__(self, predictions_file: str = 'data/ml_predictions_log.csv'):
        """
        Args:
            predictions_file: Ruta al CSV de predicciones
        """
        self.predictions_file = Path(predictions_file)
        self.predictions_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Definir esquema del CSV
        self.schema = {
            'prediction_id': pl.Utf8,           # ID único de la predicción
            'timestamp': pl.Datetime,            # Timestamp de la vela
            'created_at': pl.Datetime,           # Momento en que se generó la predicción
            'direction': pl.Utf8,                # LONG o SHORT
            'probability': pl.Float64,           # Probabilidad del modelo (0-1)
            'confidence': pl.Float64,            # Confianza (probability si es >0.5, sino 1-probability)
            'threshold_used': pl.Float64,        # Threshold que se usó para comparar
            'signal_generated': pl.Boolean,      # Si se generó señal o no
            'close_price': pl.Float64,           # Precio close de la vela
            'ema_fast': pl.Float64,              # EMA rápida
            'ema_slow': pl.Float64,              # EMA lenta
            'rsi': pl.Float64,                   # RSI
            'volume': pl.Float64,                # Volumen
            'features_json': pl.Utf8,            # Features completos en JSON
            'model_path': pl.Utf8,               # Path del modelo usado
            'notes': pl.Utf8,                    # Notas adicionales
        }
        
        # Crear CSV si no existe
        if not self.predictions_file.exists():
            self._create_empty_csv()
            print(f"✅ CSV de predicciones ML creado: {self.predictions_file}")
        else:
            print(f"📊 CSV de predicciones ML existente: {self.predictions_file}")
    
    def _create_empty_csv(self):
        """Crea un CSV vacío con el esquema definido"""
        df = pl.DataFrame(schema=self.schema)
        df.write_csv(self.predictions_file)
    

    def log_prediction(
        self,
        timestamp: datetime,
        direction: str,
        probability: float,
        threshold_used: float,
        signal_generated: bool,
        candle_data: Dict[str, Any],
        features: Optional[Dict[str, Any]] = None,
        model_path: str = "",
        notes: str = ""
    ) -> str:
        """
        Guarda una predicción ML
        
        Args:
            timestamp: Timestamp de la vela analizada
            direction: 'LONG' o 'SHORT'
            probability: Probabilidad del modelo (0-1)
            threshold_used: Threshold usado para decisión
            signal_generated: Si se generó señal de trading
            candle_data: Datos de la vela (close, volume, indicators, etc)
            features: Diccionario completo de features (opcional)
            model_path: Path del modelo usado
            notes: Notas adicionales
        
        Returns:
            prediction_id: ID único de la predicción
        """
        # Generar ID único
        prediction_id = f"{timestamp.strftime('%Y%m%d_%H%M%S')}_{direction}"
        
        # Calcular confidence (qué tan seguro está el modelo)
        confidence = probability if probability > 0.5 else 1 - probability
        
        # Serializar features a JSON
        features_json = json.dumps(features) if features else "{}"
        
        # Crear registro
        prediction_row = {
            'prediction_id': prediction_id,
            'timestamp': timestamp,
            'created_at': datetime.now(),
            'direction': direction,
            'probability': probability,
            'confidence': confidence,
            'threshold_used': threshold_used,
            'signal_generated': signal_generated,
            'close_price': candle_data.get('close', 0.0),
            'ema_fast': candle_data.get('ema_fast', 0.0),
            'ema_slow': candle_data.get('ema_slow', 0.0),
            'rsi': candle_data.get('rsi', 0.0),
            'volume': candle_data.get('volume', 0.0),
            'features_json': features_json,
            'model_path': model_path,
            'notes': notes,
        }
        
        try:
            # ⭐ FIX: Leer CSV existente con schema correcto para timestamps
            if self.predictions_file.exists() and self.predictions_file.stat().st_size > 0:
                # Especificar schema_overrides para convertir timestamps correctamente
                df_existing = pl.read_csv(
                    self.predictions_file,
                    schema_overrides={
                        'timestamp': pl.Datetime('us'),      # ⭐ Microsegundos
                        'created_at': pl.Datetime('us'),     # ⭐ Microsegundos
                    }
                )
            else:
                df_existing = pl.DataFrame(schema=self.schema)
            
            # Agregar nueva predicción
            df_new = pl.DataFrame([prediction_row], schema=self.schema)
            df_combined = pl.concat([df_existing, df_new])
            
            # Guardar
            df_combined.write_csv(self.predictions_file)
            
            print(f"📝 Predicción ML guardada: {prediction_id} | {direction} | "
                  f"Prob: {probability:.3f} | Signal: {signal_generated}")
            
            return prediction_id
        
        except Exception as e:
            print(f"❌ Error guardando predicción ML: {e}")
            import traceback
            traceback.print_exc()
            return ""
    
    def get_prediction_by_timestamp(self, timestamp: datetime, direction: str = None) -> Optional[Dict]:
        """
        Busca una predicción por timestamp
        
        Args:
            timestamp: Timestamp a buscar
            direction: Opcional, filtrar por dirección
        
        Returns:
            Dict con la predicción o None si no se encuentra
        """
        try:
            if not self.predictions_file.exists():
                return None
            
            df = pl.read_csv(
                self.predictions_file,
                schema_overrides={
                    'timestamp': pl.Datetime('us'),
                    'created_at': pl.Datetime('us'),
                }
            )
            
            # Filtrar por timestamp
            filtered = df.filter(pl.col('timestamp') == timestamp)
            
            # Filtrar por dirección si se especifica
            if direction:
                filtered = filtered.filter(pl.col('direction') == direction)
            
            if filtered.height == 0:
                return None
            
            # Retornar el más reciente si hay múltiples
            result = filtered.sort('created_at', descending=True)[0]
            
            return result.to_dict()
        
        except Exception as e:
            print(f"❌ Error buscando predicción: {e}")
            return None
    
    def get_recent_predictions(self, limit: int = 50) -> pl.DataFrame:
        """
        Obtiene las predicciones más recientes
        
        Args:
            limit: Número de predicciones a retornar
        
        Returns:
            DataFrame con las predicciones
        """
        try:
            if not self.predictions_file.exists():
                return pl.DataFrame(schema=self.schema)
            
            df = pl.read_csv(
                self.predictions_file,
                schema_overrides={
                    'timestamp': pl.Datetime('us'),
                    'created_at': pl.Datetime('us'),
                }
            )
            return df.sort('created_at', descending=True).head(limit)
        
        except Exception as e:
            print(f"❌ Error obteniendo predicciones recientes: {e}")
            return pl.DataFrame(schema=self.schema)
    
    def compare_predictions(self, timestamp: datetime) -> Dict[str, Any]:
        """
        Compara predicciones para un mismo timestamp si hay múltiples
        Útil para detectar inconsistencias
        
        Args:
            timestamp: Timestamp a analizar
        
        Returns:
            Dict con comparación de predicciones
        """
        try:
            if not self.predictions_file.exists():
                return {'found': False}
            
            df = pl.read_csv(self.predictions_file)
            
            # Filtrar por timestamp
            filtered = df.filter(
                pl.col('timestamp').str.strptime(pl.Datetime, '%Y-%m-%d %H:%M:%S') == timestamp
            )
            
            if filtered.height == 0:
                return {'found': False, 'message': 'No se encontraron predicciones para ese timestamp'}
            
            # Si hay múltiples predicciones, compararlas
            predictions = []
            for row in filtered.iter_rows(named=True):
                predictions.append({
                    'direction': row['direction'],
                    'probability': row['probability'],
                    'signal_generated': row['signal_generated'],
                    'created_at': row['created_at'],
                    'threshold': row['threshold_used'],
                })
            
            result = {
                'found': True,
                'count': len(predictions),
                'timestamp': timestamp.isoformat(),
                'predictions': predictions,
            }
            
            # Detectar inconsistencias
            if len(predictions) > 1:
                probs = [p['probability'] for p in predictions]
                if max(probs) - min(probs) > 0.1:  # Diferencia > 10%
                    result['warning'] = 'Probabilidades inconsistentes detectadas'
            
            return result
        
        except Exception as e:
            print(f"❌ Error comparando predicciones: {e}")
            return {'found': False, 'error': str(e)}

    def get_stats(self) -> Dict[str, Any]:
        """
        Obtiene estadísticas de las predicciones guardadas
        
        Returns:
            Dict con estadísticas
        """
        try:
            if not self.predictions_file.exists():
                return {
                    'total_predictions': 0,
                    'signals_generated': 0,
                    'long_predictions': 0,
                    'short_predictions': 0,
                    'avg_probability': 0.0,
                    'avg_confidence': 0.0,
                }
            
            df = pl.read_csv(
                self.predictions_file,
                schema_overrides={
                    'timestamp': pl.Datetime('us'),
                    'created_at': pl.Datetime('us'),
                }
            )
            
            if df.height == 0:
                return {
                    'total_predictions': 0,
                    'signals_generated': 0,
                    'long_predictions': 0,
                    'short_predictions': 0,
                    'avg_probability': 0.0,
                    'avg_confidence': 0.0,
                }
            
            stats = {
                'total_predictions': df.height,
                'signals_generated': df.filter(pl.col('signal_generated') == True).height,
                'long_predictions': df.filter(pl.col('direction') == 'LONG').height,
                'short_predictions': df.filter(pl.col('direction') == 'SHORT').height,
                'avg_probability': df['probability'].mean(),
                'avg_confidence': df['confidence'].mean(),
                'signals_ratio': df.filter(pl.col('signal_generated') == True).height / df.height if df.height > 0 else 0,
            }
            
            return stats
        
        except Exception as e:
            print(f"❌ Error calculando estadísticas: {e}")
            return {}
    
    def compare_predictions(self, timestamp: datetime) -> Dict[str, Any]:
        """
        Compara predicciones para un mismo timestamp si hay múltiples
        Útil para detectar inconsistencias
        
        Args:
            timestamp: Timestamp a analizar
        
        Returns:
            Dict con comparación de predicciones
        """
        try:
            if not self.predictions_file.exists():
                return {'found': False}
            
            df = pl.read_csv(
                self.predictions_file,
                schema_overrides={
                    'timestamp': pl.Datetime('us'),
                    'created_at': pl.Datetime('us'),
                }
            )
            
            # Filtrar por timestamp
            filtered = df.filter(pl.col('timestamp') == timestamp)
            
            if filtered.height == 0:
                return {'found': False, 'message': 'No se encontraron predicciones para ese timestamp'}
            
            # Si hay múltiples predicciones, compararlas
            predictions = []
            for row in filtered.iter_rows(named=True):
                predictions.append({
                    'direction': row['direction'],
                    'probability': row['probability'],
                    'signal_generated': row['signal_generated'],
                    'created_at': row['created_at'],
                    'threshold': row['threshold_used'],
                })
            
            result = {
                'found': True,
                'count': len(predictions),
                'timestamp': timestamp.isoformat(),
                'predictions': predictions,
            }
            
            # Detectar inconsistencias
            if len(predictions) > 1:
                probs = [p['probability'] for p in predictions]
                if max(probs) - min(probs) > 0.1:  # Diferencia > 10%
                    result['warning'] = 'Probabilidades inconsistentes detectadas'
            
            return result
        
        except Exception as e:
            print(f"❌ Error comparando predicciones: {e}")
            return {'found': False, 'error': str(e)}
    
    def export_for_analysis(self, output_file: str = 'data/ml_predictions_analysis.csv'):
        """
        Exporta predicciones en formato optimizado para análisis
        
        Args:
            output_file: Archivo de salida
        """
        try:
            if not self.predictions_file.exists():
                print("❌ No hay predicciones para exportar")
                return
            
            df = pl.read_csv(
                self.predictions_file,
                schema_overrides={
                    'timestamp': pl.Datetime('us'),
                    'created_at': pl.Datetime('us'),
                }
            )
            
            # Agregar columnas calculadas útiles para análisis
            df = df.with_columns([
                # Threshold vs probability
                (pl.col('probability') - pl.col('threshold_used')).alias('prob_vs_threshold'),
                
                # Signal correctness flag (para llenar manualmente después)
                pl.lit(None).alias('was_correct'),
                pl.lit(None).alias('pnl_if_traded'),
            ])
            
            df.write_csv(output_file)
            print(f"✅ Predicciones exportadas para análisis: {output_file}")
            print(f"   Total predicciones: {df.height}")
        
        except Exception as e:
            print(f"❌ Error exportando predicciones: {e}")

# ====================
# EJEMPLO DE USO
# ====================
if __name__ == "__main__":
    # Crear manager
    manager = MLPredictionsManager()
    
    # Ejemplo: guardar una predicción
    candle_data = {
        'close': 95000.0,
        'ema_fast': 94950.0,
        'ema_slow': 94900.0,
        'rsi': 65.5,
        'volume': 1500000.0,
    }
    
    features = {
        'rsi': 65.5,
        'ema_diff': 50.0,
        'volume_ratio': 1.2,
        # ... más features
    }
    
    prediction_id = manager.log_prediction(
        timestamp=datetime.now(),
        direction='SHORT',
        probability=0.68,
        threshold_used=0.63,
        signal_generated=True,
        candle_data=candle_data,
        features=features,
        model_path='models/entry_model_short.pkl',
        notes='Cruce EMA detectado'
    )
    
    print(f"\n✅ Predicción guardada con ID: {prediction_id}")
    
    # Ver estadísticas
    stats = manager.get_stats()
    print(f"\n📊 Estadísticas:")
    for key, value in stats.items():
        print(f"   {key}: {value}")