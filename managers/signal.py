# managers/signal.py
import pandas as pd
import time
from typing import Optional, Tuple
from domain import Signal, TradeDirection
from managers.state import BacktestState

class SignalProcessor:
    def __init__(self, correlation_manager, ml_predictor: Optional['MLPredictor'] = None,
                 use_ml: bool = True, logger=None):
        self.correlation = correlation_manager
        self.ml_predictor = ml_predictor
        self.use_ml = use_ml
        self.logger = logger
        
        if self.use_ml and self.ml_predictor is None:
            raise ValueError("ML activado pero no se proporcionÃ³ MLPredictor")
    
    def validate_signal_with_ml(
        self, 
        state: BacktestState, 
        signal: Signal
    ) -> tuple[bool, str]:
        """Valida una seÃ±al usando el modelo de ML"""
        
        if not self.use_ml:
            return True, "ML desactivado"
        
        i = signal.index
        df_candle = state.df.iloc[i:i+1]

        row_dict = state.df.iloc[i].to_dict()
        df_candle = pd.DataFrame([row_dict])  # MÃ¡s rÃ¡pido para 1 fila
        
        #Predecir con ML
        ml_result = self.ml_predictor.predict(df_candle)
        
        # Verificar si hubo error
        if ml_result.get('error', False):
            # Log de error (verificar que logger existe)
            if self.logger:  # â† Verificar que existe
                self.logger.ml_error(i, ml_result['reason'])
            
            # Guardar en DataFrame
            state.df.loc[i, 'ml_should_trade'] = False
            state.df.loc[i, 'ml_confidence'] = 0.0
            state.df.loc[i, 'ml_predicted_class'] = 'ERROR'
            state.df.loc[i, 'ml_prob_sl'] = 0.0
            state.df.loc[i, 'ml_prob_none'] = 0.0
            state.df.loc[i, 'ml_prob_tp'] = 0.0
            state.df.loc[i, 'ml_error'] = True
            state.df.loc[i, 'ml_error_reason'] = ml_result['reason']
            
            return False, f"ML Error: {ml_result['reason']}"
        
        # Guardar predicciÃ³n
        state.df.loc[i, 'ml_should_trade'] = ml_result['should_trade']
        state.df.loc[i, 'ml_confidence'] = ml_result['confidence']
        state.df.loc[i, 'ml_predicted_class'] = ml_result['predicted_class']
        state.df.loc[i, 'ml_prob_sl'] = ml_result['probabilities']['P(SL)']
        state.df.loc[i, 'ml_prob_tp'] = ml_result['probabilities']['P(TP)']
        state.df.loc[i, 'ml_error'] = False
        
        if not ml_result['should_trade']:
            # Log de rechazo
            if self.logger:  # â† Verificar que existe
                self.logger.ml_rejected(i, ml_result['reason'])
            return False, f"ML: {ml_result['reason']}"
        
        # Log de aprobaciÃ³n
        if self.logger:  # â† Verificar que existe
            self.logger.ml_approved(
                i, 
                ml_result['confidence'], 
                ml_result['predicted_class']
            )
        
        return True, "ML aprobado"
    
    def check_for_signal(
        self, 
        state: BacktestState, 
        row, 
        previous_row,
        check_trade_entry_func,
        calculate_signal_score_func,
        ml_result
    ) -> Optional[Signal]:
        """
        Verifica si se debe crear una nueva seÃ±al
        
        Returns:
            Signal si se debe crear, None si no
        """
        i = state.current_index
        start_time = time.time()
        ml_confidence = None
        if ml_result and ml_result.get('should_trade',False):
            ml_confidence = ml_result.get('confidence')

        # Verificar condiciones de entrada
        should_enter, entry_price, sl, tp, be, original_sl, \
        updated_support_idx, updated_resistance_idx, \
        support_count, resistance_count, can_open = check_trade_entry_func(
            i, row, previous_row,
            state.support_touched_index,
            state.resistance_touched_index,
            support_series=state.df['support_pivot'],
            resistance_series=state.df['resistance_pivot'],
            df=state.df,
            support_touch_count=state.support_touch_count,
            resistance_touch_count=state.resistance_touch_count,
            logger=self.logger
        )

        # Actualizar contadores
        state.support_touch_count = support_count
        state.resistance_touch_count = resistance_count
        state.support_touched_index = updated_support_idx
        state.resistance_touched_index = updated_resistance_idx
        
        # Guardar en DataFrame
        state.df.loc[i, 'support_touches'] = support_count
        state.df.loc[i, 'resistance_touches'] = resistance_count
        state.df.loc[i, 'entry_price'] = entry_price
        state.df.loc[i, 'sl'] = sl
        
        if not should_enter:
            return None
        
        # Calcular score de la seÃ±al
        signal_score, individual_scores, _ = calculate_signal_score_func(
            state.df, i, row, logger=self.logger
        )
        
        state.df.loc[i, 'signal_score'] = signal_score
        #current_atr_pct = state.df.loc[i, 'atr_pct']
        #state.df.loc[i,'signal_strength_vs_vol'] = signal_score / (current_atr_pct + 0.001)
        for score_name, score_value in individual_scores.items():
            state.df.loc[i, score_name] = score_value
        
        # Determinar direcciÃ³n

        # Determinar direcciÃ³n BASADO EN NUEVA LÃ“GICA
        if row.price_below_vwap and row.crosses_above_ema:
            direction = TradeDirection.LONG
        elif row.price_above_vwap and row.crosses_below_ema:
            direction = TradeDirection.SHORT
        else:
            return None
        
        # Verificar umbral dinÃ¡mico
        row_data = {
            'regularBear': getattr(row, 'regularBear', False),
            'hiddenBull': getattr(row, 'hiddenBull', False),
            'close': row.close,
            'ema200': row.ema200,
            'atr': row.atr,
            'target_direction': row.target_direction
        }
        
        short_threshold, long_threshold, _ = self.correlation.calculate_dynamic_thresholds(
            indicators=row_data, 
            direction=row_data['target_direction']
        )
                     
        
        # Validar score
        # threshold = long_threshold if direction == TradeDirection.LONG else short_threshold
        threshold = long_threshold
        

        if abs(signal_score) < 1:
            if self.logger:
                print(f"Signal rejected at {i}: score={signal_score:.2f} < threshold={threshold:.2f}")
            state.df.loc[i, 'trade_opened'] = 3  # Rejected
            return None
        
        if TradeDirection.LONG == direction:
            return None
            
        # Calcular nivel invÃ¡lido de TP
        if direction == TradeDirection.LONG:
            invalid_tp = entry_price + 1.3 * abs(entry_price - sl)
        else:
            invalid_tp = entry_price - 1.3 * abs(entry_price - sl)
        
        state.df.loc[i, 'invalid_tp_level'] = invalid_tp  # â† MOVER AQUÃ
        state.df.loc[i, 'trade_stop_loss'] = sl           # â† MOVER AQUÃ
        state.df.loc[i, 'trade_take_profit'] = tp         # â† MOVER AQUÃ
        state.df.loc[i, 'entry_price'] = entry_price      # â† MOVER AQUÃ (si no estÃ¡ ya)
        
        # Crear seÃ±al
        signal = Signal(
            index=i,
            direction=direction,
            entry_price=entry_price,
            stop_loss=sl,
            take_profit=tp,
            original_sl=original_sl,
            ema12_level=state.df.loc[i, 'ema15'],
            invalid_tp_level=invalid_tp,
            created_at=i,
            score=signal_score,
            ml_confidence=ml_confidence
        )
        
        if signal is not None and self.use_ml:
            is_valid, reason = self.validate_signal_with_ml(state, signal)

            if not is_valid:
                # Cancelar seÃ±al
                state.df.loc[i, 'signal_pending'] = None
                state.df.loc[i, 'signal_data'] = None
                state.df.loc[i, 'is_signal_pending'] = False
                state.df.loc[i, 'trade_opened'] = 4  # Rejected by ML
                state.df.loc[i, 'ml_rejection_reason'] = reason
    
                
                return None
            
        # Guardar en DataFrame
        state.df.loc[i, 'signal_pending'] = direction.value
        state.df.loc[i, 'signal_data'] = str(signal.__dict__)
        # state.df.loc[i, 'invalid_tp_level'] = invalid_tp
        state.df.loc[i, 'is_signal_pending'] = True
        # state.df.loc[i, 'trade_stop_loss'] = sl
        # state.df.loc[i, 'trade_take_profit'] = tp
        total_time = time.time() - start_time
        if self.logger:
            print(f"âœ… Signal created at {i}: {direction.name}, score={signal_score:.2f}")
        
        return signal