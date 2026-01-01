# cogs/data_cog.py
"""
Cog de Gestión de Datos - Archivado y almacenamiento
Comandos: !archive, !storage, !autoarchive
"""
import discord
from discord.ext import commands, tasks
from datetime import datetime, timedelta
from pathlib import Path
import asyncio

import config
from .shared_state import get_shared_state


class DataCog(commands.Cog, name="Data Management"):
    """Comandos de gestión de datos y archivado"""
    
    def __init__(self, bot):
        self.bot = bot
        self.state = get_shared_state()
    
    @commands.Cog.listener()
    async def on_ready(self):
        """Inicia task de archivado automático"""
        if config.AUTO_ARCHIVE_ENABLED and not self.auto_archive_task.is_running():
            self.auto_archive_task.start()
            print("📦 Task de archivado automático iniciado")
    
    @commands.command(name='archive')
    async def archive(self, ctx, days: int = 5):
        """
        Archiva datos antiguos al CSV mensual
        
        Uso:
            !archive      → Mantiene últimos 5 días
            !archive 7    → Mantiene últimos 7 días
        """
        await ctx.send(f"📦 Archivando datos (manteniendo últimos {days} días)...")
        
        async with self.state.data_lock:
            try:
                self.state.data_manager.archive_old_data(days_to_keep=days)
                
                stats = self.state.data_manager.get_storage_stats()
                
                embed = discord.Embed(
                    title="📦 Archivado Completado",
                    color=discord.Color.green(),
                    timestamp=datetime.now()
                )
                
                embed.add_field(
                    name="CSV Operacional",
                    value=f"{stats['operational_rows']:,} filas\n"
                          f"{stats['operational_size_mb']:.2f} MB",
                    inline=True
                )
                
                embed.add_field(
                    name="CSV Histórico",
                    value=f"{stats['total_historical_rows']:,} filas\n"
                          f"{stats['total_historical_size_mb']:.2f} MB\n"
                          f"{len(stats['historical_files'])} archivos",
                    inline=True
                )
                
                await ctx.send(embed=embed)
            
            except Exception as e:
                await ctx.send(f"❌ Error: {str(e)}")
    
    @commands.command(name='storage')
    async def storage(self, ctx):
        """Muestra estadísticas de almacenamiento de datos"""
        async with self.state.data_lock:
            stats = self.state.data_manager.get_storage_stats()
        
        embed = discord.Embed(
            title="💾 Estadísticas de Almacenamiento",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )
        
        # Operacional
        embed.add_field(
            name="📊 CSV Operacional",
            value=f"Filas: {stats['operational_rows']:,}\n"
                  f"Tamaño: {stats['operational_size_mb']:.2f} MB\n"
                  f"Archivo: `{Path(stats['operational_file']).name}`",
            inline=False
        )
        
        # Histórico
        if stats['historical_files']:
            files_text = ""
            for file_info in stats['historical_files'][:5]:
                files_text += f"📁 `{file_info['file']}`\n"
                files_text += f"   {file_info['rows']:,} filas, {file_info['size_mb']:.2f} MB\n"
            
            if len(stats['historical_files']) > 5:
                files_text += f"\n... y {len(stats['historical_files']) - 5} archivos más"
            
            embed.add_field(
                name=f"📚 CSV Histórico ({len(stats['historical_files'])} archivos)",
                value=f"Filas totales: {stats['total_historical_rows']:,}\n"
                      f"Tamaño total: {stats['total_historical_size_mb']:.2f} MB\n\n"
                      f"{files_text}",
                inline=False
            )
        else:
            embed.add_field(
                name="📚 CSV Histórico",
                value="No hay archivos históricos aún",
                inline=False
            )
        
        await ctx.send(embed=embed)
    
    @commands.command(name='autoarchive')
    async def autoarchive(self, ctx, action: str = "status"):
        """
        Controla el archivado automático
        
        Uso:
            !autoarchive status  → Ver estado
            !autoarchive now     → Forzar archivado inmediato
            !autoarchive start   → Iniciar task
            !autoarchive stop    → Detener task
        """
        action = action.lower()
        
        if action == "status":
            is_running = self.auto_archive_task.is_running()
            next_run = self.auto_archive_task.next_iteration
            last_archive = self.state.get_last_archive_date()
            
            embed = discord.Embed(
                title="📦 Estado del Archivado Automático",
                color=discord.Color.blue() if is_running else discord.Color.red()
            )
            
            embed.add_field(
                name="Estado",
                value="🟢 Activo" if is_running else "🔴 Detenido",
                inline=True
            )
            
            embed.add_field(
                name="Hora Configurada",
                value=f"{config.AUTO_ARCHIVE_HOUR:02d}:{config.AUTO_ARCHIVE_MINUTE:02d}",
                inline=True
            )
            
            if last_archive:
                embed.add_field(
                    name="Último Archivado",
                    value=last_archive.strftime("%Y-%m-%d %H:%M:%S"),
                    inline=True
                )
            
            if is_running and next_run:
                embed.add_field(
                    name="Próxima Ejecución",
                    value=next_run.strftime("%Y-%m-%d %H:%M:%S"),
                    inline=True
                )
            
            await ctx.send(embed=embed)
        
        elif action == "now":
            await ctx.send("📦 Ejecutando archivado inmediato...")
            
            async with self.state.data_lock:
                try:
                    self.state.data_manager.archive_old_data(days_to_keep=5)
                    self.state.save_last_archive_date(datetime.now())
                    
                    stats = self.state.data_manager.get_storage_stats()
                    
                    embed = discord.Embed(
                        title="✅ Archivado Inmediato Completado",
                        color=discord.Color.green()
                    )
                    
                    embed.add_field(
                        name="CSV Operacional",
                        value=f"{stats['operational_rows']:,} filas",
                        inline=True
                    )
                    
                    embed.add_field(
                        name="CSV Histórico",
                        value=f"{stats['total_historical_rows']:,} filas",
                        inline=True
                    )
                    
                    await ctx.send(embed=embed)
                
                except Exception as e:
                    await ctx.send(f"❌ Error: {str(e)}")
        
        elif action == "start":
            if self.auto_archive_task.is_running():
                await ctx.send("⚠️ El archivado automático ya está activo")
            else:
                self.auto_archive_task.start()
                await ctx.send("✅ Archivado automático iniciado")
        
        elif action == "stop":
            if not self.auto_archive_task.is_running():
                await ctx.send("⚠️ El archivado automático ya está detenido")
            else:
                self.auto_archive_task.cancel()
                await ctx.send("✅ Archivado automático detenido")
        
        else:
            await ctx.send("❌ Acción inválida. Usa: `status`, `now`, `start` o `stop`")
    
    # ============================================
    # TASK DE ARCHIVADO AUTOMÁTICO
    # ============================================
    
    @tasks.loop(hours=24)
    async def auto_archive_task(self):
        """Task de archivado automático diario"""
        if not self.state.should_archive_now():
            print(f"⏭️ Ya se archivó hoy, saltando...")
            return
        
        print("\n" + "="*60)
        print("🕐 ARCHIVADO AUTOMÁTICO")
        print("="*60)
        
        try:
            async with self.state.data_lock:
                self.state.data_manager.archive_old_data(days_to_keep=5)
                self.state.save_last_archive_date(datetime.now())
                
                stats = self.state.data_manager.get_storage_stats()
                
                print(f"✅ Archivado completado:")
                print(f"   CSV Operacional: {stats['operational_rows']:,} filas")
                print(f"   CSV Histórico: {stats['total_historical_rows']:,} filas")
                
                if self.state.alert_channel:
                    embed = discord.Embed(
                        title="📦 Archivado Automático Completado",
                        description="Datos antiguos archivados exitosamente",
                        color=discord.Color.green(),
                        timestamp=datetime.now()
                    )
                    
                    embed.add_field(
                        name="CSV Operacional",
                        value=f"{stats['operational_rows']:,} filas ({stats['operational_size_mb']:.2f} MB)",
                        inline=True
                    )
                    
                    embed.add_field(
                        name="CSV Histórico",
                        value=f"{stats['total_historical_rows']:,} filas ({stats['total_historical_size_mb']:.2f} MB)",
                        inline=True
                    )
                    
                    await self.state.alert_channel.send(embed=embed)
        
        except Exception as e:
            error_msg = f"❌ Error en archivado: {str(e)}"
            print(error_msg)
            
            if self.state.alert_channel:
                await self.state.alert_channel.send(error_msg)
    
    @auto_archive_task.before_loop
    async def before_auto_archive(self):
        """Configura archivado inteligente"""
        await self.bot.wait_until_ready()
        
        now = datetime.now()
        target_hour = config.AUTO_ARCHIVE_HOUR
        target_minute = config.AUTO_ARCHIVE_MINUTE
        
        next_run = now.replace(
            hour=target_hour,
            minute=target_minute,
            second=0,
            microsecond=0
        )
        
        if now >= next_run:
            if self.state.should_archive_now():
                print(f"\n⚡ ARCHIVADO INMEDIATO")
                print(f"   Ya pasó la hora ({target_hour:02d}:{target_minute:02d})")
                print(f"   Ejecutando ahora...\n")
                return
            else:
                next_run += timedelta(days=1)
        
        seconds_until_run = (next_run - now).total_seconds()
        
        print(f"\n⏰ Configurando archivado automático...")
        print(f"   Hora actual: {now.strftime('%H:%M:%S')}")
        print(f"   Hora configurada: {target_hour:02d}:{target_minute:02d}")
        print(f"   Próximo archivado: {next_run.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   Esperando: {seconds_until_run/3600:.1f} horas\n")
        
        await asyncio.sleep(seconds_until_run)


async def setup(bot):
    await bot.add_cog(DataCog(bot))