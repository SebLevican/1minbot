# discord_bot.py - Modificaciones finales
# discord_bot.py - MAIN DEL BOT (MODULAR)
"""
Bot de Trading - Main Entry Point
Carga todos los cogs y maneja el ciclo de vida del bot
"""
import discord
from discord.ext import commands
import asyncio
import traceback
import config


class TradingBot(commands.Bot):
    """Bot principal con gestión de cogs y background tasks"""
    
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        
        super().__init__(
            command_prefix='!',
            intents=intents,
            help_command=commands.DefaultHelpCommand()
        )
        
        # Para acceso desde tasks
        self.shared_state = None
    
    async def setup_hook(self):
        """Se ejecuta antes de conectar el bot"""
        print("🔧 Cargando cogs...")
        
        # ⭐ INICIALIZAR ESTADO COMPARTIDO PRIMERO
        from cogs.shared_state import get_shared_state
        self.shared_state = get_shared_state()
        
        # Lista de cogs a cargar
        cogs_to_load = [
            'cogs.trading_cog',
            'cogs.stats_cog',
            'cogs.ml_cog',
            'cogs.real_trades_cog',
            'cogs.data_cog',
            'cogs.admin_cog',
            'cogs.help_cog',
        ]
        
        for cog in cogs_to_load:
            try:
                await self.load_extension(cog)
                print(f"  ✅ {cog}")
            except Exception as e:
                print(f"  ❌ {cog}: {e}")
                traceback.print_exc()
        
        print("✅ Cogs cargados")
        
        # ⭐ INICIAR BACKGROUND TASKS
        await self.shared_state.start_background_tasks()
        print("✅ Background tasks iniciados")
    
    async def on_ready(self):
        """Se ejecuta cuando el bot está conectado"""
        print(f'\n{"="*60}')
        print(f'✅ Bot conectado como {self.user}')
        print(f'ID: {self.user.id}')
        print(f'Servidores: {len(self.guilds)}')
        print(f'{"="*60}\n')
        
        # Enviar mensaje de inicio si hay canal configurado
        if config.DISCORD_CHANNEL_ID and config.DISCORD_CHANNEL_ID != 0:
            channel = self.get_channel(config.DISCORD_CHANNEL_ID)
            if channel:
                embed = discord.Embed(
                    title="🤖 Bot de Trading Reiniciado",
                    description="Todos los sistemas operacionales\n"
                               "✅ Background tasks activos\n"
                               "✅ Sistema no bloqueante",
                    color=discord.Color.green()
                )
                embed.add_field(name="Comandos", value="Usa `!help` para ver comandos disponibles")
                embed.add_field(name="Estado", value="🚀 Listo para procesamiento paralelo")
                await channel.send(embed=embed)
    
    async def on_command_error(self, ctx, error):
        """Manejo global de errores"""
        if isinstance(error, commands.CommandNotFound):
            await ctx.send(f"❌ Comando no encontrado. Usa `!help`")
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"❌ Falta un argumento. Usa `!help {ctx.command}`")
        elif isinstance(error, commands.CommandOnCooldown):
            await ctx.send(f"⏱️ Espera {error.retry_after:.1f}s antes de usar este comando")
        elif isinstance(error, asyncio.TimeoutError):
            await ctx.send(f"⏱️ El comando tardó demasiado. Intenta nuevamente.")
        else:
            # Error no manejado
            print(f"❌ Error en comando {ctx.command}:")
            traceback.print_exception(type(error), error, error.__traceback__)
            
            error_msg = f"❌ Error ejecutando comando:\n```{str(error)[:200]}```"
            await ctx.send(error_msg)
    
    async def close(self):
        """Cierra el bot limpiamente"""
        print("\n🛑 Cerrando bot limpiamente...")
        
        # ⭐ DETENER BACKGROUND TASKS PRIMERO
        if self.shared_state:
            print("⏹️ Deteniendo background tasks...")
            await self.shared_state.stop_background_tasks()
        
        # Luego cerrar conexión de Discord
        await super().close()
        print("✅ Bot cerrado correctamente")


async def main():
    """Función principal"""
    # Verificar configuración
    if not config.DISCORD_TOKEN:
        print("❌ Error: DISCORD_TOKEN no configurado")
        print("Configura tu archivo .env con:")
        print("DISCORD_TOKEN=tu_token_aqui")
        return
    
    # Crear y ejecutar bot
    bot = TradingBot()
    
    try:
        await bot.start(config.DISCORD_TOKEN)
    except discord.LoginFailure:
        print("❌ Token de Discord inválido")
    except KeyboardInterrupt:
        print("\n⏹️ Bot detenido por el usuario")
    except Exception as e:
        print(f"❌ Error fatal: {e}")
        traceback.print_exc()
    finally:
        # El close() ya se llama automáticamente, pero por si acaso
        if not bot.is_closed():
            await bot.close()


if __name__ == "__main__":
    asyncio.run(main())