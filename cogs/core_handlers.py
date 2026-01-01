# cogs/core_handlers.py
"""
Handlers de trading compartidos entre cogs
"""
import discord
import pandas as pd
from datetime import datetime
from typing import TYPE_CHECKING

import config

if TYPE_CHECKING:
    from .shared_state import SharedBotState


class TradingHandlers:
    """Handlers de lógica de trading"""
    
    def __init__(self, state: 'SharedBotState'):
        self.state = state
    
    async def handle_no_position(self, df: pd.DataFrame, alert_channel):
        """
        Maneja cuando no hay posición ni señal
        Notifica en CADA cruce de EMA15, aprobado o rechazado
        """
        if len(df) < 2:
            return
        
        last_row = df.iloc[-1]
        prev_row = df.iloc[-2]
        
        if 'crosses_above_ema' not in df.columns or 'crosses_below_ema' not in df.columns:
            print("⚠️ Columnas de cruce no encontradas")
            return
        
        crosses_above = last_row.get('crosses_above_ema', False)
        crosses_below = last_row.get('crosses_below_ema', False)
        
        if not crosses_above and not crosses_below:
            return
        
        # Determinar dirección
        if crosses_above:
            cross_direction = 1
            cross_name = "LONG (↗️ Cruce hacia arriba)"
            cross_emoji = "📈"
        else:
            cross_direction = -1
            cross_name = "SHORT (↘️ Cruce hacia abajo)"
            cross_emoji = "📉"
        
        print(f"{cross_emoji} Cruce detectado: {cross_name}")
        
        # **CORRECCIÓN: Primero notificar el cruce, luego evaluar señal**
        await self._notify_crossover_detected(last_row, cross_name, cross_emoji, alert_channel)
        
        # Evaluar señal
        signal = self.state.trader.check_for_signal(df)
        
        if signal:
            await self._notify_signal_approved(signal, last_row, cross_emoji, alert_channel)
        else:
            await self._notify_signal_rejected(df, last_row, cross_direction, cross_name, cross_emoji, alert_channel)
        
    async def _notify_crossover_detected(self, last_row, cross_name, cross_emoji, alert_channel):
        """Notifica que se detectó un cruce de EMA15"""
        embed = discord.Embed(
            title=f"{cross_emoji} ¡Cruce Detectado!",
            description=f"**{cross_name}** detectado\nEvaluando con ML...",
            color=discord.Color.gold(),
            timestamp=datetime.now()
        )
        
        embed.add_field(name="💰 Precio Actual", value=f"${last_row['close']:.2f}", inline=True)
        
        if 'ema15' in last_row:
            embed.add_field(name="📊 EMA15", value=f"${last_row['ema15']:.2f}", inline=True)
        
        if 'vwap' in last_row:
            price_relative = ((last_row['close'] - last_row['vwap']) / last_row['vwap'] * 100)
            vwap_emoji = "🟢" if price_relative > 0 else "🔴"
            embed.add_field(name=f"{vwap_emoji} Distancia VWAP", value=f"{price_relative:+.2f}%", inline=True)
        
        if 'rsi' in last_row:
            rsi = last_row['rsi']
            rsi_emoji = "🔴" if rsi > 70 else ("🟡" if rsi > 60 or rsi < 40 else "🟢")
            embed.add_field(name=f"{rsi_emoji} RSI", value=f"{rsi:.1f}", inline=True)
        
        await alert_channel.send(embed=embed)

    async def _notify_signal_approved(self, signal, last_row, cross_emoji, alert_channel):
        """Notifica señal aprobada con detalles de ML"""
        self.state.state_manager.set_pending_signal(signal)
        
        direction_name = "LONG" if signal['direction'] == 1 else "SHORT"
        
        embed = discord.Embed(
            title=f"✅ {cross_emoji} ¡SEÑAL APROBADA! - {direction_name}",
            description=f"**{direction_name}** detectada y **APROBADA por ML** 🎯",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        
        # Detalles de la señal
        embed.add_field(name="🎯 Entry Price", value=f"${signal['entry_price']:.2f}", inline=True)
        embed.add_field(name="🛑 Stop Loss", value=f"${signal['stop_loss']:.2f}", inline=True)
        embed.add_field(name="🎯 Take Profit", value=f"${signal['take_profit']:.2f}", inline=True)
        
        # Score y ML Confidence
        embed.add_field(name="📊 Score Estrategia", value=f"{signal['score']:.2f}", inline=True)
        
        if signal.get('ml_confidence'):
            ml_conf = signal['ml_confidence']
            threshold = (config.ML_CONFIDENCE_THRESHOLD_LONG if signal['direction'] == 1 
                    else config.ML_CONFIDENCE_THRESHOLD_SHORT)
            margin = (ml_conf - threshold) * 100
            
            ml_text = f"{ml_conf:.3f} ({ml_conf*100:.1f}%)\n"
            ml_text += f"Threshold: {threshold:.3f}\n"
            ml_text += f"Margen: {margin:+.1f}%"
            
            embed.add_field(name="🤖 Confianza ML", value=ml_text, inline=True)
        
        # Risk/Reward
        risk = abs(signal['entry_price'] - signal['stop_loss']) / signal['entry_price'] * 100
        reward = abs(signal['take_profit'] - signal['entry_price']) / signal['entry_price'] * 100
        rr_ratio = reward / risk if risk > 0 else 0
        
        embed.add_field(name="⚖️ Risk/Reward", 
                    value=f"Risk: {risk:.2f}%\nReward: {reward:.2f}%\nR:R = 1:{rr_ratio:.2f}", 
                    inline=False)
        
        # Estado
        embed.add_field(name="⏳ Estado", value="**Esperando activación en próximo cruce**", inline=False)
        
        # Info mercado actual
        market_info = []
        market_info.append(f"💰 **Precio actual:** ${last_row['close']:.2f}")
        
        if 'ema15' in last_row:
            market_info.append(f"📊 **EMA15:** ${last_row['ema15']:.2f}")
        
        if 'vwap' in last_row:
            distance = ((last_row['close'] - last_row['vwap']) / last_row['vwap'] * 100)
            market_info.append(f"📈 **Distancia VWAP:** {distance:+.2f}%")
        
        embed.add_field(name="📈 MERCADO ACTUAL", value="\n".join(market_info), inline=False)
        
        await alert_channel.send(embed=embed)

    async def _notify_signal_rejected(self, df, last_row, cross_direction, cross_name, cross_emoji, alert_channel):
        """Notifica señal rechazada con detalles de ML"""
        rejection_reasons = []
        ml_details = []
        
        # **EVALUACIÓN DETALLADA DE ML**
        if config.USE_ML and self.state.trader.ml_predictor:
            try:
                df_candle = df.iloc[-1:].copy()
                direction_name = "LONG" if cross_direction == 1 else "SHORT"
                
                # Backfill de NaN si es necesario
                required_features = self.state.trader.ml_predictor.get_all_required_features()
                nan_features = [f for f in required_features 
                            if f in df_candle.columns and pd.isna(df_candle[f].iloc[0])]
                
                if nan_features:
                    for feat in nan_features:
                        if feat in df.columns:
                            valid_rows = df[feat].dropna()
                            if len(valid_rows) > 0:
                                df_candle.loc[:, feat] = valid_rows.iloc[-1]
                            else:
                                df_candle.loc[:, feat] = 0
                
                # Obtener predicción ML
                ml_result = self.state.trader.ml_predictor.predict(df_candle, direction=cross_direction)
                
                # ⭐ GUARDAR PREDICCIÓN ML PARA ANÁLISIS
                try:
                    direction_str = "LONG" if cross_direction == 1 else "SHORT"
                    threshold_used = (config.ML_CONFIDENCE_THRESHOLD_LONG if cross_direction == 1 
                                     else config.ML_CONFIDENCE_THRESHOLD_SHORT)
                    
                    # Extraer datos de la vela
                    candle_data = {
                        'close': last_row.get('close', 0.0),
                        'ema_fast': last_row.get('ema12', last_row.get('ema15', 0.0)),
                        'ema_slow': last_row.get('ema50', last_row.get('ema100', 0.0)),
                        'rsi': last_row.get('rsi', 0.0),
                        'volume': last_row.get('volume', 0.0),
                    }
                    
                    # Extraer features para análisis (limitar a 50 features principales)
                    features_dict = {}
                    if not ml_result.get('error'):
                        for col in df_candle.columns[:50]:  # Primeras 50 features
                            try:
                                features_dict[col] = float(df_candle[col].iloc[0])
                            except:
                                pass
                    
                    # Obtener probability
                    probability = ml_result.get('confidence', ml_result.get('probability', 0.0))
                    
                    # Determinar path del modelo
                    model_path = (config.ML_MODEL_LONG_PATH if cross_direction == 1 
                                 else config.ML_MODEL_SHORT_PATH)
                    
                    # Guardar predicción
                    self.state.ml_predictions.log_prediction(
                        timestamp=last_row['timestamp'],
                        direction=direction_str,
                        probability=probability,
                        threshold_used=threshold_used,
                        signal_generated=False,  # Rechazada
                        candle_data=candle_data,
                        features=features_dict,
                        model_path=model_path,
                        notes=f"Cruce EMA detectado, señal rechazada: {ml_result.get('reason', 'unknown')[:100]}"
                    )
                except Exception as e:
                    print(f"⚠️ Error guardando predicción ML: {e}")
                
                if ml_result.get('error'):
                    ml_details.append(f"❌ **Error ML:** {ml_result.get('reason', 'unknown')[:50]}")
                else:
                    confidence = ml_result.get('confidence', 0.0)
                    threshold = (config.ML_CONFIDENCE_THRESHOLD_LONG if cross_direction == 1 
                            else config.ML_CONFIDENCE_THRESHOLD_SHORT)
                    should_trade = ml_result.get('should_trade', False)
                    
                    # Detalles de ML
                    margin = confidence - threshold
                    margin_pct = margin * 100
                    margin_emoji = "🟢" if margin > 0 else "🔴"
                    
                    ml_details.append(f"🎯 **Confianza ML:** {confidence:.3f} ({confidence*100:.1f}%)")
                    ml_details.append(f"📊 **Threshold:** {threshold:.3f} ({threshold*100:.1f}%)")
                    ml_details.append(f"{margin_emoji} **Margen:** {margin:+.3f} ({margin_pct:+.1f}%)")
                    
                    if not should_trade:
                        rejection_reasons.append(f"❌ **ML RECHAZÓ** ({direction_name})")
                        rejection_reasons.append(f"   Confianza {confidence:.3f} < Threshold {threshold:.3f}")
                    else:
                        rejection_reasons.append(f"⚠️ **ML aprobó pero otras condiciones fallaron**")
            
            except Exception as e:
                ml_details.append(f"⚠️ **Error en evaluación ML:** {str(e)[:50]}")
        
        # Verificar otras condiciones
        if config.USE_CORRELATION_FILTER:
            try:
                if hasattr(self.state.trader, 'correlation') and self.state.trader.correlation is not None:
                    if self.state.trader.correlation.is_correlated_with_recent(cross_direction, last_row['close']):
                        rejection_reasons.append("❌ **Correlación:** Trade muy cercano a uno reciente")
            except:
                pass
        
        # Verificar RSI
        if 'rsi' in last_row:
            rsi = last_row['rsi']
            if cross_direction == 1 and rsi > 70:
                rejection_reasons.append(f"❌ **RSI sobrecomprado:** {rsi:.1f} > 70")
            elif cross_direction == -1 and rsi < 30:
                rejection_reasons.append(f"❌ **RSI sobrevendido:** {rsi:.1f} < 30")
        
        # Verificar condiciones básicas de la estrategia (opcional)
        # Nota: Esta verificación adicional puede no estar disponible en todas las configuraciones
        try:
            # Verificar condiciones básicas del cruce
            if len(df) >= 2:
                i = len(df) - 1
                row = df.iloc[i]
                
                # Verificación básica: el cruce debe cumplir condiciones mínimas
                # (Este es un placeholder - la lógica completa está en check_for_signal)
                if hasattr(row, 'price_below_vwap') and hasattr(row, 'crosses_above_ema'):
                    if cross_direction == 1 and not (row.price_below_vwap and row.crosses_above_ema):
                        rejection_reasons.append("❌ **Estrategia:** Condiciones de LONG no cumplidas")
                elif hasattr(row, 'price_above_vwap') and hasattr(row, 'crosses_below_ema'):
                    if cross_direction == -1 and not (row.price_above_vwap and row.crosses_below_ema):
                        rejection_reasons.append("❌ **Estrategia:** Condiciones de SHORT no cumplidas")
        except Exception as e:
            # Si falla la verificación adicional, continuar sin ella
            print(f"⚠️ No se pudo verificar condiciones de estrategia: {e}")
        
        # **EMBED DE RECHAZO MEJORADO**
        direction_name = "LONG" if cross_direction == 1 else "SHORT"
        
        embed = discord.Embed(
            title=f"❌ {cross_emoji} {direction_name} Rechazado",
            description=f"Cruce detectado pero **NO se abrirá trade**",
            color=discord.Color.red(),
            timestamp=datetime.now()
        )
        
        # Agregar detalles de ML si existen
        if ml_details:
            ml_text = "\n".join(ml_details)
            embed.add_field(name="🤖 EVALUACIÓN ML", value=ml_text, inline=False)
        
        # Agregar razones de rechazo
        if rejection_reasons:
            reasons_text = "\n".join(rejection_reasons[:8])
            embed.add_field(name="🚫 RAZONES DE RECHAZO", value=reasons_text, inline=False)
        else:
            embed.add_field(name="⚠️", value="No se pudo determinar la razón exacta", inline=False)
        
        # Información de mercado
        market_info = []
        market_info.append(f"💰 **Precio:** ${last_row['close']:.2f}")
        
        if 'ema15' in last_row:
            ema_price = last_row['ema15']
            market_info.append(f"📊 **EMA15:** ${ema_price:.2f}")
        
        if 'atr' in last_row:
            market_info.append(f"📈 **ATR:** ${last_row['atr']:.2f}")
        
        if 'volume' in last_row:
            market_info.append(f"📊 **Volumen:** {last_row['volume']:.0f}")
        
        embed.add_field(name="📈 INFO MERCADO", value="\n".join(market_info), inline=False)
        
        embed.set_footer(text=f"Vela: {last_row['timestamp']}")
        
        await alert_channel.send(embed=embed)    
    
    async def handle_pending_signal(self, df: pd.DataFrame, alert_channel):
        """Maneja cuando hay una señal pendiente"""
        signal = self.state.state_manager.get_pending_signal()
        
        # Verificar invalidación
        is_invalid, reason = self.state.trader.check_signal_invalidation(df, signal)
        if is_invalid:
            self.state.state_manager.clear_pending_signal()
            
            embed = discord.Embed(
                title="❌ Señal Invalidada",
                description=reason,
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            await alert_channel.send(embed=embed)
            return
        
        # Verificar activación
        should_activate, reason = self.state.trader.check_signal_activation(df, signal)
        if should_activate:
            trade_data = {
                'direction': signal['direction'],
                'entry_price': signal['entry_price'],
                'stop_loss': signal['stop_loss'],
                'take_profit': signal['take_profit'],
                'original_sl': signal['original_sl'],
                'current_sl': signal['stop_loss'],
                'is_partial': False,
                'breakeven_triggered': False,
                'partial_tp_achieved': False,
                'candles_in_trade': 0,
                'entry_index': len(df) - 1
            }
            
            self.state.state_manager.set_active_trade(trade_data)
            self.state.state_manager.clear_pending_signal()
            
            direction_name = "LONG" if trade_data['direction'] == 1 else "SHORT"
            
            embed = discord.Embed(
                title="🚀 Trade Abierto",
                description=f"Trade **{direction_name}** activado",
                color=discord.Color.green(),
                timestamp=datetime.now()
            )
            embed.add_field(name="Entry", value=f"${trade_data['entry_price']:.2f}", inline=True)
            embed.add_field(name="SL", value=f"${trade_data['stop_loss']:.2f}", inline=True)
            embed.add_field(name="TP", value=f"${trade_data['take_profit']:.2f}", inline=True)
            
            risk = abs(trade_data['entry_price'] - trade_data['stop_loss']) / trade_data['entry_price'] * 100
            reward = abs(trade_data['take_profit'] - trade_data['entry_price']) / trade_data['entry_price'] * 100
            rr_ratio = reward / risk if risk > 0 else 0
            
            embed.add_field(name="Risk", value=f"{risk:.2f}%", inline=True)
            embed.add_field(name="Reward", value=f"{reward:.2f}%", inline=True)
            embed.add_field(name="R:R", value=f"1:{rr_ratio:.2f}", inline=True)
            
            await alert_channel.send(embed=embed)
        else:
            self.state.state_manager.state['pending_signal']['candles_since_created'] += 1
            self.state.state_manager.save_state()
    
    async def handle_active_trade(self, df: pd.DataFrame, alert_channel):
        """Maneja cuando hay un trade activo"""
        trade = self.state.state_manager.get_active_trade()
        
        if trade.get('is_partial', False):
            should_close, exit_data = self.state.trader.check_partial_trade_status(df, trade)
        else:
            should_close, exit_data = self.state.trader.check_trade_status(df, trade)
        
        if should_close:
            result = self.state.state_manager.close_active_trade(exit_data)
            
            direction_name = "LONG" if result['direction'] == 1 else "SHORT"
            pnl = exit_data['pnl_pct'] * 100
            
            if pnl > 0:
                color = discord.Color.green()
                emoji = "✅"
            elif pnl < 0:
                color = discord.Color.red()
                emoji = "❌"
            else:
                color = discord.Color.light_gray()
                emoji = "⚪"
            
            embed = discord.Embed(
                title=f"{emoji} Trade Cerrado",
                description=f"Trade **{direction_name}** cerrado",
                color=color,
                timestamp=datetime.now()
            )
            embed.add_field(name="Entry", value=f"${result['entry_price']:.2f}", inline=True)
            embed.add_field(name="Exit", value=f"${exit_data['exit_price']:.2f}", inline=True)
            embed.add_field(name="PnL", value=f"{pnl:+.2f}%", inline=True)
            embed.add_field(name="Razón", value=exit_data['exit_reason'], inline=False)
            
            stats = self.state.state_manager.get_stats()
            embed.add_field(name="Win Rate", value=f"{stats['win_rate']:.1f}%", inline=True)
            embed.add_field(name="Total Trades", value=str(stats['total_trades']), inline=True)
            embed.add_field(name="Total PnL", value=f"{stats['total_pnl']:+.2f}%", inline=True)
            
            await alert_channel.send(embed=embed)
        
        elif exit_data:
            if exit_data.get('partial_closed', False):
                self.state.state_manager.update_active_trade({
                    'is_partial': True,
                    'partial_entry_price': trade['entry_price']
                })
                await alert_channel.send(exit_data['message'])
            
            elif exit_data.get('sl_updated', False):
                self.state.state_manager.update_active_trade({
                    'current_sl': trade['current_sl'],
                    'breakeven_triggered': trade.get('breakeven_triggered', False)
                })
                
                sl_type = "Breakeven" if trade.get('breakeven_triggered', False) else "Trailing SL"
                await alert_channel.send(f"📊 **{sl_type} Actualizado:** ${trade['current_sl']:.2f}")
            
            else:
                self.state.state_manager.update_active_trade({
                    'candles_in_trade': trade.get('candles_in_trade', 0) + 1
                })