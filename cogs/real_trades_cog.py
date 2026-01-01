# cogs/real_trades_cog.py
"""
Cog de Trades Reales - Registro de operaciones manuales
Comandos: !real, !realstats, !compare
"""
import discord
from discord.ext import commands
import asyncio
from datetime import datetime

from .shared_state import get_shared_state


class RealTradesCog(commands.Cog, name="Real Trades"):
    """Comandos para registrar y analizar trades reales"""
    
    def __init__(self, bot):
        self.bot = bot
        self.state = get_shared_state()
    
    @commands.command(name='real')
    async def real(self, ctx):
        """
        Registra un trade real (manual) con proceso interactivo
        
        Uso: !real
        """
        await ctx.send("📝 **Registro de Trade Real**\n"
                      "Responde las siguientes preguntas (tienes 60s por pregunta)")
        
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
        
        try:
            # 1. Dirección
            await ctx.send("**1️⃣ Dirección del trade:**\n`LONG` o `SHORT`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            direction = msg.content.upper()
            
            if direction not in ['LONG', 'SHORT']:
                await ctx.send("❌ Dirección inválida. Debe ser LONG o SHORT")
                return
            
            # 2. Timestamp Entry
            await ctx.send("**2️⃣ Timestamp de ENTRADA:**\n"
                          "Formato: `YYYY-MM-DD HH:MM` o `YYYY-MM-DD HH:MM:SS`\n"
                          "Ejemplo: `2025-12-30 10:30`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            timestamp_entry = msg.content
            
            # 3. Timestamp Exit
            await ctx.send("**3️⃣ Timestamp de SALIDA:**\n"
                          "Formato: `YYYY-MM-DD HH:MM` o `YYYY-MM-DD HH:MM:SS`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            timestamp_exit = msg.content
            
            # 4. Entry Price
            await ctx.send("**4️⃣ Precio de ENTRADA:**\n"
                          "Ejemplo: `95000` o `95000.50`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            entry_price = float(msg.content.replace(',', ''))
            
            # 5. Exit Price
            await ctx.send("**5️⃣ Precio de SALIDA:**\n"
                          "Ejemplo: `96500` o `96500.75`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            exit_price = float(msg.content.replace(',', ''))
            
            # 6. Capital Invested
            await ctx.send("**6️⃣ Capital INVERTIDO (USD):**\n"
                          "Ejemplo: `100` o `250.50`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            capital_invested = float(msg.content.replace(',', ''))
            
            # 7. Capital Received
            await ctx.send("**7️⃣ Capital RECIBIDO (USD):**\n"
                          "Ejemplo: `105.50` o `95.20`")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            capital_received = float(msg.content.replace(',', ''))
            
            # 8. Notes (opcional)
            await ctx.send("**8️⃣ Notas adicionales (opcional):**\n"
                          "Escribe `skip` para omitir")
            msg = await self.bot.wait_for('message', timeout=60.0, check=check)
            notes = msg.content if msg.content.lower() != 'skip' else ""
            
            # Registrar trade
            async with self.state.data_lock:
                trade = self.state.real_trades.add_trade(
                    timestamp_entry=timestamp_entry,
                    timestamp_exit=timestamp_exit,
                    direction=direction,
                    entry_price=entry_price,
                    exit_price=exit_price,
                    capital_invested=capital_invested,
                    capital_received=capital_received,
                    notes=notes
                )
            
            # Embed de confirmación
            color = discord.Color.green() if trade['pnl_absolute'] > 0 else discord.Color.red()
            emoji = "✅" if trade['pnl_absolute'] > 0 else "❌"
            
            embed = discord.Embed(
                title=f"{emoji} Trade Real Registrado - {direction}",
                description=f"ID: **{trade['trade_id']}**",
                color=color,
                timestamp=datetime.now()
            )
            
            embed.add_field(name="Entry", value=f"${entry_price:,.2f}", inline=True)
            embed.add_field(name="Exit", value=f"${exit_price:,.2f}", inline=True)
            embed.add_field(name="Duración", value=f"{trade['duration_minutes']:.0f} min", inline=True)
            
            embed.add_field(name="Capital Inv.", value=f"${capital_invested:.2f}", inline=True)
            embed.add_field(name="Capital Rec.", value=f"${capital_received:.2f}", inline=True)
            embed.add_field(name="Fees", value=f"${trade['fees_total']:.2f}", inline=True)
            
            embed.add_field(name="PnL USD", value=f"${trade['pnl_absolute']:+.2f}", inline=True)
            embed.add_field(name="PnL %", value=f"{trade['pnl_pct']:+.2f}%", inline=True)
            embed.add_field(name="R:R", value=f"1:{trade['risk_reward_ratio']:.2f}", inline=True)
            
            if notes:
                embed.add_field(name="Notas", value=notes, inline=False)
            
            await ctx.send(embed=embed)
            
            # Stats actualizados
            stats = self.state.real_trades.get_stats()
            await ctx.send(f"📊 **Stats actualizados:**\n"
                          f"Total trades: {stats['total_trades']}\n"
                          f"Win rate: {stats['win_rate']:.1f}%\n"
                          f"PnL total: {stats['total_pnl_pct']:+.2f}%")
        
        except asyncio.TimeoutError:
            await ctx.send("⏱️ Tiempo agotado. Usa `!real` para intentar de nuevo")
        except Exception as e:
            await ctx.send(f"❌ Error: {str(e)}")
            import traceback
            print(traceback.format_exc())
    
    @commands.command(name='realstats')
    async def realstats(self, ctx):
        """Muestra estadísticas de trades reales"""
        async with self.state.data_lock:
            stats = self.state.real_trades.get_stats()
        
        if stats['total_trades'] == 0:
            await ctx.send("📊 No hay trades reales registrados.\nUsa `!real` para registrar tu primer trade")
            return
        
        embed = discord.Embed(
            title="📊 Estadísticas de Trades Reales",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )
        
        # General
        embed.add_field(name="Total Trades", value=str(stats['total_trades']), inline=True)
        embed.add_field(name="Wins", value=f"{stats['wins']} ✅", inline=True)
        embed.add_field(name="Losses", value=f"{stats['losses']} ❌", inline=True)
        
        # Win Rate
        wr_emoji = "🟢" if stats['win_rate'] >= 50 else "🔴"
        embed.add_field(name=f"{wr_emoji} Win Rate", value=f"{stats['win_rate']:.1f}%", inline=True)
        
        # PnL
        pnl_emoji = "📈" if stats['total_pnl_pct'] > 0 else "📉"
        embed.add_field(name=f"{pnl_emoji} PnL Total %", value=f"{stats['total_pnl_pct']:+.2f}%", inline=True)
        embed.add_field(name="PnL Total USD", value=f"${stats['total_pnl_usd']:+.2f}", inline=True)
        
        # Promedios
        embed.add_field(name="Avg PnL", value=f"{stats['avg_pnl_pct']:+.2f}%", inline=True)
        embed.add_field(name="Avg Win", value=f"{stats['avg_win_pct']:+.2f}%", inline=True)
        embed.add_field(name="Avg Loss", value=f"{stats['avg_loss_pct']:+.2f}%", inline=True)
        
        # Extremos
        embed.add_field(name="Mejor Trade", value=f"{stats['largest_win_pct']:+.2f}%", inline=True)
        embed.add_field(name="Peor Trade", value=f"{stats['largest_loss_pct']:+.2f}%", inline=True)
        embed.add_field(name="Profit Factor", value=f"{stats['profit_factor']:.2f}", inline=True)
        
        # Por dirección
        embed.add_field(name="LONG Trades", value=str(stats['long_trades']), inline=True)
        embed.add_field(name="LONG WR", value=f"{stats['long_win_rate']:.1f}%", inline=True)
        embed.add_field(name="SHORT Trades", value=str(stats['short_trades']), inline=True)
        embed.add_field(name="SHORT WR", value=f"{stats['short_win_rate']:.1f}%", inline=True)
        
        # Otros
        embed.add_field(name="Duración Prom.", value=f"{stats['avg_duration_minutes']:.0f} min", inline=True)
        embed.add_field(name="Fees Totales", value=f"${stats['total_fees']:.2f}", inline=True)
        
        await ctx.send(embed=embed)
    
    @commands.command(name='compare')
    async def compare(self, ctx):
        """Compara resultados del bot vs trades reales"""
        async with self.state.data_lock:
            bot_stats = self.state.state_manager.get_stats()
            comparison = self.state.real_trades.compare_with_bot(bot_stats)
        
        embed = discord.Embed(
            title="🤖 vs 🎯 Bot vs Trades Reales",
            description=comparison['message'],
            color=discord.Color.purple(),
            timestamp=datetime.now()
        )
        
        # Bot
        embed.add_field(
            name="🤖 BOT",
            value=f"Trades: {comparison['bot']['trades']}\n"
                  f"Win Rate: {comparison['bot']['win_rate']:.1f}%\n"
                  f"PnL Total: {comparison['bot']['total_pnl_pct']:+.2f}%\n"
                  f"Avg PnL: {comparison['bot']['avg_pnl_pct']:+.2f}%",
            inline=True
        )
        
        # Real
        embed.add_field(
            name="🎯 REAL",
            value=f"Trades: {comparison['real']['trades']}\n"
                  f"Win Rate: {comparison['real']['win_rate']:.1f}%\n"
                  f"PnL Total: {comparison['real']['total_pnl_pct']:+.2f}%\n"
                  f"Avg PnL: {comparison['real']['avg_pnl_pct']:+.2f}%",
            inline=True
        )
        
        # Diferencia
        embed.add_field(
            name="📊 DIFERENCIA",
            value=f"Trades: {comparison['difference']['trades']:+d}\n"
                  f"Win Rate: {comparison['difference']['win_rate']:+.1f}%\n"
                  f"PnL Total: {comparison['difference']['total_pnl_pct']:+.2f}%",
            inline=True
        )
        
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(RealTradesCog(bot))