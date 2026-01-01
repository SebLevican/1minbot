# cogs/ml_cog.py - VERSIÓN COMPLETA CON BACKGROUND TASKS
"""
Cog de Machine Learning - Predicciones ML
Comandos: !predict, !predictstatus, !mlmodels
"""
import discord
from discord.ext import commands
import pandas as pd
import os
import asyncio
from datetime import datetime
import traceback

import config
from .shared_state import get_shared_state
from .background_tasks import TaskPriority


class MLCog(commands.Cog, name="ML"):
    """Comandos de Machine Learning"""
    
    def __init__(self, bot):
        self.bot = bot
        self.state = get_shared_state()
        self.active_predictions = {}  # Para rastrear predicciones activas
        self.prediction_history = []  # Historial de predicciones
    
    @commands.command(name='predict')
    async def predict(self, ctx, *, args: str = None):
        """
        Predicción ML en una vela específica
        
        Uso:
            !predict                          → última vela, ambas direcciones
            !predict long                     → última vela, solo LONG
            !predict short                    → última vela, solo SHORT
            !predict 2025-12-30 21:01         → timestamp específico, ambas direcciones
            !predict 2025-12-30 21:01 long    → timestamp + solo LONG
        """
        # Crear mensaje de estado
        embed = discord.Embed(
            title="🔮 Predicción ML Encolada",
            description="Tu predicción está siendo procesada en background.",
            color=discord.Color.blue()
        )
        embed.add_field(name="Estado", value="⏳ En cola...")
        embed.add_field(name="Prioridad", value="Alta (comando de usuario)")
        embed.add_field(name="Usuario", value=ctx.author.display_name, inline=True)
        embed.set_footer(text="Te notificaré cuando esté lista")
        
        status_msg = await ctx.send(embed=embed)
        
        # ⭐ ENCOLAR en background task
        task_id = await self.state.task_manager.add_task(
            self._execute_predict,
            ctx, args, status_msg,
            priority=TaskPriority.HIGH
        )
        
        # Guardar referencia
        self.active_predictions[task_id] = {
            "ctx": ctx,
            "status_msg": status_msg,
            "started_at": asyncio.get_event_loop().time(),
            "user": ctx.author.name
        }
        
        # Actualizar mensaje con ID de tarea
        embed.add_field(name="ID Tarea", value=f"`{task_id}`", inline=False)
        await status_msg.edit(embed=embed)
        
        print(f"📝 Predicción ML encolada: {task_id} para {ctx.author}")
    
    async def _execute_predict(self, ctx, args, status_msg):
        """Ejecuta la predicción en background"""
        try:
            # Actualizar estado - Paso 1/5
            embed = discord.Embed(
                title="🔮 Procesando Predicción ML...",
                description="Cargando datos y calculando indicadores",
                color=discord.Color.gold()
            )
            embed.add_field(name="Paso", value="1/5: Cargando datos", inline=True)
            await status_msg.edit(embed=embed)
            
            # ⭐ USAR LOCK ESPECÍFICO para archivo de datos
            async with self.state.data_file_lock:
                # Paso 2/5: Validaciones
                embed.set_field_at(0, name="Paso", value="2/5: Validando configuración", inline=True)
                await status_msg.edit(embed=embed)
                
                if not config.USE_ML:
                    embed = discord.Embed(
                        title="❌ ML Deshabilitado",
                        description="Machine Learning está deshabilitado en config.py",
                        color=discord.Color.red()
                    )
                    embed.add_field(name="Solución", value="Cambia `USE_ML = True` en config.py")
                    await status_msg.edit(embed=embed)
                    return
                
                if not self.state.trader.ml_predictor:
                    embed = discord.Embed(
                        title="❌ MLPredictor no inicializado",
                        description="El predictor ML no se pudo inicializar",
                        color=discord.Color.red()
                    )
                    
                    # Verificar archivos
                    long_exists = os.path.exists(config.ML_MODEL_LONG_PATH)
                    short_exists = os.path.exists(config.ML_MODEL_SHORT_PATH)
                    
                    embed.add_field(
                        name="Modelo LONG",
                        value=f"{'✅' if long_exists else '❌'} `{config.ML_MODEL_LONG_PATH}`",
                        inline=True
                    )
                    embed.add_field(
                        name="Modelo SHORT",
                        value=f"{'✅' if short_exists else '❌'} `{config.ML_MODEL_SHORT_PATH}`",
                        inline=True
                    )
                    
                    if not long_exists or not short_exists:
                        embed.add_field(
                            name="💡 Solución",
                            value="Verifica que los archivos `.pkl` existan en la carpeta `models/`",
                            inline=False
                        )
                    
                    await status_msg.edit(embed=embed)
                    return
                
                # Paso 3/5: Parsear argumentos
                embed.set_field_at(0, name="Paso", value="3/5: Parseando argumentos", inline=True)
                await status_msg.edit(embed=embed)
                
                # Parsear argumentos
                timestamp = None
                direction = None
                
                if args:
                    parts = args.strip().split()
                    direction_keywords = {'long': 1, 'short': -1, '1': 1, '-1': -1}
                    
                    for i, part in enumerate(parts):
                        if part.lower() in direction_keywords:
                            direction = direction_keywords[part.lower()]
                            parts.pop(i)
                            break
                    
                    if parts:
                        timestamp = ' '.join(parts)
                
                # Verificar archivo de datos
                if not os.path.exists(config.DATA_FILE):
                    embed = discord.Embed(
                        title="❌ Datos no encontrados",
                        description=f"Archivo `{config.DATA_FILE}` no existe",
                        color=discord.Color.red()
                    )
                    embed.add_field(name="Solución", value="Ejecuta `!start` primero")
                    await status_msg.edit(embed=embed)
                    return
                
                # Cargar datos
                embed.set_field_at(0, name="Paso", value="4/5: Analizando datos", inline=True)
                await status_msg.edit(embed=embed)
                
                df = pd.read_csv(config.DATA_FILE)
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                
                # Determinar timestamp objetivo
                if timestamp is None:
                    target_idx = len(df) - 1
                    ts_str = str(df.iloc[-1]['timestamp'])
                    time_info = f"Última vela: {ts_str}"
                else:
                    try:
                        target_ts = pd.to_datetime(timestamp)
                        df['ts_diff'] = abs((df['timestamp'] - target_ts).dt.total_seconds())
                        target_idx = df['ts_diff'].idxmin()
                        ts_str = str(df.iloc[target_idx]['timestamp'])
                        
                        time_diff = df.loc[target_idx, 'ts_diff']
                        if time_diff > 0:
                            time_info = f"Vela más cercana: {ts_str} (±{time_diff:.0f}s)"
                        else:
                            time_info = f"Vela exacta: {ts_str}"
                    except Exception as e:
                        embed = discord.Embed(
                            title="❌ Timestamp inválido",
                            description=f"`{timestamp}` no es un formato válido",
                            color=discord.Color.red()
                        )
                        embed.add_field(
                            name="Formatos válidos",
                            value="YYYY-MM-DD HH:MM:SS\nYYYY-MM-DD HH:MM\nHH:MM:SS\nHH:MM"
                        )
                        await status_msg.edit(embed=embed)
                        return
                
                # Verificar si necesitamos recalcular indicadores
                embed.set_field_at(0, name="Paso", value="5/5: Calculando indicadores", inline=True)
                await status_msg.edit(embed=embed)
                
                # Verificar features ML necesarias
                required_features = self.state.trader.ml_predictor.get_all_required_features()
                missing_features = [f for f in required_features if f not in df.columns]
                nan_features = [f for f in required_features 
                              if f in df.columns and pd.isna(df.loc[target_idx, f])]
                
                if missing_features or nan_features:
                    # Recalcular todos los indicadores
                    print(f"🔄 Recalculando indicadores para ML ({len(required_features)} features)")
                    df = self.state.trader.initialize_all_indicators(df)
                    df.to_csv(config.DATA_FILE, index=False)
                    print(f"✅ Indicadores recalculados")
                
                # Extraer vela para predicción
                df_candle = df.iloc[target_idx:target_idx+1].copy()
                
                # Backfill de NaN si aún existen
                for feat in required_features:
                    if feat in df_candle.columns and pd.isna(df_candle[feat].iloc[0]):
                        if feat in df.columns:
                            valid = df[feat].dropna()
                            if len(valid) > 0:
                                df_candle.loc[:, feat] = valid.iloc[-1]
                            else:
                                df_candle.loc[:, feat] = 0
                
                # Direcciones a probar
                dirs = [direction] if direction in [1, -1] else [1, -1]
                
                # Realizar predicciones
                results = []
                for d in dirs:
                    direction_name = "LONG" if d == 1 else "SHORT"
                    
                    # Verificar si hay modelo para esta dirección
                    if not self.state.trader.ml_predictor.has_model_for_direction(d):
                        results.append({
                            'direction': direction_name,
                            'error': True,
                            'reason': f"No hay modelo cargado para {direction_name}"
                        })
                        continue
                    
                    # Realizar predicción
                    try:
                        ml_result = self.state.trader.ml_predictor.predict(df_candle, direction=d)
                        results.append({
                            'direction': direction_name,
                            'result': ml_result,
                            'timestamp': ts_str,
                            'price': df_candle.iloc[0]['close']
                        })
                    except Exception as e:
                        results.append({
                            'direction': direction_name,
                            'error': True,
                            'reason': f"Error en predicción: {str(e)[:100]}"
                        })
            
            # ⭐ GENERAR RESULTADOS (fuera del lock)
            if not results:
                embed = discord.Embed(
                    title="❌ Sin resultados",
                    description="No se pudo generar ninguna predicción",
                    color=discord.Color.red()
                )
                await status_msg.edit(embed=embed)
                return
            
            # Crear embed de resultados
            if len(results) == 1:
                result = results[0]
                direction_name = result['direction']
                
                if result.get('error'):
                    embed = discord.Embed(
                        title=f"❌ Error {direction_name}",
                        description=result['reason'],
                        color=discord.Color.red()
                    )
                else:
                    ml_result = result['result']
                    
                    if ml_result.get('error'):
                        embed = discord.Embed(
                            title=f"❌ ML Error {direction_name}",
                            description=ml_result.get('reason', 'Error desconocido'),
                            color=discord.Color.red()
                        )
                    else:
                        should_trade = ml_result.get('should_trade', False)
                        confidence = ml_result.get('confidence', 0.0)
                        threshold = (config.ML_CONFIDENCE_THRESHOLD_LONG if d == 1 
                                  else config.ML_CONFIDENCE_THRESHOLD_SHORT)
                        
                        if should_trade:
                            title = f"✅ {direction_name} APROBADO"
                            color = discord.Color.green()
                            decision = "**APROBAR TRADE** ✅"
                        else:
                            title = f"❌ {direction_name} RECHAZADO"
                            color = discord.Color.red()
                            decision = "**RECHAZAR TRADE** ❌"
                        
                        embed = discord.Embed(
                            title=title,
                            description=f"Predicción para {time_info}",
                            color=color,
                            timestamp=datetime.now()
                        )
                        
                        embed.add_field(name="Decisión", value=decision, inline=False)
                        embed.add_field(name="🎯 Confianza ML", value=f"{confidence:.4f} ({confidence*100:.2f}%)", inline=True)
                        embed.add_field(name="📊 Threshold", value=f"{threshold:.4f} ({threshold*100:.2f}%)", inline=True)
                        
                        margin = confidence - threshold
                        margin_pct = margin * 100
                        margin_emoji = "📈" if margin > 0 else "📉"
                        embed.add_field(name=f"{margin_emoji} Margen", value=f"{margin:+.4f} ({margin_pct:+.2f}%)", inline=True)
                        
                        embed.add_field(name="💰 Precio", value=f"${result['price']:.2f}", inline=True)
                        
                        if 'ema15' in df_candle.columns:
                            embed.add_field(name="📈 EMA15", value=f"${df_candle.iloc[0]['ema15']:.2f}", inline=True)
                        if 'vwap' in df_candle.columns:
                            embed.add_field(name="📊 VWAP", value=f"${df_candle.iloc[0]['vwap']:.2f}", inline=True)
                        
                        if ml_result.get('reason'):
                            embed.add_field(name="📝 Razón", value=ml_result['reason'], inline=False)
                
                await status_msg.edit(embed=embed)
            
            else:  # Ambas direcciones
                embeds = []
                
                # Primer embed con resumen
                summary_embed = discord.Embed(
                    title="🔮 Predicción ML - Ambas Direcciones",
                    description=f"Resultados para {time_info}",
                    color=discord.Color.blue(),
                    timestamp=datetime.now()
                )
                
                summary_embed.add_field(name="💰 Precio", value=f"${df_candle.iloc[0]['close']:.2f}", inline=True)
                
                if 'ema15' in df_candle.columns:
                    summary_embed.add_field(name="📊 EMA15", value=f"${df_candle.iloc[0]['ema15']:.2f}", inline=True)
                
                summary_embed.set_footer(text="Detalles por dirección a continuación")
                embeds.append(summary_embed)
                
                # Embeds individuales por dirección
                for result in results:
                    direction_name = result['direction']
                    
                    if result.get('error'):
                        dir_embed = discord.Embed(
                            title=f"❌ {direction_name} - Error",
                            description=result['reason'],
                            color=discord.Color.red()
                        )
                    else:
                        ml_result = result['result']
                        
                        if ml_result.get('error'):
                            dir_embed = discord.Embed(
                                title=f"❌ {direction_name} - ML Error",
                                description=ml_result.get('reason', 'Error desconocido'),
                                color=discord.Color.red()
                            )
                        else:
                            should_trade = ml_result.get('should_trade', False)
                            confidence = ml_result.get('confidence', 0.0)
                            threshold = (config.ML_CONFIDENCE_THRESHOLD_LONG if direction_name == "LONG" 
                                      else config.ML_CONFIDENCE_THRESHOLD_SHORT)
                            
                            if should_trade:
                                title = f"✅ {direction_name} - APROBADO"
                                color = discord.Color.green()
                            else:
                                title = f"❌ {direction_name} - RECHAZADO"
                                color = discord.Color.red()
                            
                            dir_embed = discord.Embed(
                                title=title,
                                color=color
                            )
                            
                            dir_embed.add_field(name="Confianza", value=f"{confidence:.4f} ({confidence*100:.1f}%)", inline=True)
                            dir_embed.add_field(name="Threshold", value=f"{threshold:.4f} ({threshold*100:.1f}%)", inline=True)
                            
                            margin = confidence - threshold
                            if margin > 0:
                                dir_embed.add_field(name="Margen", value=f"+{margin*100:.1f}% ✅", inline=True)
                            else:
                                dir_embed.add_field(name="Margen", value=f"{margin*100:.1f}% ❌", inline=True)
                            
                            if ml_result.get('reason'):
                                dir_embed.add_field(name="Razón", value=ml_result['reason'][:100], inline=False)
                    
                    embeds.append(dir_embed)
                
                # Enviar todos los embeds
                for i, embed in enumerate(embeds):
                    if i == 0:
                        await status_msg.edit(embed=embed)
                    else:
                        await ctx.send(embed=embed)
            
            # Guardar en historial
            self.prediction_history.append({
                'timestamp': datetime.now(),
                'user': ctx.author.name,
                'args': args,
                'results': results
            })
            
            # Mantener historial limitado
            if len(self.prediction_history) > 50:
                self.prediction_history = self.prediction_history[-50:]
            
            print(f"✅ Predicción completada para {ctx.author}")
            
        except Exception as e:
            import traceback
            error_msg = f"❌ Error inesperado en predicción:\n```{str(e)[:300]}```"
            print(f"❌ Error en _execute_predict: {e}")
            traceback.print_exc()
            
            embed = discord.Embed(
                title="❌ Error Crítico en Predicción ML",
                description=error_msg,
                color=discord.Color.red()
            )
            await status_msg.edit(embed=embed)
        
        finally:
            # Limpiar de active_predictions
            task_id = None
            for tid, info in self.active_predictions.items():
                if info["ctx"] == ctx and info["status_msg"] == status_msg:
                    task_id = tid
                    break
            
            if task_id:
                del self.active_predictions[task_id]
                print(f"🧹 Limpiada predicción {task_id}")
    
    @commands.command(name='predictstatus')
    async def predict_status(self, ctx, task_id: str = None):
        """Muestra estado de predicciones en curso o específica"""
        
        if task_id:
            # Estado de una tarea específica
            status = await self.state.task_manager.get_task_status(task_id)
            if status:
                embed = discord.Embed(
                    title=f"📊 Estado Tarea: `{task_id}`",
                    color=discord.Color.blue()
                )
                
                embed.add_field(name="Estado", value=status["status"], inline=True)
                embed.add_field(name="Prioridad", value=status["priority"], inline=True)
                embed.add_field(name="Función", value=status["function"], inline=True)
                embed.add_field(name="Tiempo", value=f"{status['age']:.1f}s", inline=True)
                
                if status.get("completed"):
                    embed.color = discord.Color.green()
                    embed.add_field(name="✅", value="Tarea completada", inline=False)
                elif status["status"] == "running":
                    embed.color = discord.Color.gold()
                    embed.add_field(name="🔄", value="Ejecutándose ahora", inline=False)
                elif "failed" in status["status"]:
                    embed.color = discord.Color.red()
                    embed.add_field(name="❌", value=f"Falló: {status['status']}", inline=False)
                elif status["status"] == "pending":
                    embed.color = discord.Color.orange()
                    
                    # Estimar posición en cola
                    task_stats = await self.state.task_manager.get_stats()
                    queue_pos = "Desconocida"
                    if task_stats["queue_size"] > 0:
                        # Estimación simple
                        avg_time = task_stats.get("avg_process_time", 5)
                        est_wait = avg_time * 2  # Asumiendo 2 tareas antes
                        queue_pos = f"~{est_wait:.0f}s de espera"
                    
                    embed.add_field(name="⏳", value=f"En cola: {queue_pos}", inline=False)
                
                await ctx.send(embed=embed)
            else:
                await ctx.send(f"❌ Tarea `{task_id}` no encontrada")
        
        else:
            # Estado general de predicciones
            stats = await self.state.task_manager.get_stats()
            active_preds = len(self.active_predictions)
            
            embed = discord.Embed(
                title="📊 Estado del Sistema ML",
                color=discord.Color.blue(),
                timestamp=datetime.now()
            )
            
            embed.add_field(name="Predicciones activas", value=str(active_preds), inline=True)
            embed.add_field(name="Tareas en cola", value=str(stats["queue_size"]), inline=True)
            embed.add_field(name="Tareas procesadas", value=str(stats["tasks_processed"]), inline=True)
            embed.add_field(name="Tiempo promedio", value=f"{stats['avg_process_time']:.2f}s", inline=True)
            embed.add_field(name="Fallos", value=str(stats["tasks_failed"]), inline=True)
            
            if active_preds > 0:
                active_list = []
                for tid, info in list(self.active_predictions.items())[:3]:
                    user = info.get('user', 'Desconocido')
                    age = asyncio.get_event_loop().time() - info.get('started_at', 0)
                    active_list.append(f"• `{tid}`: {user} ({age:.0f}s)")
                
                if active_list:
                    embed.add_field(
                        name="📋 Predicciones en curso",
                        value="\n".join(active_list),
                        inline=False
                    )
            
            # Historial reciente
            if self.prediction_history:
                recent = self.prediction_history[-3:] if len(self.prediction_history) >= 3 else self.prediction_history
                recent_list = []
                for pred in reversed(recent):
                    time_ago = (datetime.now() - pred['timestamp']).total_seconds() / 60
                    user = pred.get('user', 'Desconocido')
                    recent_list.append(f"• {user}: hace {time_ago:.0f} min")
                
                if recent_list:
                    embed.add_field(
                        name="🕐 Historial reciente",
                        value="\n".join(recent_list),
                        inline=False
                    )
            
            await ctx.send(embed=embed)
    
    @commands.command(name='mlmodels')
    async def ml_models(self, ctx):
        """Muestra información sobre los modelos ML cargados"""
        if not config.USE_ML:
            await ctx.send("❌ ML está deshabilitado en configuración")
            return
        
        if not self.state.trader.ml_predictor:
            await ctx.send("❌ MLPredictor no inicializado")
            return
        
        try:
            # Obtener info de modelos
            model_info = self.state.trader.ml_predictor.get_model_info()
            
            embed = discord.Embed(
                title="🤖 Modelos ML Cargados",
                color=discord.Color.purple(),
                timestamp=datetime.now()
            )
            
            # Info LONG
            if model_info['has_long_model']:
                long_text = "✅ Modelo cargado\n"
                long_text += f"**Path:** `{config.ML_MODEL_LONG_PATH}`\n"
                long_text += f"**Threshold:** {config.ML_CONFIDENCE_THRESHOLD_LONG:.3f} ({config.ML_CONFIDENCE_THRESHOLD_LONG*100:.1f}%)\n"
                
                if 'long_features' in model_info:
                    features = model_info['long_features']
                    if isinstance(features, (list, tuple)):
                        long_text += f"**Features:** {len(features)}\n"
                        if features:
                            long_text += f"*Ej:* {', '.join(features[:3])}..."
                
                embed.add_field(name="📈 LONG Model", value=long_text, inline=False)
            else:
                embed.add_field(name="📈 LONG Model", value="❌ No cargado", inline=False)
            
            # Info SHORT
            if model_info['has_short_model']:
                short_text = "✅ Modelo cargado\n"
                short_text += f"**Path:** `{config.ML_MODEL_SHORT_PATH}`\n"
                short_text += f"**Threshold:** {config.ML_CONFIDENCE_THRESHOLD_SHORT:.3f} ({config.ML_CONFIDENCE_THRESHOLD_SHORT*100:.1f}%)\n"
                
                if 'short_features' in model_info:
                    features = model_info['short_features']
                    if isinstance(features, (list, tuple)):
                        short_text += f"**Features:** {len(features)}\n"
                        if features:
                            short_text += f"*Ej:* {', '.join(features[:3])}..."
                
                embed.add_field(name="📉 SHORT Model", value=short_text, inline=False)
            else:
                embed.add_field(name="📉 SHORT Model", value="❌ No cargado", inline=False)
            
            # Early Exit
            if model_info.get('has_early_exit', False):
                embed.add_field(
                    name="🔄 Early Exit Model",
                    value=f"✅ Cargado\n**Path:** `{config.EARLY_EXIT_MODEL_PATH}`\n"
                          f"**Threshold:** {config.EARLY_EXIT_THRESHOLD:.3f}",
                    inline=False
                )
            else:
                embed.add_field(name="🔄 Early Exit Model", value="❌ No cargado", inline=False)
            
            # Configuración ML
            config_text = f"**USE_ML:** {config.USE_ML}\n"
            config_text += f"**USE_TP_MODEL:** {config.USE_TP_MODEL}\n"
            config_text += f"**USE_EXTEND_MODEL:** {config.USE_EXTEND_MODEL}\n"
            config_text += f"**USE_EARLY_EXIT:** {config.USE_EARLY_EXIT}"
            
            embed.add_field(name="⚙️ Configuración", value=config_text, inline=False)
            
            await ctx.send(embed=embed)
            
        except Exception as e:
            await ctx.send(f"❌ Error obteniendo info de modelos: {str(e)}")
            traceback.print_exc()
    
    @commands.command(name='clearpredictions')
    @commands.is_owner()
    async def clear_predictions(self, ctx):
        """Limpia el historial de predicciones (solo owner)"""
        self.active_predictions.clear()
        self.prediction_history.clear()
        
        embed = discord.Embed(
            title="🧹 Historial Limpiado",
            description="Todos los registros de predicciones han sido eliminados",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)
    
    # ============================================
    # COMANDOS DE ANÁLISIS DE PREDICCIONES ML
    # ============================================
    
    @commands.command(name='mlstats')
    async def ml_stats(self, ctx):
        """
        Muestra estadísticas de las predicciones ML guardadas
        
        Uso: !mlstats
        """
        try:
            stats = self.state.ml_predictions.get_stats()
            
            if stats.get('total_predictions', 0) == 0:
                await ctx.send("📊 No hay predicciones ML guardadas aún.\n"
                              "Las predicciones se guardan automáticamente cuando el bot está corriendo.")
                return
            
            embed = discord.Embed(
                title="📊 Estadísticas de Predicciones ML",
                description="Análisis de todas las predicciones generadas por el bot",
                color=discord.Color.blue(),
                timestamp=datetime.now()
            )
            
            # Totales
            embed.add_field(
                name="📈 Totales",
                value=f"Total Predicciones: **{stats['total_predictions']:,}**\n"
                      f"Señales Generadas: **{stats['signals_generated']:,}**\n"
                      f"Ratio Señales: **{stats.get('signals_ratio', 0)*100:.1f}%**",
                inline=False
            )
            
            # Por dirección
            embed.add_field(
                name="🎯 Por Dirección",
                value=f"LONG: **{stats['long_predictions']:,}**\n"
                      f"SHORT: **{stats['short_predictions']:,}**",
                inline=True
            )
            
            # Confianza promedio
            embed.add_field(
                name="🔮 Confianza ML",
                value=f"Probabilidad Prom: **{stats['avg_probability']:.1%}**\n"
                      f"Confianza Prom: **{stats['avg_confidence']:.1%}**",
                inline=True
            )
            
            embed.set_footer(text="Usa !mlrecent para ver predicciones recientes")
            
            await ctx.send(embed=embed)
        
        except Exception as e:
            await ctx.send(f"❌ Error obteniendo estadísticas ML: {str(e)}")
            traceback.print_exc()
    
    @commands.command(name='mlrecent')
    async def ml_recent(self, ctx, limit: int = 10):
        """
        Muestra las predicciones ML más recientes
        
        Uso:
            !mlrecent       → Últimas 10 predicciones
            !mlrecent 20    → Últimas 20 predicciones
        """
        try:
            limit = max(1, min(limit, 50))  # Entre 1 y 50
            
            df = self.state.ml_predictions.get_recent_predictions(limit=limit)
            
            if df.height == 0:
                await ctx.send("📊 No hay predicciones ML guardadas.")
                return
            
            embed = discord.Embed(
                title=f"📜 Últimas {df.height} Predicciones ML",
                description="Predicciones generadas automáticamente por el bot",
                color=discord.Color.blue()
            )
            
            for i, row in enumerate(df.head(10).iter_rows(named=True), 1):
                # Formatear predicción
                direction = row['direction']
                prob = row['probability']
                threshold = row['threshold_used']
                signal = "✅ SÍ" if row['signal_generated'] else "❌ NO"
                
                # Emoji según resultado
                if row['signal_generated']:
                    emoji = "🟢" if direction == "LONG" else "🔴"
                else:
                    emoji = "⚪"
                
                # Timestamp
                try:
                    ts = pd.to_datetime(row['timestamp']).strftime('%Y-%m-%d %H:%M')
                except:
                    ts = str(row['timestamp'])[:16]
                
                # Crear texto
                pred_text = f"{emoji} **{direction}** | Prob: `{prob:.1%}`\n"
                pred_text += f"Threshold: `{threshold:.1%}` | Señal: {signal}\n"
                pred_text += f"Precio: `${row['close_price']:.2f}`"
                
                embed.add_field(
                    name=f"#{i} - {ts}",
                    value=pred_text,
                    inline=False
                )
            
            if df.height > 10:
                embed.set_footer(text=f"Mostrando 10 de {df.height} predicciones")
            
            await ctx.send(embed=embed)
        
        except Exception as e:
            await ctx.send(f"❌ Error obteniendo predicciones recientes: {str(e)}")
            traceback.print_exc()
    
    @commands.command(name='mlcheck')
    async def ml_check(self, ctx, *, timestamp_str: str):
        """
        Busca la predicción ML para un timestamp específico
        
        Uso:
            !mlcheck 2025-12-30 21:01
            !mlcheck 2025-12-30 21:01:00
        
        Útil para comparar predicciones y detectar inconsistencias
        """
        try:
            # Parsear timestamp
            try:
                if len(timestamp_str.strip().split()) == 2:
                    timestamp_str += ":00"
                timestamp = pd.to_datetime(timestamp_str)
            except:
                await ctx.send("❌ Formato de timestamp inválido.\n"
                              "Usa: `!mlcheck YYYY-MM-DD HH:MM` o `YYYY-MM-DD HH:MM:SS`")
                return
            
            # Buscar predicción
            result = self.state.ml_predictions.compare_predictions(timestamp)
            
            if not result['found']:
                await ctx.send(f"🔍 No se encontraron predicciones para:\n"
                              f"`{timestamp.strftime('%Y-%m-%d %H:%M:%S')}`\n\n"
                              f"Las predicciones solo se guardan cuando el bot detecta cruces de EMA.")
                return
            
            embed = discord.Embed(
                title=f"🔍 Predicciones para {timestamp.strftime('%Y-%m-%d %H:%M')}",
                description=f"Se encontraron **{result['count']}** predicción(es)",
                color=discord.Color.green() if result['count'] == 1 else discord.Color.orange()
            )
            
            for i, pred in enumerate(result['predictions'], 1):
                direction = pred['direction']
                prob = pred['probability']
                threshold = pred['threshold']
                signal = "✅ SÍ" if pred['signal_generated'] else "❌ NO"
                
                emoji = "🟢" if signal == "✅ SÍ" else "🔴"
                
                pred_text = f"{emoji} **{direction}**\n"
                pred_text += f"Probabilidad: `{prob:.1%}`\n"
                pred_text += f"Threshold: `{threshold:.1%}`\n"
                pred_text += f"Señal Generada: {signal}\n"
                pred_text += f"Creada: `{pred['created_at']}`"
                
                embed.add_field(
                    name=f"Predicción #{i}",
                    value=pred_text,
                    inline=True
                )
            
            # Advertencia si hay inconsistencias
            if result.get('warning'):
                embed.add_field(
                    name="⚠️ Advertencia",
                    value=result['warning'],
                    inline=False
                )
            
            await ctx.send(embed=embed)
        
        except Exception as e:
            await ctx.send(f"❌ Error buscando predicción: {str(e)}")
            traceback.print_exc()
    
    @commands.command(name='mlexport')
    @commands.is_owner()
    async def ml_export(self, ctx):
        """
        Exporta predicciones ML para análisis externo (solo owner)
        
        Uso: !mlexport
        """
        try:
            self.state.ml_predictions.export_for_analysis(
                output_file='data/ml_predictions_analysis.csv'
            )
            
            embed = discord.Embed(
                title="📤 Predicciones Exportadas",
                description="Las predicciones han sido exportadas para análisis",
                color=discord.Color.green()
            )
            embed.add_field(
                name="Archivo",
                value="`data/ml_predictions_analysis.csv`",
                inline=False
            )
            embed.add_field(
                name="Próximos Pasos",
                value="1. Abre el archivo en Excel/Sheets\n"
                      "2. Marca predicciones correctas en `was_correct`\n"
                      "3. Agrega PnL en `pnl_if_traded`\n"
                      "4. Analiza patrones de acierto/fallo",
                inline=False
            )
            
            await ctx.send(embed=embed)
        
        except Exception as e:
            await ctx.send(f"❌ Error exportando predicciones: {str(e)}")
            traceback.print_exc()
    
    @predict.error
    async def predict_error(self, ctx, error):
        """Manejo de errores para el comando predict"""
        if isinstance(error, commands.CommandInvokeError):
            original = error.original
            
            if isinstance(original, asyncio.TimeoutError):
                await ctx.send("⏱️ **Timeout:** El comando tardó demasiado.\n"
                              "El bot está ocupado procesando otras tareas.\n"
                              "Intenta nuevamente en 30 segundos.")
            else:
                await ctx.send(f"❌ **Error inesperado:**\n```{str(original)[:200]}```")
        else:
            await ctx.send(f"❌ Error: {str(error)}")


async def setup(bot):
    await bot.add_cog(MLCog(bot))