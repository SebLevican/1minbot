# cogs/admin_cog.py
"""
Cog Administrativo - Comandos de gestión del bot
Comandos: !reload, !load, !unload, !cogs, !shutdown
"""
import discord
from discord.ext import commands
import traceback

from .shared_state import get_shared_state


class AdminCog(commands.Cog, name="Admin"):
    """Comandos administrativos (hot-reload, etc)"""
    
    def __init__(self, bot):
        self.bot = bot
        self.state = get_shared_state()
    
    @commands.command(name='reload')
    @commands.is_owner()
    async def reload(self, ctx, cog: str):
        """
        Recarga un cog sin reiniciar el bot (HOT-RELOAD)
        
        Uso:
            !reload trading_cog
            !reload ml_cog
            !reload all  → Recarga todos
        
        Requiere: Ser owner del bot
        """
        if cog.lower() == 'all':
            # Recargar todos los cogs
            cogs_list = [
                'cogs.trading_cog',
                'cogs.stats_cog',
                'cogs.ml_cog',
                'cogs.real_trades_cog',
                'cogs.data_cog',
                'cogs.admin_cog',
                'cogs.help_cog',
            ]
            
            results = []
            for cog_name in cogs_list:
                try:
                    await self.bot.reload_extension(cog_name)
                    results.append(f"✅ {cog_name}")
                except Exception as e:
                    results.append(f"❌ {cog_name}: {str(e)[:50]}")
            
            await ctx.send("🔄 **Recargando todos los cogs:**\n" + "\n".join(results))
        else:
            # Recargar un cog específico
            if not cog.startswith('cogs.'):
                cog = f'cogs.{cog}'
            
            try:
                await self.bot.reload_extension(cog)
                await ctx.send(f"✅ Cog `{cog}` recargado exitosamente")
            except commands.ExtensionNotLoaded:
                await ctx.send(f"❌ Cog `{cog}` no está cargado")
            except commands.ExtensionNotFound:
                await ctx.send(f"❌ Cog `{cog}` no encontrado")
            except Exception as e:
                await ctx.send(f"❌ Error recargando `{cog}`:\n```{str(e)[:500]}```")
                traceback.print_exc()
    
    @commands.command(name='load')
    @commands.is_owner()
    async def load(self, ctx, cog: str):
        """
        Carga un cog
        
        Uso: !load trading_cog
        Requiere: Ser owner del bot
        """
        if not cog.startswith('cogs.'):
            cog = f'cogs.{cog}'
        
        try:
            await self.bot.load_extension(cog)
            await ctx.send(f"✅ Cog `{cog}` cargado exitosamente")
        except commands.ExtensionAlreadyLoaded:
            await ctx.send(f"⚠️ Cog `{cog}` ya está cargado. Usa `!reload {cog}`")
        except commands.ExtensionNotFound:
            await ctx.send(f"❌ Cog `{cog}` no encontrado")
        except Exception as e:
            await ctx.send(f"❌ Error cargando `{cog}`:\n```{str(e)[:500]}```")
            traceback.print_exc()
    
    @commands.command(name='unload')
    @commands.is_owner()
    async def unload(self, ctx, cog: str):
        """
        Descarga un cog
        
        Uso: !unload trading_cog
        Requiere: Ser owner del bot
        """
        if not cog.startswith('cogs.'):
            cog = f'cogs.{cog}'
        
        # No permitir descargar admin_cog
        if cog == 'cogs.admin_cog':
            await ctx.send("❌ No puedes descargar el cog admin (te quedarías sin comandos de gestión)")
            return
        
        try:
            await self.bot.unload_extension(cog)
            await ctx.send(f"✅ Cog `{cog}` descargado exitosamente")
        except commands.ExtensionNotLoaded:
            await ctx.send(f"❌ Cog `{cog}` no está cargado")
        except Exception as e:
            await ctx.send(f"❌ Error descargando `{cog}`:\n```{str(e)[:500]}```")
            traceback.print_exc()
    
    @commands.command(name='cogs')
    async def cogs_list(self, ctx):
        """Lista todos los cogs cargados"""
        cogs = [cog for cog in self.bot.cogs.keys()]
        
        if not cogs:
            await ctx.send("❌ No hay cogs cargados")
            return
        
        embed = discord.Embed(
            title="📦 Cogs Cargados",
            color=discord.Color.blue()
        )
        
        cogs_text = "\n".join([f"✅ {cog}" for cog in sorted(cogs)])
        embed.add_field(name=f"Total: {len(cogs)}", value=cogs_text, inline=False)
        
        await ctx.send(embed=embed)
    
    @commands.command(name='shutdown')
    @commands.is_owner()
    async def shutdown(self, ctx):
        """
        Apaga el bot
        
        Requiere: Ser owner del bot
        """
        await ctx.send("👋 Apagando bot...")
        print("\n🛑 Bot apagado por comando de administrador")
        await self.bot.close()
    
    @commands.command(name='ping')
    async def ping(self, ctx):
        """Verifica la latencia del bot"""
        latency = round(self.bot.latency * 1000, 2)
        
        if latency < 100:
            emoji = "🟢"
            color = discord.Color.green()
        elif latency < 200:
            emoji = "🟡"
            color = discord.Color.gold()
        else:
            emoji = "🔴"
            color = discord.Color.red()
        
        embed = discord.Embed(
            title=f"{emoji} Pong!",
            description=f"Latencia: **{latency}ms**",
            color=color
        )
        
        await ctx.send(embed=embed)
    
    @reload.error
    @load.error
    @unload.error
    @shutdown.error
    async def owner_command_error(self, ctx, error):
        """Manejo de errores para comandos de owner"""
        if isinstance(error, commands.NotOwner):
            await ctx.send("❌ Este comando solo puede ser usado por el owner del bot")
        else:
            await ctx.send(f"❌ Error: {str(error)}")


async def setup(bot):
    await bot.add_cog(AdminCog(bot))