# cogs/trading_cog.py - VERSIÓN CORREGIDA
"""
Cog de Trading - Comandos principales y loop de mercado
Comandos: !start, !stop, !status, !check
"""
import discord
from discord.ext import commands, tasks
import pandas as pd
from datetime import datetime
import traceback
import asyncio

import config
from .shared_state import get_shared_state
from .core_handlers import TradingHandlers
from .background_tasks import TaskPriority  # ⭐ IMPORT FALTANTE


class TradingCog(commands.Cog, name="Trading"):
    """Comandos de trading y monitoreo del mercado"""
    
    def __init__(self, bot):
        self.bot = bot
        self.state = get_shared_state()
        self.handlers = TradingHandlers(self.state)
        self.current_market_task = None  # Para rastrear la tarea actual
    
    @commands.Cog.listener()
    async def on_ready(self):
        """Ejecuta cuando el cog está listo"""
        # Intentar obtener canal configurado
        if config.DISCORD_CHANNEL_ID and config.DISCORD_CHANNEL_ID != 0:
            channel = self.bot.get_channel(config.DISCORD_CHANNEL_ID)
            if channel:
                self.state.alert_channel = channel
                print(f"✅ Canal configurado: {channel.name}")
                
                # Verificar estado previo
                await self._check_previous_state()
    
    async def _check_previous_state(self):
        """Verifica si hay trades o señales del estado anterior"""
        if self.state.state_manager.has_active_trade():
            trade = self.state.state_manager.get_active_trade()
            direction_name = "LONG" if trade['direction'] == 1 else "SHORT"
            
            embed = discord.Embed(
                title="📊 Trade Activo Detectado",
                description="Se detectó un trade activo de la sesión anterior",
                color=discord.Color.blue()
            )
            embed.add_field(name="Dirección", value=direction_name, inline=True)
            embed.add_field(name="Entry", value=f"${trade['entry_price']:.2f}", inline=True)
            embed.add_field(name="SL", value=f"${trade['stop_loss']:.2f}", inline=True)
            embed.add_field(name="TP", value=f"${trade['take_profit']:.2f}", inline=True)
            
            if trade.get('is_partial', False):
                embed.add_field(name="Estado", value="🎯 Partial (50% cerrado)", inline=False)
            
            if self.state.alert_channel:
                await self.state.alert_channel.send(embed=embed)
        
        elif self.state.state_manager.has_pending_signal():
            signal = self.state.state_manager.get_pending_signal()
            direction_name = "LONG" if signal['direction'] == 1 else "SHORT"
            
            embed = discord.Embed(
                title="⏳ Señal Pendiente Detectada",
                description="Se detectó una señal pendiente de la sesión anterior",
                color=discord.Color.gold()
            )
            embed.add_field(name="Dirección", value=direction_name, inline=True)
            embed.add_field(name="Entry", value=f"${signal['entry_price']:.2f}", inline=True)
            
            if self.state.alert_channel:
                await self.state.alert_channel.send(embed=embed)
    
    @commands.command(name='start')
    async def start(self, ctx):
        """Inicia el monitoreo automático del mercado"""
        if self.state.is_running:
            await ctx.send("⚠️ El monitoreo ya está activo")
            return
        
        # Configurar canal de alertas
        self.state.alert_channel = ctx.channel
        print(f"📢 Canal de alertas: {ctx.channel}")
        
        # ⭐ USAR BACKGROUND TASK para inicialización pesada
        embed = discord.Embed(
            title="🔄 Iniciando Bot",
            description="Inicializando datos en background...",
            color=discord.Color.blue()
        )
        embed.add_field(name="Estado", value="⏳ Por favor espera")
        status_msg = await ctx.send(embed=embed)
        
        # Ejecutar inicialización en background
        await self.state.task_manager.add_task(
            self._initialize_bot_background,
            ctx,
            status_msg,
            priority=TaskPriority.HIGH
        )
    
    async def _initialize_bot_background(self, ctx, status_msg):
        """Inicialización del bot en background"""
        try:
            # Actualizar mensaje
            embed = discord.Embed(
                title="🔄 Inicializando datos...",
                color=discord.Color.gold()
            )
            await status_msg.edit(embed=embed)
            
            # Inicializar datos (con lock de archivo, no lock completo)
            async with self.state.data_file_lock:
                success, message = self.state.trader.initialize_data()
                if not success:
                    embed = discord.Embed(
                        title="❌ Error",
                        description=message,
                        color=discord.Color.red()
                    )
                    await status_msg.edit(embed=embed)
                    return
                
                embed = discord.Embed(
                    title="📊 Calculando indicadores...",
                    color=discord.Color.gold()
                )
                await status_msg.edit(embed=embed)
                
                # Calcular indicadores
                df = pd.read_csv(config.DATA_FILE)
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df = self.state.trader.initialize_all_indicators(df)
                df = self.state.trader._clean_duplicate_columns(df)
                df.to_csv(config.DATA_FILE, index=False)
            
            # Iniciar monitoreo
            self.state.is_running = True
            if not self.check_market.is_running():
                self.check_market.start()
            
            embed = discord.Embed(
                title="✅ Bot Iniciado",
                description=f"{message}\n\n"
                           f"El bot verificará el mercado cada {config.CHECK_INTERVAL_SECONDS}s\n"
                           f"Las alertas se enviarán a este canal",
                color=discord.Color.green()
            )
            await status_msg.edit(embed=embed)
            
        except Exception as e:
            embed = discord.Embed(
                title="❌ Error en inicialización",
                description=str(e)[:500],
                color=discord.Color.red()
            )
            await status_msg.edit(embed=embed)
            traceback.print_exc()
    
    @commands.command(name='stop')
    async def stop(self, ctx):
        """Detiene el monitoreo automático"""
        if not self.state.is_running:
            await ctx.send("⚠️ El monitoreo no está activo")
            return
        
        self.state.is_running = False
        if self.check_market.is_running():
            self.check_market.cancel()
        
        embed = discord.Embed(
            title="⏸️ Monitoreo Detenido",
            description="El monitoreo automático ha sido detenido",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)
    
    @commands.command(name='status')
    async def status(self, ctx):
        """Muestra el estado actual del bot"""
        embed = discord.Embed(
            title="📊 Estado del Bot",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )
        
        # Estado del monitoreo
        monitoring_status = "🟢 Activo" if self.state.is_running else "🔴 Detenido"
        embed.add_field(name="Monitoreo", value=monitoring_status, inline=False)
        
        # Último chequeo
        last_check = self.state.state_manager.state.get('last_check')
        if last_check:
            embed.add_field(name="Último Chequeo", value=last_check, inline=False)
        
        # Trade activo
        if self.state.state_manager.has_active_trade():
            trade = self.state.state_manager.get_active_trade()
            direction_name = "LONG" if trade['direction'] == 1 else "SHORT"
            
            status_text = f"**{direction_name}**\n"
            status_text += f"Entry: ${trade['entry_price']:.2f}\n"
            status_text += f"SL: ${trade['stop_loss']:.2f}\n"
            status_text += f"TP: ${trade['take_profit']:.2f}"
            
            if trade.get('is_partial', False):
                status_text += "\n🎯 Estado: Partial (50% cerrado)"
            
            embed.add_field(name="Trade Activo", value=status_text, inline=False)
        
        # Señal pendiente
        elif self.state.state_manager.has_pending_signal():
            signal = self.state.state_manager.get_pending_signal()
            direction_name = "LONG" if signal['direction'] == 1 else "SHORT"
            
            signal_text = f"**{direction_name}**\n"
            signal_text += f"Entry: ${signal['entry_price']:.2f}\n"
            signal_text += f"Velas esperando: {signal.get('candles_since_created', 0)}/12"
            
            embed.add_field(name="Señal Pendiente", value=signal_text, inline=False)
        else:
            embed.add_field(name="Posición", value="Sin posición activa", inline=False)
        
        # Stats
        stats = self.state.state_manager.get_stats()
        stats_text = f"Total: {stats['total_trades']}\n"
        stats_text += f"Win Rate: {stats['win_rate']:.1f}%\n"
        stats_text += f"PnL Total: {stats['total_pnl']:+.2f}%"
        
        embed.add_field(name="Estadísticas", value=stats_text, inline=False)
        
        # Estado del task manager (nuevo)
        try:
            task_stats = await self.state.task_manager.get_stats()
            tasks_text = f"En cola: {task_stats['queue_size']}\n"
            tasks_text += f"Procesadas: {task_stats['tasks_processed']}\n"
            tasks_text += f"Tiempo avg: {task_stats['avg_process_time']:.2f}s"
            embed.add_field(name="📊 Background Tasks", value=tasks_text, inline=True)
        except:
            pass
        
        await ctx.send(embed=embed)
    
    @commands.command(name='check')
    async def check(self, ctx):
        """Ejecuta un chequeo manual del mercado"""
        await ctx.send("🔍 Ejecutando chequeo manual...")
        
        # Crear mensaje de estado
        embed = discord.Embed(
            title="🔍 Chequeo Manual Encolado",
            description="El chequeo se ejecutará en background",
            color=discord.Color.blue()
        )
        status_msg = await ctx.send(embed=embed)
        
        # Ejecutar en background
        await self.state.task_manager.add_task(
            self._execute_manual_check,
            ctx,
            status_msg,
            priority=TaskPriority.HIGH
        )
    
    async def _execute_manual_check(self, ctx, status_msg):
        """Ejecuta chequeo manual en background"""
        try:
            # Guardar canal original
            original_channel = self.state.alert_channel
            self.state.alert_channel = ctx.channel
            
            # Actualizar mensaje
            embed = discord.Embed(
                title="🔍 Procesando chequeo manual...",
                color=discord.Color.gold()
            )
            await status_msg.edit(embed=embed)
            
            # Ejecutar chequeo
            await self._process_market_check()
            
            # Restaurar canal
            self.state.alert_channel = original_channel
            
            # Mensaje final
            embed = discord.Embed(
                title="✅ Chequeo Manual Completado",
                description="El chequeo se ejecutó exitosamente en background",
                color=discord.Color.green()
            )
            await status_msg.edit(embed=embed)
            
        except Exception as e:
            embed = discord.Embed(
                title="❌ Error en chequeo manual",
                description=str(e)[:500],
                color=discord.Color.red()
            )
            await status_msg.edit(embed=embed)
            traceback.print_exc()
    
    # ============================================
    # LOOP DE MERCADO PRINCIPAL
    # ============================================
    
    @tasks.loop(seconds=config.CHECK_INTERVAL_SECONDS)
    async def check_market(self):
        """
        Loop principal que programa chequeos del mercado
        Solo programa las tareas, no ejecuta directamente
        """
        if not self.state.is_running or not self.state.alert_channel:
            return
        
        try:
            # Verificar si ya hay una tarea de mercado en curso
            if self.current_market_task:
                task_status = await self.state.task_manager.get_task_status(
                    self.current_market_task
                )
                
                # Si la tarea aún está en cola o ejecutándose, saltar
                if task_status and task_status["status"] in ["pending", "running"]:
                    print(f"⏭️ Ya hay un chequeo en curso ({self.current_market_task}), saltando...")
                    return
                else:
                    # Tarea completada o fallida, limpiar referencia
                    self.current_market_task = None
            
            # Programar nuevo chequeo
            task_id = await self.state.task_manager.add_task(
                self._process_market_check,
                priority=TaskPriority.NORMAL
            )
            self.current_market_task = task_id
            
            print(f"📅 Chequeo de mercado programado: {task_id}")
            
        except Exception as e:
            print(f"❌ Error al programar chequeo: {e}")
            traceback.print_exc()
    
    async def _process_market_check(self):
        """Procesamiento real del chequeo (se ejecuta en background)"""
        try:
            now = datetime.now()
            print(f"\n{'='*60}")
            print(f"🕐 [{now.strftime('%Y-%m-%d %H:%M:%S')}] Procesando mercado (background)")
            print(f"{'='*60}")
            
            if not self.state.alert_channel:
                print("⚠️ No hay canal configurado")
                return
            
            # ⭐ USAR LOCK ESPECÍFICO para archivo de datos
            async with self.state.data_file_lock:
                # Actualizar datos
                print(f"📥 Actualizando datos...")
                success, message = self.state.trader.update_data()
                if not success:
                    print(f"❌ {message}")
                    return
                print(f"✅ {message}")
                
                # Cargar datos
                df = pd.read_csv(config.DATA_FILE)
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            # Procesar (sin lock, ya tenemos los datos en memoria)
            last_idx = len(df) - 1
            needs_processing = False
            key_indicators = ['ema15', 'rsi', 'atr', 'vwap']
            
            for ind in key_indicators:
                if ind not in df.columns or pd.isna(df.loc[last_idx, ind]):
                    needs_processing = True
                    break
            
            if needs_processing:
                print(f"🔄 Procesando indicadores...")
                async with self.state.data_file_lock:
                    df = self.state.trader.process_new_candle(df, last_idx)
                    df.to_csv(config.DATA_FILE, index=False)
                print(f"✅ Indicadores procesados")
            
            # Verificar features ML
            if self.state.trader.ml_predictor:
                required_features = self.state.trader.ml_predictor.get_all_required_features()
                nan_in_last = [f for f in required_features 
                              if f in df.columns and pd.isna(df.loc[last_idx, f])]
                
                if nan_in_last:
                    print(f"🔄 Recalculando TODOS los indicadores...")
                    async with self.state.data_file_lock:
                        df = self.state.trader.initialize_all_indicators(df)
                        df.to_csv(config.DATA_FILE, index=False)
                    print(f"✅ Indicadores recalculados")
            
            # Actualizar timestamp (con lock de estado)
            async with self.state.state_lock:
                self.state.state_manager.update_last_check()
            
            # Verificar estado del trading
            print(f"🔍 Verificando estado...")
            
            # ⭐ IMPORTANTE: Usar handlers con los datos ya cargados
            if self.state.state_manager.has_active_trade():
                print(f"📈 Trade activo")
                await self.handlers.handle_active_trade(df, self.state.alert_channel)
            elif self.state.state_manager.has_pending_signal():
                print(f"⏳ Señal pendiente")
                await self.handlers.handle_pending_signal(df, self.state.alert_channel)
            else:
                print(f"🔎 Buscando señales...")
                await self.handlers.handle_no_position(df, self.state.alert_channel)
            
            end_time = datetime.now()
            duration = (end_time - now).total_seconds()
            print(f"✅ Chequeo completado ({duration:.1f}s)")
            print(f"{'='*60}\n")
        
        except Exception as e:
            print(f"❌ Error en process_market_check:")
            traceback.print_exc()
            
            if self.state.alert_channel:
                try:
                    error_msg = f"❌ Error en chequeo de mercado:\n```{str(e)[:500]}```"
                    await self.state.alert_channel.send(error_msg)
                except:
                    pass
    
    @check_market.before_loop
    async def before_check_market(self):
        """Sincroniza con el reloj antes de iniciar el loop"""
        await self.bot.wait_until_ready()
        
        now = datetime.now()
        seconds_until_next_minute = 60 - now.second
        
        print(f"\n⏰ Sincronizando con el reloj...")
        print(f"   Hora actual: {now.strftime('%H:%M:%S')}")
        print(f"   Esperando {seconds_until_next_minute}s...\n")
        
        await asyncio.sleep(seconds_until_next_minute)
    
    @check_market.after_loop
    async def after_check_market(self):
        """Limpieza cuando el loop se detiene"""
        if self.check_market.is_being_cancelled():
            print("🛑 Loop de mercado detenido")
            self.current_market_task = None


async def setup(bot):
    """Función requerida para cargar el cog"""
    await bot.add_cog(TradingCog(bot))