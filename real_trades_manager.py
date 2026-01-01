# real_trades_manager.py
"""
Sistema de registro y análisis de trades reales (operados manualmente)
"""
import pandas as pd
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional


class RealTradesManager:
    """Gestiona el registro de trades reales (manuales)"""
    
    def __init__(self, trades_file: str = "data/real_trades.csv"):
        self.trades_file = Path(trades_file)
        self.trades_file.parent.mkdir(exist_ok=True)
        
        # Crear archivo si no existe
        if not self.trades_file.exists():
            self._create_empty_file()
    
    def _create_empty_file(self):
        """Crea archivo CSV vacío con columnas"""
        df = pd.DataFrame(columns=[
            'trade_id',
            'timestamp_entry',
            'timestamp_exit',
            'direction',  # 'LONG' o 'SHORT'
            'entry_price',
            'exit_price',
            'capital_invested',
            'capital_received',
            'pnl_absolute',
            'pnl_pct',
            'fees_total',
            'risk_reward_ratio',
            'duration_minutes',
            'notes'
        ])
        df.to_csv(self.trades_file, index=False)
        print(f"✅ Archivo de trades reales creado: {self.trades_file}")
    
    def add_trade(
        self,
        timestamp_entry: str,
        timestamp_exit: str,
        direction: str,
        entry_price: float,
        exit_price: float,
        capital_invested: float,
        capital_received: float,
        notes: str = ""
    ) -> Dict:
        """
        Registra un nuevo trade real
        
        Args:
            timestamp_entry: Timestamp de entrada (formato: 'YYYY-MM-DD HH:MM:SS')
            timestamp_exit: Timestamp de salida
            direction: 'LONG' o 'SHORT'
            entry_price: Precio de entrada
            exit_price: Precio de salida
            capital_invested: Capital invertido (USD)
            capital_received: Capital recibido (USD)
            notes: Notas adicionales
        
        Returns:
            Dict con el trade procesado y sus métricas
        """
        # Parsear timestamps
        ts_entry = pd.to_datetime(timestamp_entry)
        ts_exit = pd.to_datetime(timestamp_exit)
        
        # Validar dirección
        direction = direction.upper()
        if direction not in ['LONG', 'SHORT']:
            raise ValueError("Direction debe ser 'LONG' o 'SHORT'")
        
        # Calcular métricas
        pnl_absolute = capital_received - capital_invested
        pnl_pct = (pnl_absolute / capital_invested) * 100
        
        # Calcular fees (estimado como diferencia entre PnL esperado y real)
        if direction == 'LONG':
            expected_pnl = ((exit_price - entry_price) / entry_price) * capital_invested
        else:  # SHORT
            expected_pnl = ((entry_price - exit_price) / entry_price) * capital_invested
        
        fees_total = expected_pnl - pnl_absolute
        
        # Risk/Reward (simplificado - asume SL en 2% y TP en 4%)
        # Esto es estimado, idealmente deberías ingresar SL y TP reales
        risk_pct = abs(pnl_pct) if pnl_absolute < 0 else 2.0
        reward_pct = pnl_pct if pnl_absolute > 0 else 4.0
        risk_reward_ratio = reward_pct / risk_pct if risk_pct > 0 else 0
        
        # Duración
        duration_minutes = (ts_exit - ts_entry).total_seconds() / 60
        
        # Crear trade
        trade = {
            'trade_id': self._generate_trade_id(),
            'timestamp_entry': ts_entry,
            'timestamp_exit': ts_exit,
            'direction': direction,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'capital_invested': capital_invested,
            'capital_received': capital_received,
            'pnl_absolute': pnl_absolute,
            'pnl_pct': pnl_pct,
            'fees_total': fees_total,
            'risk_reward_ratio': risk_reward_ratio,
            'duration_minutes': duration_minutes,
            'notes': notes
        }
        
        # Agregar al CSV
        df = pd.read_csv(self.trades_file)
        df = pd.concat([df, pd.DataFrame([trade])], ignore_index=True)
        df.to_csv(self.trades_file, index=False)
        
        print(f"✅ Trade #{trade['trade_id']} registrado exitosamente")
        
        return trade
    
    def _generate_trade_id(self) -> str:
        """Genera ID único para el trade"""
        df = pd.read_csv(self.trades_file)
        
        if len(df) == 0:
            return "RT001"
        
        last_id = df['trade_id'].iloc[-1]
        number = int(last_id[2:]) + 1
        return f"RT{number:03d}"
    
    def get_all_trades(self) -> pd.DataFrame:
        """Retorna todos los trades registrados"""
        df = pd.read_csv(self.trades_file)
        if len(df) > 0:
            df['timestamp_entry'] = pd.to_datetime(df['timestamp_entry'])
            df['timestamp_exit'] = pd.to_datetime(df['timestamp_exit'])
        return df
    
    def get_stats(self) -> Dict:
        """Calcula estadísticas de los trades reales"""
        df = self.get_all_trades()
        
        if len(df) == 0:
            return {
                'total_trades': 0,
                'wins': 0,
                'losses': 0,
                'win_rate': 0.0,
                'total_pnl_pct': 0.0,
                'total_pnl_usd': 0.0,
                'avg_pnl_pct': 0.0,
                'avg_win_pct': 0.0,
                'avg_loss_pct': 0.0,
                'largest_win_pct': 0.0,
                'largest_loss_pct': 0.0,
                'avg_duration_minutes': 0.0,
                'total_fees': 0.0,
                'profit_factor': 0.0,
                'long_trades': 0,
                'short_trades': 0,
                'long_win_rate': 0.0,
                'short_win_rate': 0.0
            }
        
        wins = df[df['pnl_pct'] > 0]
        losses = df[df['pnl_pct'] <= 0]
        
        longs = df[df['direction'] == 'LONG']
        shorts = df[df['direction'] == 'SHORT']
        
        # Profit factor
        total_wins = wins['pnl_absolute'].sum() if len(wins) > 0 else 0
        total_losses = abs(losses['pnl_absolute'].sum()) if len(losses) > 0 else 0
        profit_factor = total_wins / total_losses if total_losses > 0 else 0
        
        stats = {
            'total_trades': len(df),
            'wins': len(wins),
            'losses': len(losses),
            'win_rate': (len(wins) / len(df)) * 100,
            'total_pnl_pct': df['pnl_pct'].sum(),
            'total_pnl_usd': df['pnl_absolute'].sum(),
            'avg_pnl_pct': df['pnl_pct'].mean(),
            'avg_win_pct': wins['pnl_pct'].mean() if len(wins) > 0 else 0,
            'avg_loss_pct': losses['pnl_pct'].mean() if len(losses) > 0 else 0,
            'largest_win_pct': df['pnl_pct'].max(),
            'largest_loss_pct': df['pnl_pct'].min(),
            'avg_duration_minutes': df['duration_minutes'].mean(),
            'total_fees': df['fees_total'].sum(),
            'profit_factor': profit_factor,
            'long_trades': len(longs),
            'short_trades': len(shorts),
            'long_win_rate': (len(longs[longs['pnl_pct'] > 0]) / len(longs) * 100) if len(longs) > 0 else 0,
            'short_win_rate': (len(shorts[shorts['pnl_pct'] > 0]) / len(shorts) * 100) if len(shorts) > 0 else 0
        }
        
        return stats
    
    def get_monthly_summary(self, year: int, month: int) -> Dict:
        """Resumen mensual de trades"""
        df = self.get_all_trades()
        
        if len(df) == 0:
            return {'trades': 0, 'pnl_usd': 0, 'pnl_pct': 0, 'win_rate': 0}
        
        df['year'] = df['timestamp_exit'].dt.year
        df['month'] = df['timestamp_exit'].dt.month
        
        df_month = df[(df['year'] == year) & (df['month'] == month)]
        
        if len(df_month) == 0:
            return {'trades': 0, 'pnl_usd': 0, 'pnl_pct': 0, 'win_rate': 0}
        
        wins = len(df_month[df_month['pnl_pct'] > 0])
        
        return {
            'trades': len(df_month),
            'wins': wins,
            'losses': len(df_month) - wins,
            'win_rate': (wins / len(df_month)) * 100,
            'pnl_usd': df_month['pnl_absolute'].sum(),
            'pnl_pct': df_month['pnl_pct'].sum(),
            'avg_pnl_pct': df_month['pnl_pct'].mean(),
            'fees': df_month['fees_total'].sum()
        }
    
    def compare_with_bot(self, bot_stats: Dict) -> Dict:
        """
        Compara resultados de trades reales vs bot
        
        Args:
            bot_stats: Dict con stats del bot (del state_manager)
        
        Returns:
            Dict con comparación
        """
        real_stats = self.get_stats()
        
        comparison = {
            'real': {
                'trades': real_stats['total_trades'],
                'win_rate': real_stats['win_rate'],
                'total_pnl_pct': real_stats['total_pnl_pct'],
                'avg_pnl_pct': real_stats['avg_pnl_pct'],
                'profit_factor': real_stats['profit_factor']
            },
            'bot': {
                'trades': bot_stats.get('total_trades', 0),
                'win_rate': bot_stats.get('win_rate', 0),
                'total_pnl_pct': bot_stats.get('total_pnl', 0),
                'avg_pnl_pct': bot_stats.get('avg_pnl', 0),
                'profit_factor': 0  # Calcular si tienes los datos
            },
            'difference': {
                'trades': real_stats['total_trades'] - bot_stats.get('total_trades', 0),
                'win_rate': real_stats['win_rate'] - bot_stats.get('win_rate', 0),
                'total_pnl_pct': real_stats['total_pnl_pct'] - bot_stats.get('total_pnl', 0),
            }
        }
        
        # Determinar quién va mejor
        if real_stats['total_pnl_pct'] > bot_stats.get('total_pnl', 0):
            comparison['winner'] = 'real'
            comparison['message'] = "🎯 Trades manuales superan al bot"
        elif real_stats['total_pnl_pct'] < bot_stats.get('total_pnl', 0):
            comparison['winner'] = 'bot'
            comparison['message'] = "🤖 Bot supera a trades manuales"
        else:
            comparison['winner'] = 'tie'
            comparison['message'] = "🤝 Rendimiento similar"
        
        return comparison


# =====================================================
# EJEMPLO DE USO
# =====================================================

if __name__ == "__main__":
    manager = RealTradesManager()
    
    # Registrar un trade de ejemplo
    trade = manager.add_trade(
        timestamp_entry="2025-12-30 10:00:00",
        timestamp_exit="2025-12-30 12:30:00",
        direction="LONG",
        entry_price=95000.0,
        exit_price=96500.0,
        capital_invested=100.0,
        capital_received=101.50,
        notes="Trade manual - señal de ruptura"
    )
    
    print(f"\n📊 Trade registrado:")
    print(f"   ID: {trade['trade_id']}")
    print(f"   PnL: {trade['pnl_pct']:.2f}% (${trade['pnl_absolute']:.2f})")
    print(f"   Duración: {trade['duration_minutes']:.0f} minutos")
    
    # Ver estadísticas
    stats = manager.get_stats()
    print(f"\n📈 ESTADÍSTICAS GENERALES:")
    print(f"   Total trades: {stats['total_trades']}")
    print(f"   Win rate: {stats['win_rate']:.1f}%")
    print(f"   PnL total: {stats['total_pnl_pct']:.2f}%")
    print(f"   Profit factor: {stats['profit_factor']:.2f}")