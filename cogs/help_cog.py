# cogs/help_cog.py
"""
Cog de Ayuda - Comandos para ver todos los comandos disponibles
Comandos: !commands, !help
"""
import discord
from discord.ext import commands
from typing import Optional


class HelpCog(commands.Cog, name="Help"):
    """Comandos de ayuda y listado de comandos"""
    
    def __init__(self, bot):
        self.bot = bot
        self._original_help_command = bot.help_command
        bot.help_command = CustomHelpCommand()
        bot.help_command.cog = self
    
    @commands.command(name='commands')
    async def list_commands(self, ctx, category: Optional[str] = None):
        """
        Lista todos los comandos disponibles o los de una categoría específica
        
        Uso:
            !commands          → Todos los comandos
            !commands trading  → Solo comandos de trading
            !commands ml       → Solo comandos de ML
        """
        # Organizar comandos por categoría
        commands_by_cog = {}
        
        for command in self.bot.commands:
            if command.hidden:
                continue
                
            cog_name = command.cog_name if command.cog else "Sin categoría"
            
            if cog_name not in commands_by_cog:
                commands_by_cog[cog_name] = []
            
            commands_by_cog[cog_name].append(command)
        
        # Si se especifica categoría, filtrar
        if category:
            category = category.lower()
            matching_cogs = [cog for cog in commands_by_cog.keys() 
                           if cog and category in cog.lower()]
            
            if not matching_cogs:
                await ctx.send(f"❌ No se encontró la categoría '{category}'")
                return
            
            embeds = []
            for cog_name in matching_cogs:
                embed = self._create_category_embed(cog_name, commands_by_cog[cog_name])
                embeds.append(embed)
            
            # Enviar embeds
            for embed in embeds:
                await ctx.send(embed=embed)
            
            if len(embeds) > 1:
                await ctx.send(f"✅ Mostrando {len(embeds)} categorías que coinciden con '{category}'")
        
        else:
            # Mostrar todas las categorías
            embed = discord.Embed(
                title="📚 Comandos Disponibles",
                description="Usa `!commands <categoría>` para ver comandos específicos\n"
                          "Usa `!help <comando>` para ayuda detallada",
                color=discord.Color.blue()
            )
            
            for cog_name, cog_commands in sorted(commands_by_cog.items()):
                if cog_name and cog_commands:
                    command_count = len(cog_commands)
                    embed.add_field(
                        name=f"📁 {cog_name} ({command_count})",
                        value=f"`!commands {cog_name.lower()}`",
                        inline=True
                    )
            
            # Agregar comandos misceláneos
            total_commands = sum(len(cmds) for cmds in commands_by_cog.values())
            embed.set_footer(text=f"Total: {total_commands} comandos disponibles")
            
            await ctx.send(embed=embed)
    
    def _create_category_embed(self, cog_name: str, commands_list):
        """Crea un embed para una categoría específica"""
        embed = discord.Embed(
            title=f"📁 {cog_name} - Comandos",
            color=discord.Color.green()
        )
        
        commands_list = sorted(commands_list, key=lambda x: x.name)
        
        for command in commands_list:
            # Obtener descripción
            description = command.help or command.brief or "Sin descripción"
            if len(description) > 100:
                description = description[:100] + "..."
            
            # Obtener uso
            signature = command.signature if command.signature else ""
            usage = f"`!{command.name} {signature}`"
            
            embed.add_field(
                name=f"`!{command.name}`",
                value=f"{description}\n{usage}",
                inline=False
            )
        
        embed.set_footer(text=f"{len(commands_list)} comandos en esta categoría")
        
        return embed
    
    @commands.command(name='quickhelp')
    async def quick_help(self, ctx):
        """Muestra ayuda rápida de los comandos más importantes"""
        embed = discord.Embed(
            title="⚡ Ayuda Rápida - Comandos Principales",
            description="Aquí los comandos más usados:",
            color=discord.Color.gold()
        )
        
        # Comandos esenciales
        essential_commands = [
            ("`!start`", "Inicia el monitoreo automático", "📈"),
            ("`!stop`", "Detiene el monitoreo", "⏸️"),
            ("`!status`", "Muestra estado actual del bot", "📊"),
            ("`!predict`", "Predicción ML de una vela", "🔮"),
            ("`!stats`", "Estadísticas de trading", "📈"),
            ("`!history`", "Historial de trades", "📜"),
            ("`!real`", "Registra un trade real", "🎯"),
            ("`!realstats`", "Stats de trades reales", "📊"),
        ]
        
        for cmd, desc, emoji in essential_commands:
            embed.add_field(name=f"{emoji} {cmd}", value=desc, inline=False)
        
        # Comandos de gestión
        management_commands = [
            ("`!reload <cog>`", "Recarga un cog (hot-reload)", "🔄"),
            ("`!cogs`", "Lista cogs cargados", "📦"),
            ("`!storage`", "Estadísticas de almacenamiento", "💾"),
            ("`!archive`", "Archiva datos antiguos", "📦"),
            ("`!commands`", "Todos los comandos", "📚"),
            ("`!ping`", "Verifica latencia", "🏓"),
        ]
        
        embed.add_field(name="\n🛠️ Comandos de Gestión", value="", inline=False)
        for cmd, desc, emoji in management_commands:
            embed.add_field(name=f"{emoji} {cmd}", value=desc, inline=True)
        
        embed.set_footer(text="Usa !commands para ver todos los comandos")
        await ctx.send(embed=embed)


class CustomHelpCommand(commands.HelpCommand):
    """Comando de ayuda personalizado"""
    
    async def send_bot_help(self, mapping):
        """Muestra ayuda general del bot"""
        embed = discord.Embed(
            title="🤖 Bot de Trading - Ayuda",
            description="Bot de trading automatizado con ML\n"
                       "Usa los siguientes comandos:",
            color=discord.Color.blue()
        )
        
        for cog, commands in mapping.items():
            if cog and commands:
                cog_name = cog.qualified_name
                command_list = [f"`!{cmd.name}`" for cmd in commands if not cmd.hidden]
                
                if command_list:
                    embed.add_field(
                        name=f"📁 {cog_name}",
                        value=", ".join(sorted(command_list)),
                        inline=False
                    )
        
        embed.add_field(
            name="🔍 Más ayuda",
            value="• `!commands` - Todos los comandos\n"
                  "• `!commands <categoría>` - Comandos por categoría\n"
                  "• `!help <comando>` - Ayuda específica\n"
                  "• `!quickhelp` - Ayuda rápida",
            inline=False
        )
        
        channel = self.get_destination()
        await channel.send(embed=embed)
    
    async def send_command_help(self, command):
        """Muestra ayuda específica de un comando"""
        embed = discord.Embed(
            title=f"`!{command.name}`",
            color=discord.Color.green()
        )
        
        # Descripción
        if command.help:
            embed.description = command.help
        
        # Uso
        signature = command.signature if command.signature else ""
        embed.add_field(name="📝 Uso", value=f"`!{command.name} {signature}`", inline=False)
        
        # Categoría
        if command.cog:
            embed.add_field(name="📁 Categoría", value=command.cog.qualified_name, inline=True)
        
        # Cooldown
        if command._buckets and command._buckets._cooldown:
            cooldown = command._buckets._cooldown.per
            embed.add_field(name="⏱️ Cooldown", value=f"{cooldown}s", inline=True)
        
        # Alias
        if command.aliases:
            aliases = [f"`!{alias}`" for alias in command.aliases]
            embed.add_field(name="🔤 Alias", value=", ".join(aliases), inline=False)
        
        channel = self.get_destination()
        await channel.send(embed=embed)


async def setup(bot):
    await bot.add_cog(HelpCog(bot))