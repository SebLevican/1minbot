# managers/partial.py
from domain import TradeResult, TradeDirection
from managers.state import BacktestState
from domain import TradeStatus

# managers/partial.py (añadir al inicio de la clase PartialTradeManager)
class PartialTradeManager:
    def __init__(self, logger=None, ml_predictor=None, use_extend_model=False):
        self.logger = logger
        self.ml_predictor = ml_predictor
        self.use_extend_model = use_extend_model
    
    def _check_protective_stop(self, state: BacktestState, row, trade) -> tuple[bool, str, float]:
        """
        Implementa la lógica del protective stop después de partial TP
        
        Returns:
            tuple: (should_close, exit_reason, exit_price)
        """
        i = state.current_index
        
        # Paso 1: Verificar si estamos en trade parcial con TP alcanzado
        if not trade.is_partial or not trade.partial_tp_achieved:
            return False, "", 0.0
        
        # Paso 2: Calcular profit actual
        current_profit = trade.calculate_current_profit(row.close)
        
        # Paso 3: Actualizar max profit
        trade.update_max_profit(row.close)
        
        # Paso 4: Verificar activación de protective stop
        protective_activated = trade.check_protective_activation(row.close)
        
        # Guardar en DataFrame para análisis
        state.df.loc[i, 'current_profit_pct'] = current_profit
        state.df.loc[i, 'max_profit_since_partial'] = trade.max_profit_since_partial
        state.df.loc[i, 'protective_active'] = trade.protective_active
        
        if trade.protective_active:
            # Calcular protective SL level para registro
            if trade.direction == TradeDirection.LONG:
                protective_sl_level = trade.partial_entry_price * (1 + trade.protective_sl_pct)
            else:  # SHORT
                protective_sl_level = trade.partial_entry_price * (1 - trade.protective_sl_pct)
            
            state.df.loc[i, 'protective_sl_level'] = protective_sl_level
            
            # Paso 5: Verificar si el precio tocó el SL
            if (trade.direction == TradeDirection.LONG and row.low <= trade.stop_loss) or \
               (trade.direction == TradeDirection.SHORT and row.high >= trade.stop_loss):
                
                # Usar el stop loss como precio de salida
                if trade.direction == TradeDirection.LONG:
                    exit_price = min(trade.stop_loss, row.low)
                else:  # SHORT
                    exit_price = max(trade.stop_loss, row.high)
                
                print(f"   🛡️ PROTECTIVE STOP alcanzado!")
                print(f"      Exit price: {exit_price:.2f}")
                print(f"      Profit mínimo garantizado: {trade.protective_sl_pct*100:.4f}%")
                
                return True, 'protective_stop', exit_price
        
        return False, "", 0.0
    
    # managers/partial.py (añadir al final de la clase)
    def _close_partial_trade(self, state: BacktestState, i: int, trade, exit_price: float, exit_reason: str):
        """Helper para cerrar trade parcial"""
        
        # Calcular P&L final
        if trade.direction == TradeDirection.LONG:
            pnl = (exit_price - trade.partial_entry_price) / trade.partial_entry_price
        else:
            pnl = (trade.partial_entry_price - exit_price) / trade.partial_entry_price
        
        # Asegurar profit mínimo del protective stop
        if exit_reason == 'protective_stop' and pnl < trade.protective_sl_pct:
            print(f"   ⚠️ Adjusting exit to guarantee min profit")
            if trade.direction == TradeDirection.LONG:
                exit_price = trade.partial_entry_price * (1 + trade.protective_sl_pct)
            else:
                exit_price = trade.partial_entry_price * (1 - trade.protective_sl_pct)
            pnl = trade.protective_sl_pct
        
        # Crear TradeResult
        partial_result = TradeResult(
            entry_index=trade.entry_index,
            exit_index=i,
            direction=trade.direction,
            entry_price=trade.partial_entry_price,
            exit_price=exit_price,
            stop_loss=trade.stop_loss,
            take_profit=trade.take_profit,
            pnl_pct=pnl,
            exit_reason=exit_reason,
            result=1 if pnl > 0 else (-1 if pnl < 0 else 0),
            entry_timestamp=state.df.iloc[trade.entry_index]['timestamp'],
            exit_timestamp=state.df.iloc[i]['timestamp']
        )
        
        # Agregar a completed trades
        state.completed_trades.append(partial_result)
        
        # Guardar en DataFrame
        state.df.loc[i, 'trade_status'] = TradeStatus.CLOSED.value
        state.df.loc[i, 'exit_price'] = exit_price
        state.df.loc[i, 'trade_pnl_pct'] = pnl
        state.df.loc[i, 'exit_reason'] = exit_reason
        state.df.loc[i, 'trade_result'] = 1 if pnl > 0 else (-1 if pnl < 0 else 0)
        
        # Marcar protective triggered si aplica
        if exit_reason == 'protective_stop':
            state.df.loc[i, 'protective_triggered'] = True
        
        # Limpiar trade
        state.active_trade = None
        
        if self.logger:
            print(f"🛡️ Protective stop closed at {i}: PnL={pnl*100:.4f}%, reason={exit_reason}")

    def check_and_close_partial(self, state: BacktestState, row, should_close_remaining_partial_func) -> bool:
        if not state.in_partial_trade:
            return False
        
        i = state.current_index
        trade = state.active_trade
        
        # Primero, verificar protective stop
        should_close_protective, exit_reason_protective, exit_price_protective = \
            self._check_protective_stop(state, row, trade)
        
        if should_close_protective:
            # Cerrar por protective stop
            self._close_partial_trade(state, i, trade, exit_price_protective, exit_reason_protective)
            return True
        
        # Si no hay protective stop, continuar con la lógica original
        print(f"🔍 PARTIAL DEBUG at {i}:")
        print(f"   Current price: {row.close:.2f}")
        print(f"   High: {row.high:.2f}, Low: {row.low:.2f}")
        print(f"   Entry: {trade.entry_price:.2f}, Partial entry: {trade.partial_entry_price:.2f}")
        print(f"   Original TP: {trade.take_profit:.2f}")
        print(f"   Current SL: {trade.stop_loss:.2f}")
        print(f"   Breakeven triggered? {trade.breakeven_triggered}")
        print(f"   At profit? {row.low < trade.take_profit}")
        print(f"   Protective active? {trade.protective_active}")
        print(f"   Max profit since partial: {trade.max_profit_since_partial*100:.4f}%")
        
        should_close = should_close_remaining_partial_func(
            state.df,                    # df
            i,                          # i  
            row,                        # row
            trade,                      # trade
            trade.direction.value,      # direction
            trade.partial_entry_price,  # partial_entry_price
            trade.stop_loss,            # stop_loss
            ml_predictor=self.ml_predictor,
            use_extend_model=self.use_extend_model
        )
        
        print(f"DEBUG - should_close type: {type(should_close)}")
        print(f"DEBUG - should_close value: {should_close}")
        
        # Inicializar variables
        close_decision = False
        exit_reason = "unknown"
        exit_price = row.close
        
        # Manejar diferentes tipos de retorno
        if isinstance(should_close, tuple):
            close_decision, exit_reason, exit_price = should_close
            
            # âœ… CORRECCIÃ“N: Re-clasificar partial_close con P&L ~0 como breakeven
            if exit_reason == 'partial_close':
                # Calcular P&L aproximado
                if trade.direction == TradeDirection.SHORT:
                    pnl_pct = (trade.partial_entry_price - exit_price) / trade.partial_entry_price
                else:
                    pnl_pct = (exit_price - trade.partial_entry_price) / trade.partial_entry_price
                
                if abs(pnl_pct) < 0.0001:  # Menos de 0.01%
                    exit_reason = 'breakeven'
                    exit_price = trade.entry_price  # Usar entry price para breakeven exacto
                    print(f"ðŸ”„ Re-clasificado partial_close â†’ breakeven (PnL: {pnl_pct*100:.4f}%)")
            
            # âœ… CORRECCIÃ“N: Si es stop_loss pero el SL estÃ¡ en entry_price, es breakeven
            elif exit_reason == 'stop_loss':
                if hasattr(trade, 'stop_loss') and abs(trade.stop_loss - trade.entry_price) < 1.0:
                    exit_reason = 'breakeven'
                    exit_price = trade.entry_price  # Usar entry price para breakeven exacto
                    print(f"ðŸ”„ Re-clasificado stop_loss â†’ breakeven (SL en entry)")
            
            # âœ… CORRECCIÃ“N: Si ya es breakeven, asegurar exit_price correcto
            elif exit_reason == 'breakeven':
                exit_price = trade.entry_price
                print(f"ðŸ”„ Ajustando exit_price a breakeven exacto: {exit_price:.2f}")
                
        else:
            # Si no es tupla, asumir que es booleano
            close_decision = should_close
        
        if not close_decision:
            return False

        print(f"ðŸ”¸ PARTIAL CLOSED! Reason: {exit_reason}")

        # Calcular P&L final
        if trade.direction == TradeDirection.LONG:
            pnl = (exit_price - trade.partial_entry_price) / trade.partial_entry_price
        else:
            pnl = (trade.partial_entry_price - exit_price) / trade.partial_entry_price
        
        # Crear TradeResult con la razÃ³n CORRECTA
        partial_result = TradeResult(
            entry_index=trade.entry_index,
            exit_index=i,
            direction=trade.direction,
            entry_price=trade.partial_entry_price,
            exit_price=exit_price,
            stop_loss=trade.stop_loss,
            take_profit=trade.take_profit,
            pnl_pct=pnl,
            exit_reason=exit_reason,  # â† Usar la razÃ³n corregida, NO 'partial_close'
            result=1 if pnl > 0 else (-1 if pnl < 0 else 0),  # â† 0 para breakeven
            entry_timestamp=state.df.iloc[trade.entry_index]['timestamp'],
            exit_timestamp=state.df.iloc[i]['timestamp']
        )
        
        # Agregar a completed trades
        state.completed_trades.append(partial_result)
        
        # Guardar en DataFrame
        state.df.loc[i, 'trade_status'] = TradeStatus.CLOSED.value
        state.df.loc[i, 'exit_price'] = exit_price
        state.df.loc[i, 'trade_pnl_pct'] = pnl
        state.df.loc[i, 'exit_reason'] = exit_reason  # â† Usar razÃ³n corregida
        state.df.loc[i, 'trade_result'] = 1 if pnl > 0 else (-1 if pnl < 0 else 0)
        
        # Limpiar trade
        state.active_trade = None
    
        if self.logger:
            print(f"ðŸ”¸ Partial trade closed at {i}: PnL={pnl*100:.2f}%, reason={exit_reason}")
        
        return True