# cogs/stats_cog.py
"""
Cog de Estadísticas - Comandos de análisis y reportes
Comandos: !stats, !history
"""
import discord
from discord.ext import commands
from datetime import datetime

from .shared_state import get_shared_state


class StatsCog(commands.Cog, name="Stats"):
    """Comandos de estadísticas y análisis"""
    
    def __init__(self, bot):
        self.bot = bot
        self.state = get_shared_state()
    
    @commands.command(name='stats')
    async def stats(self, ctx):
        """Muestra estadísticas detalladas del bot"""
        stats = self.state.state_manager.get_stats()
        history = self.state.state_manager.get_trade_history(limit=10)
        
        embed = discord.Embed(
            title="📈 Estadísticas de Trading",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )
        
        embed.add_field(name="Total Trades", value=str(stats['total_trades']), inline=True)
        embed.add_field(name="Wins", value=str(stats['wins']), inline=True)
        embed.add_field(name="Losses", value=str(stats['losses']), inline=True)
        embed.add_field(name="Win Rate", value=f"{stats['win_rate']:.1f}%", inline=True)
        embed.add_field(name="Avg PnL", value=f"{stats['avg_pnl']:+.2f}%", inline=True)
        embed.add_field(name="Total PnL", value=f"{stats['total_pnl']:+.2f}%", inline=True)
        
        # Últimos trades
        if history:
            recent_text = ""
            for trade in history[-5:]:
                direction = "L" if trade['direction'] == 1 else "S"
                pnl = trade.get('pnl_pct', 0) * 100
                emoji = "✅" if pnl > 0 else "❌"
                recent_text += f"{emoji} {direction} {pnl:+.2f}% ({trade.get('exit_reason', 'unknown')})\n"
            
            embed.add_field(name="Últimos 5 Trades", value=recent_text, inline=False)
        
        await ctx.send(embed=embed)
    
    @commands.command(name='history')
    async def history(self, ctx, limit: int = 10):
        """
        Muestra el historial de trades
        
        Uso:
            !history      → Últimos 10 trades
            !history 20   → Últimos 20 trades
        """
        history = self.state.state_manager.get_trade_history(limit=limit)
        
        if not history:
            await ctx.send("📊 No hay historial de trades")
            return
        
        embed = discord.Embed(
            title=f"📜 Historial (últimos {len(history)} trades)",
            color=discord.Color.blue()
        )
        
        for i, trade in enumerate(reversed(history), 1):
            direction = "LONG" if trade['direction'] == 1 else "SHORT"
            pnl = trade.get('pnl_pct', 0) * 100
            emoji = "✅" if pnl > 0 else ("❌" if pnl < 0 else "⚪")
            
            trade_text = f"{emoji} **{direction}**\n"
            trade_text += f"Entry: ${trade['entry_price']:.2f} → Exit: ${trade.get('exit_price', 0):.2f}\n"
            trade_text += f"PnL: {pnl:+.2f}% | {trade.get('exit_reason', 'unknown')}"
            
            embed.add_field(name=f"Trade #{i}", value=trade_text, inline=False)
        
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(StatsCog(bot))