# managers/trade.py
from typing import Optional
from domain import Trade, Signal, TradeResult, TradeDirection, TradeStatus
from managers.state import BacktestState
import numpy as np
from collections import deque

class TradeManager:
    def __init__(self, commission_rate: float = 0.0015, logger=None, ml_predictor=None):
        self.commission_rate = commission_rate
        self.logger = logger
        self.ml_predictor = ml_predictor  # ← NUEVO
        self.trade_history = deque(maxlen=10)
    
    def activate_signal(
        self,
        state: BacktestState,
        row,
        signal: Signal,
        slippage_limit_pct: float = 0.003
    ) -> bool:
        """
        Activa una señal pendiente convirtiéndola en trade
        
        Returns:
            True si se activó, False si no
        """
        i = state.current_index
        
        # Verificar que se cruza la EMA
        can_activate = signal.can_activate(row.crosses_above_ema, row.crosses_below_ema)
        
        if not can_activate:
            return False
        
        # Verificar slippage
        price_diff_pct = abs(row.close - signal.entry_price) / signal.entry_price
        current_close = state.df.loc[i, 'close']
        #current_atr_pct = state.df.loc[i, 'atr_pct']
        #state.df.loc[i,'tp_distance_atr_ratio'] = (signal.take_profit - signal.entry_price) / (current_close * current_atr_pct / 100)
        if price_diff_pct > slippage_limit_pct:
            if self.logger:
                print(f"⚠️ Signal skipped at {i}: slippage {price_diff_pct*100:.2f}% > {slippage_limit_pct*100:.2f}%")
            return False
        
        # Crear trade
        state.active_trade = Trade(
            direction=signal.direction,
            entry_price=row.close,
            stop_loss=signal.stop_loss,
            take_profit=signal.take_profit,
            original_sl=signal.original_sl,
            original_tp=signal.take_profit,
            entry_index=i,
            status=TradeStatus.OPEN
        )
        
        # Actualizar DataFrame
        state.df.loc[i, 'trade_direction_at_open'] = signal.direction.value
        state.df.loc[i, 'entry_price'] = row.close
        state.df.loc[i, 'trade_opened'] = 1
        state.df.loc[i, 'valid_trade'] = 1
        state.df.loc[i, 'trade_stop_loss'] = signal.stop_loss
        state.df.loc[i, 'trade_take_profit'] = signal.take_profit
        # Marcar entrada en DataFrame
        state.df.loc[state.current_index, 'trade_entry_candle'] = True
        state.df.loc[state.current_index, 'trade_phase'] = 'active'
        
        # Limpiar señal pendiente
        state.pending_signal = None
        
        # Reset contadores de pivotes
        state.support_touch_count = 0
        state.resistance_touch_count = 0
        state.support_touched_index = -100
        state.resistance_touched_index = -100
        
        if self.logger:
            print(f"🚀 Trade activated at {i}: {signal.direction.name}, price={row.close:.2f}")
        
        self.trade_history.clear()
        self.early_exit_checked = False
        
        # Añadir la vela de entrada al historial
        self._add_candle_to_history(state, state.current_index)
        
        return True
    def _add_candle_to_history(self, state: BacktestState, index: int):
        """Añade una vela al historial del trade"""
        if index >= len(state.df):
            return
        
        candle_data = {
            'open': float(state.df.loc[index, 'open']),
            'high': float(state.df.loc[index, 'high']),
            'low': float(state.df.loc[index, 'low']),
            'close': float(state.df.loc[index, 'close']),
            'volume': float(state.df.loc[index, 'volume']),
            'timestamp': state.df.loc[index, 'timestamp'] if 'timestamp' in state.df.columns else index
        }
        self.trade_history.append(candle_data)

    def check_early_exit(self, state: BacktestState, row):
        """Verifica si cerrar temprano (después de 3 min)"""
        
        if state.active_trade is None:
            return None
        
        trade = state.active_trade
        i = state.current_index
        
        # Check 1: ML predictor
        if not hasattr(self, 'ml_predictor') or self.ml_predictor is None:
            return None
        
        # Check 2: Early-exit model cargado
        if not hasattr(self.ml_predictor, 'early_exit_model') or self.ml_predictor.early_exit_model is None:
            print(f"⚠️ Early-exit model not loaded")  # ← DEBUG
            return None
        
        # Check 3: Duración
        trade_duration = i - trade.entry_index
        if trade_duration != 3:
            return None
        
        # Check 4: Ya evaluado
        if hasattr(trade, 'early_exit_evaluated') and trade.early_exit_evaluated:
            print(f"⚠️ Early-exit already evaluated at {i}")  # ← DEBUG
            return None
        
        print(f"\n🔍 EARLY-EXIT EVALUATION at {i} (duration={trade_duration})")  # ← DEBUG
        
        # Obtener velas
        trade_candles = state.df.iloc[trade.entry_index:i+1].copy()
        print(f"   Trade candles: {len(trade_candles)} rows")  # ← DEBUG
        
        # Predecir
        result = self.ml_predictor.predict_early_exit(
            trade_candles, trade.entry_price, trade.take_profit, trade.stop_loss
        )
        
        print(f"   Result: {result}")  # ← DEBUG
        
        # Marcar como evaluado
        trade.early_exit_evaluated = True
        
        # Guardar en DataFrame (MÁS INFO)
        state.df.loc[i, 'early_exit_evaluated'] = True
        state.df.loc[i, 'early_exit_confidence'] = result['confidence']
        state.df.loc[i, 'early_exit_decision'] = result['reason']
        state.df.loc[i, 'early_exit_should_close'] = result['should_close']  # ← NUEVO
        
        if result['should_close']:
            exit_price = row.close
            
            print(f"🚨 SHOULD CLOSE! Returning (True, {exit_price}, 'early_exit')")  # ← DEBUG
            
            return (True, exit_price, 'early_exit')
        
        print(f"✅ Continue trading (confidence={result['confidence']:.3f})")  # ← DEBUG
        return None

    def check_and_close_trade(
        self,
        state: BacktestState,
        row,
        manage_open_trade_func,
        check_trade_exit_func
    ) -> bool:
        """
        Verifica si el trade debe cerrarse
        
        Returns:
            True si se cerró, False si continúa abierto
        """
        if state.active_trade is None:
            return False
        
        i = state.current_index
        trade = state.active_trade
        
        # Verificar early-exit si es el momento (minuto 3)
        early_exit_result = self.check_early_exit(state, row)
        
        # Si early-exit dice cerrar, forzar cierre
        if early_exit_result and early_exit_result[0]:
            _, exit_price, exit_reason = early_exit_result
            
            # Calcular P&L
            if trade.direction == TradeDirection.LONG:
                gross_pnl = (exit_price - trade.entry_price) / trade.entry_price
            else:
                gross_pnl = (trade.entry_price - exit_price) / trade.entry_price
            
            net_pnl = gross_pnl - self.commission_rate
            
            # Guardar resultado
            result = TradeResult(
                entry_index=trade.entry_index,
                exit_index=i,
                direction=trade.direction,
                entry_price=trade.entry_price,
                exit_price=exit_price,
                stop_loss=trade.stop_loss,
                take_profit=trade.take_profit,
                pnl_pct=net_pnl,
                exit_reason=exit_reason,
                result=1 if net_pnl > 0 else (-1 if net_pnl < 0 else 0),
                entry_timestamp=state.df.iloc[trade.entry_index]['timestamp'],
                exit_timestamp=state.df.iloc[i]['timestamp']
            )
            
            state.completed_trades.append(result)
            
            # Actualizar DataFrame
            state.df.loc[i, 'trade_status'] = TradeStatus.CLOSED.value
            state.df.loc[i, 'exit_price'] = exit_price
            state.df.loc[i, 'trade_pnl_pct'] = net_pnl
            state.df.loc[i, 'exit_reason'] = exit_reason
            
            if self.logger:
                print(f"🚨 Early-Exit closed at {i}: PnL={net_pnl*100:.2f}%")
            
            state.active_trade = None
            return True

        # ⭐ CRÍTICO: Usar el SL ACTUAL del trade
        current_sl = trade.stop_loss
        
        print(f"\n🔍 PRE-CHECK at {i}:")
        print(f"   trade.stop_loss: {trade.stop_loss:.2f}")
        print(f"   trade.original_sl: {trade.original_sl:.2f}")
        print(f"   breakeven_triggered: {trade.breakeven_triggered}")
        print(f"   partial_tp_achieved: {trade.partial_tp_achieved}")

        # Llamar a la función de gestión
        trade_closed, partial_open, partial_price, partial_dir, \
        new_sl, breakeven_triggered, partial_tp, pnl, \
        exit_reason, exit_price = manage_open_trade_func(
            state.df,
            i,
            row,
            trade.direction.value,
            trade.entry_price,
            current_sl,  # ← Usar current_sl explícito
            trade.take_profit,
            None,
            check_trade_exit_func,
            self.logger,
            trade.original_tp,
            trade.original_sl,
            trade.entry_price,
            trade.breakeven_triggered,
            trade.partial_tp_achieved
        )

        # ⭐ CRÍTICO: ACTUALIZAR EL SL DEL TRADE SI CAMBIÓ
        if new_sl != trade.stop_loss:
            old_sl = trade.stop_loss
            trade.stop_loss = new_sl
            print(f"   ✅ SL ACTUALIZADO: {old_sl:.2f} → {new_sl:.2f}")

        # Actualizar flags del trade
        trade.breakeven_triggered = breakeven_triggered
        trade.partial_tp_achieved = partial_tp

        # Actualizar DataFrame con estados
        state.df.loc[i, 'breakeven_triggered'] = breakeven_triggered
        state.df.loc[i, 'partial_tp_achieved'] = partial_tp
        state.df.loc[i, 'current_sl'] = trade.stop_loss  # ← AGREGAR PARA DEBUG

        # Calcular PNL
        if exit_price is None:
            exit_price = row.close

        if trade.direction == TradeDirection.LONG:
            gross_pnl = (exit_price - trade.entry_price) / trade.entry_price
        else:
            gross_pnl = (trade.entry_price - exit_price) / trade.entry_price

        net_pnl = gross_pnl - self.commission_rate

        # Procesar partial TP
        if partial_open:
            print(f"🎯 PROCESSING PARTIAL TRADE at {i}!")
            print(f"   Actualizando: breakeven_triggered = {breakeven_triggered}")
            print(f"   Actualizando: partial_tp_achieved = {partial_tp}")
            print(f"   Actualizando: stop_loss = {trade.stop_loss}")
            
            # Inicializar campos para protective stop
            trade.max_profit_since_partial = 0.0
            trade.protective_active = False
            
            # Guardar en DataFrame
            state.df.loc[i, 'max_profit_since_partial'] = 0.0
            state.df.loc[i, 'protective_active'] = False
            
            # Crear TradeResult para el 50% cerrado
            partial_result = TradeResult(
                entry_index=trade.entry_index,
                exit_index=i,
                direction=trade.direction,
                entry_price=trade.entry_price,
                exit_price=partial_price,
                stop_loss=trade.stop_loss,
                take_profit=trade.take_profit,
                pnl_pct=net_pnl,
                exit_reason='partial_tp',
                result=1,
                entry_timestamp=state.df.iloc[trade.entry_index]['timestamp'],
                exit_timestamp=state.df.iloc[i]['timestamp']
            )
            
            state.completed_trades.append(partial_result)
            
            # Convertir a trade parcial
            trade.to_partial(partial_price)
            
            return False  # No cerrado completamente

        # Si no es partial, verificar cierre completo
        if not trade_closed:
            return False
        
        self._add_candle_to_history(state, i)

        # ⭐ CATEGORIZAR EXIT REASON CORRECTAMENTE
        if exit_reason == 'stop_loss' and trade.breakeven_triggered:
            if abs(exit_price - trade.entry_price) < 1.0:  # Dentro de $1
                exit_reason = 'breakeven'
                print(f"   🟡 Recategorizado como BREAKEVEN")

        # Guardar resultado
        result = TradeResult(
            entry_index=trade.entry_index,
            exit_index=i,
            direction=trade.direction,
            entry_price=trade.entry_price,
            exit_price=exit_price,
            stop_loss=trade.stop_loss,
            take_profit=trade.take_profit,
            pnl_pct=net_pnl,
            exit_reason=exit_reason,
            result=1 if net_pnl > 0 else (-1 if net_pnl < 0 else 0),
            entry_timestamp=state.df.iloc[trade.entry_index]['timestamp'],
            exit_timestamp=state.df.iloc[i]['timestamp']
        )

        state.completed_trades.append(result)
        
        # Actualizar DataFrame
        state.df.loc[i, 'trade_status'] = TradeStatus.CLOSED.value
        state.df.loc[i, 'exit_price'] = exit_price
        state.df.loc[i, 'trade_pnl_pct'] = net_pnl
        state.df.loc[i, 'exit_reason'] = exit_reason
        
        if self.logger:
            print(f"🔴 Trade closed at {i}: PnL={net_pnl*100:.2f}%, reason={exit_reason}")
        
        state.active_trade = None
        
        return True