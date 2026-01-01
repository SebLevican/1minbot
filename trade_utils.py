"""
trade_utils.py - Utilidades para gestión de trades
Refactorizado para usar sistema de logging unificado
"""

import pandas as pd
import numpy as np
from datetime import datetime

# ==================================================
# FUNCIONES DE ANÁLISIS DE TENDENCIA
# ==================================================

def manage_partial_trade(
    i, row, previous_row, partial_direction,
    open_price, original_open_price_at_partial, trades_result,
    trade_status, trade_stop_loss, should_close_remaining_partial,
    logger, current_active_stop_loss, df
):
    """
    Gestiona un trade parcial (cuando se cerró el 75% y queda el 25%).
    
    Args:
        logger: Logger para registrar eventos (puede ser None)
    
    Returns:
        bool: True si el trade se cerró completamente, False si continúa
    """
    trade_status[i] = "partial_open"
    trade_stop_loss[i] = current_active_stop_loss

    should_close, partial_result = should_close_remaining_partial(
        row, previous_row, partial_direction, original_open_price_at_partial, df, i
    )

    trade_closed = False
    if should_close:
        trades_result[i] += partial_result
        trade_status[i] = "closed"
        trade_closed = True
        
        if logger:
            logger.info(
                f"Cierre del 25% restante en index {i}",
                [f"Resultado adicional: {partial_result}"]
            )

    return trade_closed



def check_trend_ema12(df, i):
    """Analiza la tendencia basándose en la EMA12."""
    if i < 1:
        return "sin_datos"

    ema12_actual = df.loc[i, 'ema12']
    ema12_anterior = df.loc[i - 1, 'ema12']
    precio_actual = df.loc[i, 'close']

    if ema12_actual > ema12_anterior and precio_actual > ema12_actual:
        return 1  # "alcista"
    elif ema12_actual < ema12_anterior and precio_actual < ema12_actual:
        return -1  # "bajista"
    else:
        return 0  # "neutral"


def is_ema12_flattening(df, current_index, period=5, threshold_pct=0.0005):
    """
    Checks if the EMA12 has flattened over the specified period.

    Args:
        df (pd.DataFrame): The DataFrame containing the 'ema12' column.
        current_index (int): The current row index.
        period (int): The number of previous candles to consider.
        threshold_pct (float): The maximum percentage difference allowed
                                between the highest and lowest EMA12 value
                                in the period to be considered flat.
                                (e.g., 0.0005 for 0.05%).

    Returns:
        bool: True if the EMA12 is considered flat, False otherwise.
    """
    if current_index < period:
        return False

    ema_values = [df.loc[current_index - i, 'ema12'] for i in range(period + 1)]

    if not ema_values:
        return False

    ema_range = max(ema_values) - min(ema_values)
    current_ema = ema_values[-1]

    if current_ema == 0:
        return ema_range == 0
    else:
        percentage_range = ema_range / abs(current_ema)
        return percentage_range <= threshold_pct




    
    # Tu código actual hasta la línea de exit_result...
    
    # ✅ AGREGAR: Check trailing logic ANTES de check_trade_exit normal
   
    
    # Continuar con tu lógica normal de check_trade_exit...
    # ... resto de tu código actual

# ==================================================
# GESTIÓN DE TRADES ABIERTOS
# ==================================================

def manage_open_trade(
    df, i, row, trade_direction, open_price, active_stop_loss,
    active_take_profit, reduced_be,
    check_trade_exit, logger, original_take_profit, original_stop_loss,
    original_open_price, was_near_sl=False, breakeven_triggered=False, 
    partial_tp_achieved=False
):
    """
    Gestiona un trade activo, verificando condiciones de salida.
    
    Returns:
        tuple: (trade_closed, partial_trade_open, partial_entry_price, 
                partial_direction, active_stop_loss, breakeven_triggered,
                partial_tp_achieved, profit_loss, exit_reason, current_exit_price)
    """
    # Constantes para tipos de cierre
    TP_LONG = 1
    TP_SHORT = -1
    SL_LONG = -2
    SL_SHORT = -3
    BE = 2
    current_exit_price = None



    # Validación inicial
    if active_stop_loss is None or active_take_profit is None:
        if logger:
            logger.error(
                f'Invalid SL/TP in manage_open_trade at index {i}',
                [f'active_stop_loss: {active_stop_loss}', 
                 f'active_take_profit: {active_take_profit}']
            )
        return True, False, None, None, None, False, partial_tp_achieved, 0, None, None

    if logger:
        logger.debug(
            f"Trade abierto en index {i}",
            [f"Active SL: {active_stop_loss}", f"Active TP: {active_take_profit}"]
        )

    # ✅ Actualizar estado EN EL DATAFRAME (no en listas)
    df.loc[i, 'trade_stop_loss'] = active_stop_loss
    df.loc[i, 'trade_take_profit'] = active_take_profit
    df.loc[i, 'trade_status'] = "open"

    # Actualizar métricas de trade activo
    if trade_direction == 1:  # LONG
        current_profit = (row.close - open_price) / open_price
    else:  # SHORT
        current_profit = (open_price - row.close) / open_price

    df.loc[i, 'current_profit_pct'] = current_profit
    df.loc[i, 'time_in_trade'] = i - (df[df['trade_entry_candle'] == True].index[-1] if any(df['trade_entry_candle']) else i)

    # Actualizar máximo profit
    if 'max_profit_since_entry' not in df.columns or pd.isna(df.loc[i-1, 'max_profit_since_entry']):
        max_profit = current_profit
    else:
        max_profit = max(df.loc[i-1, 'max_profit_since_entry'], current_profit)
    df.loc[i, 'max_profit_since_entry'] = max_profit
    # df.loc[i, 'reduced_be'] = reduced_be  # Si tienes esta columna

    trade_closed = False
    partial_trade_open = False
    partial_entry_price = None
    partial_direction = None
    profit_loss = 0
    exit_reason = None

    # Verificar condiciones de salida
    exit_result = check_trade_exit(
        row, trade_direction, active_stop_loss, active_take_profit,
        original_take_profit, original_stop_loss, original_open_price, logger
    )

    trailing_result = check_trailing_logic(
        df, i, row, trade_direction, open_price, active_stop_loss, 
        active_take_profit, original_take_profit, breakeven_triggered, partial_tp_achieved
    )

    # Actualizar estados en DataFrame
    df.loc[i, 'breakeven_triggered'] = breakeven_triggered
    df.loc[i, 'partial_tp_achieved'] = partial_tp_achieved
    
    new_sl, breakeven_triggered, partial_tp_achieved, partial_should_open, partial_price, should_exit, exit_reason, exit_price = trailing_result
    
    # Si trailing logic dice que debe salir, úsalo
    if should_exit:
        trade_closed = True
        current_exit_price = exit_price
        df.loc[i, 'trade_result'] = 2 if exit_reason == 'trailing_stop' else 0
        df.loc[i, 'trade_status'] = "closed"
        
        return (trade_closed, partial_should_open, partial_price, trade_direction,
                new_sl, breakeven_triggered, partial_tp_achieved, 0, exit_reason, current_exit_price)
    
    # Si debe abrir partial, configurarlo
    if partial_should_open:
        print(f"🎯 EJECUTANDO PARTIAL TP en index {i}!")
        return (False, True, partial_price, trade_direction,
                new_sl, breakeven_triggered, partial_tp_achieved, 0, 'partial_tp', partial_price)  
    
    # Actualizar SL si cambió
    active_stop_loss = new_sl

    if isinstance(exit_result, tuple) and exit_result[0]:
        reason_code = exit_result[1]
        current_exit_price = exit_result[2]
        
        if reason_code == TP_LONG:
            df.loc[i, 'trade_result'] = TP_LONG  # ✅ Actualizar DataFrame
            exit_reason = 'TP'
            trade_closed = True
            df.loc[i, 'trade_status'] = "closed"
            if logger:
                logger.info(f"LONG TP alcanzado en {i}", [f"Exit price: {current_exit_price}"])

        elif reason_code == TP_SHORT:
            df.loc[i, 'trade_result'] = TP_SHORT
            exit_reason = 'TP'
            trade_closed = True
            df.loc[i, 'trade_status'] = "closed"
            if logger:
                logger.info(f"SHORT TP alcanzado en {i}", [f"Exit price: {current_exit_price}"])

        elif reason_code == SL_LONG:
            df.loc[i, 'trade_result'] = SL_LONG
            exit_reason = 'SL'
            trade_closed = True
            df.loc[i, 'trade_status'] = "closed"
            if logger:
                logger.warning(f"LONG SL alcanzado en {i}", [f"Exit price: {current_exit_price}"])

        elif reason_code == SL_SHORT:
            df.loc[i, 'trade_result'] = SL_SHORT
            exit_reason = 'SL'
            trade_closed = True
            df.loc[i, 'trade_status'] = "closed"
            if logger:
                logger.warning(f"SHORT SL alcanzado en {i}", [f"Exit price: {current_exit_price}"])

        elif reason_code == BE:
            df.loc[i, 'trade_result'] = BE
            exit_reason = 'BE'
            trade_closed = True
            df.loc[i, 'trade_status'] = "closed"
            if logger:
                logger.info(f"Breakeven alcanzado en {i}", [f"Exit price: {current_exit_price}"])

    return (trade_closed, partial_trade_open, partial_entry_price, partial_direction, 
            active_stop_loss, breakeven_triggered, partial_tp_achieved, profit_loss, 
            exit_reason, current_exit_price)



def hybrid_exit_decision_row_by_row(df, current_idx, row, trade, direction):
    """
    Decisión híbrida para un solo row - adaptado para backtesting row-by-row
    
    Returns:
        dict: {
            'should_exit': bool,
            'exit_reason': str,
            'exit_price': float,
            'system_mode': str,
            'confirmation_count': int
        }
    """

    # Obtener o inicializar estado de confirmaciones
    if not hasattr(trade, 'reversal_signal_count'):
        trade.reversal_signal_count = 0
    
    # Calcular profit actual
    entry_price = trade.entry_price
    current_price = row.close
    current_profit_pct = (current_price - entry_price) / entry_price
    
    if direction != 'LONG':
        current_profit_pct = -current_profit_pct
    
    # 1. DETERMINAR SISTEMA MODE Y THRESHOLD
    base_threshold = 0.2
    
    if current_profit_pct < -0.002:  # Pérdida > 0.2%
        dynamic_threshold = base_threshold * 0.3  # 0.06
        system_mode = "LOSS_CUTTING"
        confirmation_needed = 1  # Salir rápido de pérdidas
        
    elif current_profit_pct > 0.001:  # Ganancia > 0.1%
        dynamic_threshold = base_threshold * 2.5  # 0.5
        system_mode = "PROFIT_RIDING"
        confirmation_needed = 5  # Alta confirmación para mantener ganancias
        
    else:  # Zona neutral (-0.2% a +0.1%)
        dynamic_threshold = base_threshold * 2.5  # 0.5
        system_mode = "NEUTRAL"
        confirmation_needed = 3  # Confirmación moderada
    
    # 2. OBTENER SCORES CONTEXTUALES
    try:
        favorable_score = df.iloc[current_idx].get('favorable_score', 0.5)
        reversal_score = df.iloc[current_idx].get('reversal_score', 0.5)
    except:
        # Fallback si no existen las columnas
        favorable_score = 0.5
        reversal_score = 0.5
    
    score_diff = reversal_score - favorable_score
    
    # 3. LÓGICA DE CONFIRMACIÓN
    if score_diff > dynamic_threshold:
        trade.reversal_signal_count += 1
        signal_detected = True
        
        # Solo salir después de X confirmaciones consecutivas
        if trade.reversal_signal_count >= confirmation_needed:
            should_exit = True
            exit_reason = f"HYBRID_EXIT_{system_mode}_CONFIRMED_{confirmation_needed}X"
            exit_price = current_price
        else:
            should_exit = False
            exit_reason = f"SIGNAL_DETECTED_{trade.reversal_signal_count}/{confirmation_needed}"
            exit_price = None
            
    else:
        # Reset counter si no hay señal
        trade.reversal_signal_count = 0
        should_exit = False
        exit_reason = "NO_SIGNAL"
        exit_price = None
        signal_detected = False
    
    return {
        'should_exit': should_exit,
        'exit_reason': exit_reason,
        'exit_price': exit_price,
        'system_mode': system_mode,
        'confirmation_count': trade.reversal_signal_count,
        'confirmation_needed': confirmation_needed,
        'signal_detected': signal_detected,
        'score_diff': score_diff,
        'dynamic_threshold': dynamic_threshold,
        'current_profit_pct': current_profit_pct * 100
    }


# ==================================================
# GESTIÓN DE TRADES PARCIALES
# ==================================================

def check_trailing_logic(
    df, i, row, direction, entry_price, current_sl, current_tp,
    original_tp, breakeven_triggered, partial_tp_achieved
):
    """
    Lógica separada para trailing stop y partial trades
    
    Returns:
        tuple: (new_sl, breakeven_triggered, partial_tp_achieved, 
                partial_should_open, partial_price, should_exit, exit_reason, exit_price)
    """
    
    new_sl = current_sl
    partial_should_open = False
    partial_price = None
    should_exit = False
    exit_reason = None
    exit_price = None

    if direction == 1:
        direction = 'LONG'

    if direction == 'LONG':
        # [... código LONG sin cambios ...]
        if row.low <= current_sl:
            actual_exit_price = min(row.low, current_sl)
            return (current_sl, breakeven_triggered, partial_tp_achieved, 
                    False, None, True, 'stop_loss', actual_exit_price)
        
        if row.high >= original_tp and not partial_tp_achieved:
            partial_should_open = True
            partial_price = original_tp
            partial_tp_achieved = True
            new_sl = entry_price
            breakeven_triggered = True
            df.loc[i, 'partial_tp_candle'] = True
            df.loc[i, 'trade_phase'] = 'partial_triggered'
            df.loc[i, 'partial_tp_achieved'] = True
            
        elif breakeven_triggered:
            if row.high > original_tp:
                buffer_zone = entry_price * 0.0025
                if row.low >= (entry_price - buffer_zone):
                    max_high = max([df.iloc[j]['high'] for j in range(max(0, i-20), i+1)])
                    trailing_stop = max_high * (1 - 0.002)
                    new_sl = max(entry_price, trailing_stop)
                    df.loc[i, 'trailing_active'] = True
                    df.loc[i, 'trade_phase'] = 'trailing_active'
                    df.loc[i, 'trailing_sl_update'] = True
                    
                    if row.high > original_tp:
                        df.loc[i, 'price_above_tp'] = True
                        extension = (row.high - original_tp) / original_tp
                        df.loc[i, 'extension_after_tp_pct'] = extension
                    
                    if row.low <= new_sl:
                        should_exit = True
                        exit_reason = 'trailing_stop'
            else:
                if row.low <= entry_price:
                    should_exit = True
                    exit_reason = 'breakeven'
 
    else:  # SHORT
        # ========== 1. CHECK STOP LOSS ==========
        if row.high >= current_sl:
            actual_exit_price = max(row.high, current_sl)
            return (current_sl, breakeven_triggered, partial_tp_achieved, 
                   False, None, True, 'stop_loss', actual_exit_price)
        
        # ========== 2. CHECK PARTIAL TP (1:1) ==========
        if row.low <= original_tp and not partial_tp_achieved:
            # ¡Llegó a ratio 1:1!
            partial_should_open = True
            partial_price = original_tp
            partial_tp_achieved = True
            new_sl = entry_price  # Move to breakeven
            breakeven_triggered = True
            
            # Marcar partial TP
            df.loc[i, 'partial_tp_candle'] = True
            df.loc[i, 'trade_phase'] = 'partial_triggered'
            df.loc[i, 'partial_tp_achieved'] = True
            
            print(f"✅ SHORT Partial TP en {i}: Price={row.low:.2f}, TP={original_tp:.2f}")
        
        # ========== 3. TRAILING STOP (después de BE) ==========
        elif breakeven_triggered:
            # ✅ Verificar si el precio bajó del TP (en profit)
            current_price = row.low  # Para SHORT, low indica el profit máximo alcanzado
            at_profit = current_price < original_tp
            
            if at_profit:
                # 🚀 MODO TRAILING: El precio bajó del TP, activar trailing stop
                
                TRAILING_PERCENTAGE = 0.003  # 5% trailing distance
                
                # Encontrar el MÍNIMO de las últimas 5 velas
                lookback_period = 4
                start_idx = max(0, i - lookback_period)
                lows = [df.iloc[j]['low'] for j in range(start_idx, i + 1)]
                min_low = min(lows)
                
                # Trailing stop: 5% POR ENCIMA del mínimo
                trailing_stop = min_low * (1 + TRAILING_PERCENTAGE)
                
                # ⭐ CORRECCIÓN CRÍTICA: Para SHORT en profit, el SL debe poder BAJAR del entry_price
                # Solo comparamos con current_sl, NO con entry_price
                new_sl = min(current_sl, trailing_stop)
                
                # Marcar trailing activo
                df.loc[i, 'trailing_active'] = True
                df.loc[i, 'trailing_sl_update'] = (new_sl != current_sl)
                
                # Calcular extensión después del TP
                extension = (original_tp - current_price) / original_tp * 100
                df.loc[i, 'extension_after_tp_pct'] = extension
                
                # Check si tocó el trailing stop
                if row.high >= new_sl:
                    should_exit = True
                    exit_price = max(row.high, new_sl)
                    
                    # ⭐ CORRECCIÓN CRÍTICA: Determinar razón basado en el SL real
                    # Si el SL está en entry_price, es breakeven
                    # Si el SL está DEBAJO del entry_price, es partial_close con profit
                    tolerance = entry_price * 0.0001  # 0.01% de tolerancia
                    
                    if abs(new_sl - entry_price) < tolerance:
                        exit_reason = 'breakeven'
                        exit_price = entry_price  # Usar entry exacto para breakeven
                    else:
                        exit_reason = 'partial_close'
                
            else:
                # 🟡 MODO CONSERVADOR: El precio NO bajó del TP todavía
                # Mantener SL en breakeven hasta que baje del TP
                
                new_sl = entry_price
                
                # Solo cerrar si toca el breakeven
                if row.high >= entry_price:
                    should_exit = True
                    exit_reason = 'breakeven'
                    exit_price = entry_price
        
    return (new_sl, breakeven_triggered, partial_tp_achieved, 
            partial_should_open, partial_price, should_exit, exit_reason, exit_price)

# ==================================================
# VERIFICACIÓN DE ENTRADA A TRADES
# ==================================================

def check_trade_entry(
    i, row, previous_row, support_touched_index, resistance_touched_index,
    support_series, resistance_series, df,
    support_touch_count=0, resistance_touch_count=0,
    touch_memory=10, tolerance=0.001, logger=None
):
    """
    VERSION SIMPLIFICADA - Solo verifica cruce de EMA y SL/TP válidos
    """
    
    # ============================================
    # SOLO VERIFICAR: ¿Cruza la EMA?
    # ============================================
    if not (row.crosses_above_ema or row.crosses_below_ema):
        return (False, None, None, None, None, None, 
                support_touched_index, resistance_touched_index, 
                support_touch_count, resistance_touch_count, False)
    
    # ============================================
    # CALCULAR SL Y TP
    # ============================================
    stop_loss, take_profit, valid_trade, to_break_even = calculate_stop_loss_take_profit(
        row=row,
        crosses_above_ema=row.crosses_above_ema,
        crosses_below_ema=row.crosses_below_ema,
        support_series=support_series,
        resistance_series=resistance_series,
        logger=logger
    )
    
    # ============================================
    # VALIDAR SL/TP
    # ============================================
    if not valid_trade or stop_loss is None or take_profit is None:
        if logger:
            logger.debug(
                f"Trade inválido en {i}",
                [f"SL: {stop_loss}", f"TP: {take_profit}", f"Valid: {valid_trade}"]
            )
        return (False, None, None, None, None, None, 
                support_touched_index, resistance_touched_index, 
                support_touch_count, resistance_touch_count, False)
    
    # ============================================
    # ✅ SEÑAL VÁLIDA
    # ============================================
    open_price = row.ema12
    
    if logger:
        logger.debug(
            f"✅ Señal válida en {i}",
            [f"Entry: {open_price}", f"SL: {stop_loss}", f"TP: {take_profit}"]
        )
    
    return (True, open_price, stop_loss, take_profit, to_break_even, stop_loss,
            support_touched_index, resistance_touched_index, 
            support_touch_count, resistance_touch_count, True)



# def check_trade_entry(
#     i, row, previous_row, support_touched_index, resistance_touched_index,
#     support_series, resistance_series, df,
#     support_touch_count=0, resistance_touch_count=0,
#     touch_memory=10, tolerance=0.001, logger=None
# ):
#     """
#     Evalúa si se debe abrir un trade en la vela actual.
    
#     Args:
#         logger: Logger para registrar eventos (puede ser None)
    
#     Returns:
#         tuple: (should_enter_trade, entry_price, stop_loss, take_profit, 
#                 to_break_even, original_stop_loss, updated_support_touched_index, 
#                 updated_resistance_touched_index, support_touch_count, 
#                 resistance_touch_count, can_open)
#     """
#     if row.crosses_above_ema or row.crosses_below_ema:
#         # Calcular SL/TP básico
#         stop_loss, take_profit, valid_trade, to_break_even = calculate_stop_loss_take_profit(
#             row=row,
#             crosses_above_ema=row.crosses_above_ema,
#             crosses_below_ema=row.crosses_below_ema,
#             support_series=support_series,
#             resistance_series=resistance_series,
#             logger=logger
#         )
        
#         if valid_trade and stop_loss is not None and take_profit is not None:
#             return (True, row.ema12, stop_loss, take_profit, to_break_even, stop_loss,
#                     -100, -100, 0, 0, True)
    
#     # Si no cruza EMA, no hay señal
#     return (False, None, None, None, None, None, -100, -100, 0, 0, False)
#     updated_support_touched_index = support_touched_index
#     updated_resistance_touched_index = resistance_touched_index
#     current_support_touch_count = support_touch_count
#     current_resistance_touch_count = resistance_touch_count

#     resistance_pivot = row.resistance_pivot
#     support_pivot = row.support_pivot
#     current_price = row.close
#     pivot_tolerance = 0.002
#     max_touch_validity = 50

#     # Lógica de Conteo de Toques
#     touched_support = False
#     if (support_pivot is not None and 
#         (abs(current_price - support_pivot) <= support_pivot * pivot_tolerance or 
#          (row.low <= support_pivot * (1 + tolerance) and 
#           row.high >= support_pivot * (1 - tolerance))) and 
#         current_price > support_pivot):
        
#         touched_support = True
#         if updated_support_touched_index != i:
#             current_support_touch_count += 1
#             updated_support_touched_index = i
            
#             if logger:
#                 logger.debug(
#                     f"Toque de soporte en {i}",
#                     [f"Precio: {current_price}", f"Soporte: {support_pivot}"]
#                 )

#     touched_resistance = False
#     if (resistance_pivot is not None and 
#         (abs(current_price - resistance_pivot) <= resistance_pivot * pivot_tolerance or 
#          (row.low <= resistance_pivot * (1 + tolerance) and 
#           row.high >= resistance_pivot * (1 - tolerance))) and 
#         current_price < resistance_pivot):
        
#         touched_resistance = True
#         if updated_resistance_touched_index != i:
#             current_resistance_touch_count += 1
#             updated_resistance_touched_index = i
            
#             if logger:
#                 logger.debug(
#                     f"Toque de resistencia en {i}",
#                     [f"Precio: {current_price}", f"Resistencia: {resistance_pivot}"]
#                 )

#     # Lógica de Vencimiento de Toques
#     if (updated_support_touched_index != -100 and 
#         (i - updated_support_touched_index) > max_touch_validity):
#         current_support_touch_count = 0
#         updated_support_touched_index = -100

#     if (updated_resistance_touched_index != -100 and 
#         (i - updated_resistance_touched_index) > max_touch_validity):
#         current_resistance_touch_count = 0
#         updated_resistance_touched_index = -100

#     # Calcular SL y TP
#     stop_loss, take_profit, valid_trade, to_break_even = calculate_stop_loss_take_profit(
#         row=row,
#         crosses_above_ema=row.crosses_above_ema,
#         crosses_below_ema=row.crosses_below_ema,
#         support_series=support_series,
#         resistance_series=resistance_series,
#         logger=logger
#     )

#     if not valid_trade or stop_loss is None or take_profit is None:
#         if logger:
#             logger.debug(
#                 f"Trade inválido en {i}",
#                 [f"SL: {stop_loss}", f"TP: {take_profit}", f"Valid: {valid_trade}"]
#             )
#         return (False, None, None, None, None, None, 
#                 updated_support_touched_index, updated_resistance_touched_index, 
#                 current_support_touch_count, current_resistance_touch_count, False)

#     open_price = row.ema12
    
#     if logger:
#         logger.debug(
#             f"Trade válido en {i}",
#             [
#                 f"Entry: {open_price}",
#                 f"SL: {stop_loss}",
#                 f"TP: {take_profit}",
#                 f"BE: {to_break_even}"
#             ]
#         )

#     return (True, open_price, stop_loss, take_profit, to_break_even, stop_loss, 
#             updated_support_touched_index, updated_resistance_touched_index, 
#             current_support_touch_count, current_resistance_touch_count, True)


# ==================================================
# CÁLCULO DE STOP LOSS Y TAKE PROFIT
# ==================================================

def calculate_stop_loss_take_profit(
    row, crosses_above_ema, crosses_below_ema, support_series, resistance_series,
    risk_reward_ratio=1, reduce_risk=0.5,
    max_sl_distance_pct=0.05,
    max_tp_distance_pct=0.024,
    logger=None
):
    """Calcula SL y TP"""
    
    current_price = row.ema12
    valid_trade = True
    stop_loss = None
    take_profit = None
    to_break_even = None
    
    # ============================================
    # DEBUG: Contador de rechazos
    # ============================================
    if not hasattr(calculate_stop_loss_take_profit, 'reject_reasons'):
        calculate_stop_loss_take_profit.reject_reasons = {}
    
    # LONG
    if crosses_above_ema == True:
        support_level = support_series.iloc[row.Index]
        
        if pd.isna(support_level):
            calculate_stop_loss_take_profit.reject_reasons['support_nan'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('support_nan', 0) + 1
            return None, None, False, None
        
        buffer_pct = 0.0005
        stop_loss = support_level * (1 - buffer_pct)
        
        if pd.isna(stop_loss):
            calculate_stop_loss_take_profit.reject_reasons['sl_nan'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('sl_nan', 0) + 1
            return None, None, False, None
        
        if stop_loss >= current_price:
            calculate_stop_loss_take_profit.reject_reasons['sl_above_price'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('sl_above_price', 0) + 1
            return None, None, False, None
        
        take_profit = current_price + (current_price - stop_loss) * risk_reward_ratio
        max_tp_limit = current_price * (1 + max_tp_distance_pct)
        take_profit = min(take_profit, max_tp_limit)
        to_break_even = current_price + (current_price - stop_loss) * reduce_risk
    
    # SHORT
    elif crosses_below_ema == True:
        resistance_level = resistance_series.iloc[row.Index]
        
        if pd.isna(resistance_level):
            calculate_stop_loss_take_profit.reject_reasons['resistance_nan'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('resistance_nan', 0) + 1
            return None, None, False, None
        
        buffer_pct = 0.0005
        stop_loss = resistance_level * (1 + buffer_pct)
        
        if pd.isna(stop_loss):
            calculate_stop_loss_take_profit.reject_reasons['sl_nan'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('sl_nan', 0) + 1
            return None, None, False, None
        
        if stop_loss <= current_price:
            calculate_stop_loss_take_profit.reject_reasons['sl_below_price'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('sl_below_price', 0) + 1
            return None, None, False, None
        
        take_profit = current_price - (stop_loss - current_price) * risk_reward_ratio
        max_tp_limit = current_price * (1 - max_tp_distance_pct)
        take_profit = max(take_profit, max_tp_limit)
        to_break_even = current_price - (stop_loss - current_price) * reduce_risk
    
    else:
        calculate_stop_loss_take_profit.reject_reasons['no_cross'] = \
            calculate_stop_loss_take_profit.reject_reasons.get('no_cross', 0) + 1
        return None, None, False, None
    
    # Validar distancia del SL
    atr = row.atr if hasattr(row, 'atr') else 50
    
    # Si ATR es alto, permitir SL más lejano
    if atr > 100:
        max_sl_distance_pct = 0.10  # 10% con alta volatilidad
    elif atr > 60:
        max_sl_distance_pct = 0.07  # 7% con volatilidad media
    else:
        max_sl_distance_pct = 0.05  # 5% con baja volatilidad
    
    # Validar distancia del SL
    if stop_loss is not None:
        sl_distance_pct = abs(stop_loss - current_price) / current_price
        
        if sl_distance_pct > max_sl_distance_pct:
            if not hasattr(calculate_stop_loss_take_profit, 'reject_reasons'):
                calculate_stop_loss_take_profit.reject_reasons = {}
            calculate_stop_loss_take_profit.reject_reasons['sl_too_far'] = \
                calculate_stop_loss_take_profit.reject_reasons.get('sl_too_far', 0) + 1
            
            if logger:
                logger.debug(
                    f"SL demasiado lejos: {sl_distance_pct*100:.2f}% > {max_sl_distance_pct*100:.2f}%",
                    [f"ATR: {atr}", f"Max permitido: {max_sl_distance_pct*100:.1f}%"]
                )
            
            return None, None, False, None
    
    return stop_loss, take_profit, valid_trade, to_break_even

# ==================================================
# FUNCIONES DE SEÑALES
# ==================================================

def should_open_trade(
    row, previous_row, support_touched_index, resistance_touched_index, 
    current_index, direction_series, touch_memory=10, tolerance=0.001, logger=None
):
    """Determina si se deben abrir condiciones de trade."""
    
    if pd.isna(previous_row.ema12) or pd.isna(row.ema12):
        if logger:
            logger.debug(f"Salteando verificación de trade por NaN en ema12")
        return 0

    resistance_pivot = row.resistance_pivot
    support_pivot = row.support_pivot
    current_price = row.close

    direction = row.target_direction
    crosses_above_ema = row.crosses_above_ema
    crosses_below_ema = row.crosses_below_ema

    pivot_tolerance = 0.002

    # Touch memory
    support_recently_touched = (current_index - support_touched_index) <= touch_memory
    resistance_recently_touched = (current_index - resistance_touched_index) <= touch_memory

    if logger:
        logger.debug(
            f"Evaluando condiciones de trade para índice {current_index}",
            [
                f"Precio actual: {row.close}",
                f"Dirección: {row.target_direction}",
                f"Cruza arriba EMA: {row.crosses_above_ema}",
                f"Cruza abajo EMA: {row.crosses_below_ema}",
                f"Soporte tocado recientemente: {support_recently_touched}",
                f"Resistencia tocada recientemente: {resistance_recently_touched}"
            ]
        )

    # Current support/resistance touches
    current_touches_support = (
        support_pivot is not None and
        (
            abs(current_price - support_pivot) <= support_pivot * pivot_tolerance or
            (row.low <= support_pivot * (1 + tolerance) and 
             row.high >= support_pivot * (1 - tolerance))
        ) and
        current_price > support_pivot
    )

    current_touches_resistance = (
        resistance_pivot is not None and
        (
            abs(current_price - resistance_pivot) <= resistance_pivot * pivot_tolerance or
            (row.low <= resistance_pivot * (1 + tolerance) and 
             row.high >= resistance_pivot * (1 - tolerance))
        ) and
        current_price < resistance_pivot
    )

    touches_or_near_support = current_touches_support or support_recently_touched
    touches_or_near_resistance = current_touches_resistance or resistance_recently_touched

    # Condiciones de entrada
    bullish_conditions = (
        touches_or_near_support and
        crosses_above_ema and
        direction == 1
    )

    bearish_conditions = (
        touches_or_near_resistance and
        crosses_below_ema and
        direction == -1
    )

    if logger:
        logger.debug(
            f"Resultado de evaluación para índice {current_index}",
            [
                f"Toca/cerca soporte: {touches_or_near_support}",
                f"Toca/cerca resistencia: {touches_or_near_resistance}",
                f"Condiciones alcistas: {bullish_conditions}",
                f"Condiciones bajistas: {bearish_conditions}"
            ]
        )

    if bullish_conditions:
        if logger:
            logger.info("✅ Condiciones alcistas cumplidas")
        return 1
    elif bearish_conditions:
        if logger:
            logger.info("✅ Condiciones bajistas cumplidas")
        return -1
    else:
        return 0


def expand_signal_column(series, window=5):
    """Expande señales en una ventana temporal."""
    series = series.reset_index(drop=True)
    signal_active = pd.Series(0, index=series.index)
    active_until = -1
    
    for i in range(len(series)):
        if series.iloc[i] == 1:
            active_until = i + window
        if i <= active_until:
            signal_active.iloc[i] = 1
    
    return signal_active


def check_invalid_signal(i: int, row: pd.Series, df: pd.DataFrame, logger=None) -> bool:
    """
    Verifica si hay una señal pendiente y si debe invalidarse por haber alcanzado
    el nivel invalid_tp_level antes de la entrada.
    
    Args:
        logger: Logger para registrar eventos (puede ser None)
    
    Returns:
        bool: True si se invalidó la señal, False si no
    """
    if 'signal_pending' not in df.columns:
        return False

    if not df['signal_pending'].notna().any():
        return False

    pending = df[df['signal_pending'].notna()]
    if pending.empty:
        return False

    pend_idx = pending.index[0]
    signal_data = df.at[pend_idx, 'signal_data']
    
    if not signal_data or not isinstance(signal_data, list):
        return False

    sd = signal_data[0]
    invalid_tp_level = sd.get('invalid_tp_level')
    direction = sd.get('direction')

    if invalid_tp_level is None or direction is None:
        return False

    reached = (
        (direction == 1 and row.high >= invalid_tp_level) or
        (direction == -1 and row.low <= invalid_tp_level)
    )

    if reached:
        df.at[pend_idx, 'signal_pending'] = pd.NA
        df.at[pend_idx, 'signal_data'] = None
        df.at[pend_idx, 'signal_direction'] = pd.NA
        
        if logger:
            logger.warning(
                f'Señal invalidada en índice {i}',
                [f'Nivel inválido TP: {invalid_tp_level:.2f}']
            )
        
        return True

    return False


# ==================================================
# FUNCIONES DE VOLUME PROFILE
# ==================================================

def calcular_volume_profile_single(df, n_bins=50):
    """
    Calcula POC (Point of Control), VAH (Value Area High), y VAL (Value Area Low)
    para una ventana de datos OHLCV.

    Args:
        df (pd.DataFrame): DataFrame con columnas 'open', 'high', 'low', 'close', 'volume'.
        n_bins (int): Número de bins para el perfil de volumen.

    Returns:
        tuple: (poc_level, vah_level, val_level). Retorna np.nan si no se pueden calcular
               VAH/VAL de manera significativa.
    """
    if len(df) < 2:
        return np.nan, np.nan, np.nan

    price_min = df['low'].min()
    price_max = df['high'].max()

    if price_min == price_max:
        return price_min, price_min, price_min

    if price_max - price_min < 1e-9:
        return price_min, price_min, price_min

    price_bins = np.linspace(price_min, price_max, n_bins + 1)

    df_copy = df.copy()
    df_copy['price_bin'] = pd.cut(df_copy['close'], bins=price_bins, include_lowest=True, right=True)

    volume_profile = df_copy.groupby('price_bin')['volume'].sum()
    volume_profile = volume_profile[volume_profile > 0]

    if volume_profile.empty:
        return np.nan, np.nan, np.nan

    bin_centers = [(price_bins[i] + price_bins[i+1]) / 2 for i in range(len(price_bins)-1)]
    bin_center_map = {interval: center for interval, center in zip(
        pd.IntervalIndex.from_breaks(price_bins, closed='right'), bin_centers
    )}

    if isinstance(volume_profile.index, pd.IntervalIndex):
        volume_profile.index = volume_profile.index.map(bin_center_map)
    else:
        new_index_values = []
        for interval in volume_profile.index:
            if interval in bin_center_map:
                new_index_values.append(bin_center_map[interval])
            else:
                new_index_values.append((interval.left + interval.right) / 2)

        if len(volume_profile.values) != len(new_index_values):
            return np.nan, np.nan, np.nan

        volume_profile = pd.Series(volume_profile.values, index=new_index_values)
        volume_profile = volume_profile.sort_index()

    if volume_profile.empty:
        return np.nan, np.nan, np.nan

    poc_level = volume_profile.idxmax()

    total_volume = volume_profile.sum()
    if total_volume == 0:
        return poc_level, np.nan, np.nan

    sorted_bins = volume_profile.sort_values(ascending=False)
    cumulative_volume = sorted_bins.cumsum()
    cutoff = total_volume * 0.70

    bins_in_value_area = sorted_bins[cumulative_volume <= cutoff].index.tolist()

    if not bins_in_value_area:
        return poc_level, np.nan, np.nan

    vah_level = max(bins_in_value_area)
    val_level = min(bins_in_value_area)

    return poc_level, vah_level, val_level


def calcular_volume_profile_por_4h(df_4h, n_bins=50):
    """
    Calcula el perfil de volumen (POC, VAH, VAL) para cada ventana acumulativa
    en un DataFrame de 4 horas.

    Args:
        df_4h (pd.DataFrame): DataFrame con datos OHLCV en intervalos de 4 horas.
        n_bins (int): Número de bins para el perfil de volumen.

    Returns:
        pd.DataFrame: El DataFrame original de 4 horas con columnas adicionales
                      'poc_level', 'vah_level', 'val_level'.
    """
    df_4h_copy = df_4h.copy()
    poc_list = []
    vah_list = []
    val_list = []

    for i in range(len(df_4h_copy)):
        window_df = df_4h_copy.iloc[:i+1]

        if len(window_df) < 2:
            poc_list.append(np.nan)
            vah_list.append(np.nan)
            val_list.append(np.nan)
            continue

        poc, vah, val = calcular_volume_profile_single(window_df, n_bins)
        poc_list.append(poc)
        vah_list.append(vah)
        val_list.append(val)

    df_4h_copy['poc_level'] = poc_list
    df_4h_copy['vah_level'] = vah_list
    df_4h_copy['val_level'] = val_list
    return df_4h_copy


# En trade_utils.py, función merge_profile_to_5m:

def merge_profile_to_5m(df_5m, df_4h):
    """Merge volume profile de 4H a 5min"""
    
    df_5m_copy = df_5m.copy()
    
    # ✅ Eliminar columnas de profile si ya existen
    profile_cols = ['poc_level', 'vah_level', 'val_level']
    for col in profile_cols:
        if col in df_5m_copy.columns:
            df_5m_copy = df_5m_copy.drop(col, axis=1)
    
    # Crear timestamp 4h
    df_5m_copy['timestamp_4h'] = df_5m_copy['timestamp'].dt.floor('4h')  # ← minúscula
    
    # Seleccionar columnas de df_4h
    df_4h_profileado_selected = df_4h[['timestamp', 'poc_level', 'vah_level', 'val_level']].copy()
    df_4h_profileado_selected = df_4h_profileado_selected.rename(columns={'timestamp': 'timestamp_4h'})
    
    # ✅ Eliminar duplicados en df_4h también
    df_4h_profileado_selected = df_4h_profileado_selected.loc[:, ~df_4h_profileado_selected.columns.duplicated()]
    
    # Merge
    df_5m_copy = df_5m_copy.merge(
        df_4h_profileado_selected, 
        on='timestamp_4h', 
        how='left'
    )
    
    # Limpiar
    df_5m_copy = df_5m_copy.drop('timestamp_4h', axis=1)
    
    # ✅ Eliminar duplicados finales
    df_5m_copy = df_5m_copy.loc[:, ~df_5m_copy.columns.duplicated()]
    
    return df_5m_copy


# ==================================================
# FUNCIONES DE UMBRALES DINÁMICOS
# ==================================================

def obtener_umbral_dinamico(csv_path, fecha_actual=None, umbral_base=0.54):
    """
    Obtiene umbral dinámico basado en estacionalidad y ciclo de halving.
    
    Args:
        csv_path (str): Ruta al CSV con datos de rendimiento mensual
        fecha_actual (datetime): Fecha para calcular umbral (None = hoy)
        umbral_base (float): Umbral base por defecto
    
    Returns:
        float: Umbral dinámico calculado
    """
    # Leer datos de rendimiento mensual (estacionalidad)
    df = pd.read_csv(csv_path)

    # Limpiar columnas
    for col in df.columns[1:]:
        df[col] = df[col].astype(str).str.replace('%', '').str.replace('+', '', regex=False)
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # Eliminar filas tipo promedio, mediana o vacías
    df = df[~df['Year'].isin(['Average', 'Median'])]
    df = df.dropna(subset=['Year'])
    df['Year'] = pd.to_numeric(df['Year'], errors='coerce').astype('Int64')

    # Fecha actual o simulada
    if fecha_actual is None:
        fecha_actual = datetime.now()

    anio_actual = fecha_actual.year
    mes_actual = fecha_actual.strftime('%B')

    # Parte 1: Estacionalidad mensual
    df_filtrado = df[df['Year'] < anio_actual]
    promedio_mes = df_filtrado[mes_actual].mean()

    # Umbral basado en mes calendario
    if promedio_mes < -5:
        umbral_mes = 0.58
    elif promedio_mes < 0:
        umbral_mes = 0.56
    elif promedio_mes < 10:
        umbral_mes = 0.54
    elif promedio_mes < 25:
        umbral_mes = 0.50
    else:
        umbral_mes = 0.46

    # Parte 2: Meses desde el halving
    halvings = [
        (datetime(2012, 11, 28), 1),
        (datetime(2016, 7, 9), 2),
        (datetime(2020, 5, 11), 3),
        (datetime(2024, 4, 19), 4),
    ]

    meses_desde_halving = None
    for fecha_halving, _ in reversed(halvings):
        if fecha_actual >= fecha_halving:
            meses_desde_halving = ((fecha_actual.year - fecha_halving.year) * 12 + 
                                   (fecha_actual.month - fecha_halving.month) + 1)
            break

    # Umbral basado en ciclo de halving
    if meses_desde_halving is None:
        umbral_halving = umbral_base
    elif meses_desde_halving <= 5:
        umbral_halving = 0.66
    elif 6 <= meses_desde_halving <= 18:
        umbral_halving = 0.56
    elif 19 <= meses_desde_halving <= 22:
        umbral_halving = 0.66
    else:
        umbral_halving = 0.60

    return umbral_halving


# ==================================================
# FUNCIONES DE FEATURES TEMPORALES
# ==================================================

def agregar_features_temporales(df):
    """
    Añade features temporales y de rolling windows al DataFrame.
    
    Args:
        df (pd.DataFrame): DataFrame con datos OHLCV
    
    Returns:
        pd.DataFrame: DataFrame con features adicionales
    """
    ventanas = [5, 15]
    cols_rolling = ['close', 'volume', 'trades', 'rsi', 'atr', 'ema12', 'ema200', 
                    'volume_ma_20', 'mean_20']
    cols_diff = ['close', 'volume', 'rsi']
    cols_lag = ['close', 'volume', 'rsi']
    lags = [1, 3, 5]

    # Rolling features
    for col in cols_rolling:
        if col not in df.columns:
            continue
        
        for w in ventanas:
            df[f'{col}_mean_{w}'] = df[col].rolling(window=w).mean()
            df[f'{col}_std_{w}'] = df[col].rolling(window=w).std()
            df[f'{col}_max_{w}'] = df[col].rolling(window=w).max()
            df[f'{col}_min_{w}'] = df[col].rolling(window=w).min()

    # Diff y pct_change
    for col in cols_diff:
        if col not in df.columns:
            continue
        
        df[f'{col}_diff'] = df[col].diff()
        df[f'{col}_pct_change'] = df[col].pct_change()

    # Lags
    for col in cols_lag:
        if col not in df.columns:
            continue
        
        for l in lags:
            df[f'{col}_lag_{l}'] = df[col].shift(l)

    # Features temporales
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df['hour'] = df['timestamp'].dt.hour
    df['dayofweek'] = df['timestamp'].dt.dayofweek
    df['month'] = df['timestamp'].dt.month

    return df