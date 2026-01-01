from datetime import datetime
from typing import List
import pandas as pd
import pickle
from logger import LogLevel

class BacktestReporter:
    """Genera reportes completos del backtesting"""
    
    def __init__(self, output_dir: str = "backtest_results"):
        self.output_dir = output_dir
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Crear directorio si no existe
        import os
        os.makedirs(output_dir, exist_ok=True)
    
    def calculate_compound_pnl(self, trades_df): 
        """Calcula P&L con capitalización compuesta"""
        if len(trades_df) == 0:
            return 0.0
        
        # Asegurar que pnl_pct está en porcentaje (no decimal)
        pnl_series = trades_df['pnl_pct']  # Ya en porcentaje
        
        cumulative = 1.0
        for pnl in pnl_series:
            cumulative *= (1 + pnl/100)
        
        return (cumulative - 1) * 100  # Devolver en porcentaje
    
    def calculate_drawdown_metrics(self, trades_df):
        """Calcula métricas de drawdown"""
        if len(trades_df) == 0:
            return {
                'max_drawdown_pct': 0.0,
                'avg_drawdown_pct': 0.0,
                'recovery_factor': 0.0,
                'calmar_ratio': 0.0
            }
        
        # Calcular equity curve
        pnl_series = trades_df['pnl_pct'] / 100  # Convertir a decimal
        cumulative_returns = (1 + pnl_series).cumprod()
        
        # Calcular running max
        running_max = cumulative_returns.expanding().max()
        
        # Calcular drawdown
        drawdown = (cumulative_returns - running_max) / running_max
        
        # Métricas
        max_drawdown = drawdown.min() * 100  # En porcentaje
        avg_drawdown = drawdown[drawdown < 0].mean() * 100 if any(drawdown < 0) else 0.0
        
        # Calcular profit total anualizado (aproximado)
        if len(trades_df) > 1:
            days = (trades_df['exit_timestamp'].max() - trades_df['entry_timestamp'].min()).days
            if days > 0:
                total_return = (cumulative_returns.iloc[-1] - 1) * 100
                annual_return = total_return * (365 / days)
                calmar_ratio = abs(annual_return / max_drawdown) if max_drawdown != 0 else 0
            else:
                calmar_ratio = 0.0
        else:
            calmar_ratio = 0.0
        
        # Recovery Factor
        total_profit = trades_df[trades_df['pnl_pct'] > 0]['pnl_pct'].sum()
        recovery_factor = abs(total_profit / max_drawdown) if max_drawdown != 0 else 0
        
        return {
            'max_drawdown_pct': max_drawdown,
            'avg_drawdown_pct': avg_drawdown,
            'recovery_factor': recovery_factor,
            'calmar_ratio': calmar_ratio
        }
    
    def generate_full_report(
        self,
        final_state,
        config: dict,
        trades_df: pd.DataFrame
    ):
        """Genera reporte completo y lo guarda en archivo"""
        
        report_file = f"{self.output_dir}/backtest_report_{self.timestamp}.txt"
        
        with open(report_file, 'w', encoding='utf-8') as f:
            # Escribir cada sección
            self._write_header(f, config)
            self._write_summary(f, final_state, trades_df)
            self._write_drawdown_analysis(f, trades_df)
            self._write_trade_categories(f, trades_df)
            self._write_ml_stats(f, final_state, config)
            self._write_trade_distribution(f, trades_df)
            self._write_monthly_performance(f, final_state, trades_df)
            self._write_detailed_trades(f, trades_df)
            self._write_footer(f)
        
        print(f"\n✅ Reporte completo guardado: {report_file}")
        
        # Generar también gráficos si quieres
        self._generate_equity_curve_plot(trades_df)
        
        return report_file
    
    def _write_header(self, f, config):
        """Escribe encabezado del reporte con sistema ML completo"""
        f.write("="*100 + "\n")
        f.write(" " * 30 + "REPORTE COMPLETO DE BACKTESTING BTC\n")
        f.write("="*100 + "\n\n")
        f.write(f"📅 Fecha del reporte: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"⏱️  Timestamp: {self.timestamp}\n\n")
        
        # Resumen rápido de configuración
        f.write("⚙️  CONFIGURACIÓN DEL SISTEMA:\n")
        f.write("-"*50 + "\n")
        
        f.write(f"🤖 ML Entry: {'✅ ACTIVADO' if config.get('use_ml') else '❌ DESACTIVADO'}\n")
        if config.get('use_ml'):
            f.write(f"   📊 Confianza mínima: {config.get('ml_confidence_threshold', 0)*100:.0f}%\n")
        
        f.write(f"🛡️  Protective Stop: {'✅ ACTIVADO'}\n")
        f.write(f"   📈 Trigger: 0.02% profit\n")
        f.write(f"   🛡️  Protective SL: 0.02%\n")
        
        f.write(f"🚀 Partial TP: {'✅ ACTIVADO'}\n")
        f.write(f"   💰 Take 50% profit\n")
        f.write(f"   🔄 Move SL to breakeven\n")
        
        if config.get('use_early_exit'):
            f.write(f"⏰ Early Exit: {'✅ ACTIVADO'}\n")
            f.write(f"   ⏱️  Evaluación: Minuto 3\n")
        
        f.write(f"\n📊 Logging: {'✅ ACTIVADO' if config.get('log_to_file') else '❌ DESACTIVADO'}\n")
        
        f.write("\n" + "="*100 + "\n\n")
    
    def _write_summary(self, f, final_state, trades_df):
        """Escribe resumen general CORREGIDO"""
        f.write("📊 RESUMEN GENERAL DEL TRADING\n")
        f.write("-"*100 + "\n\n")
        
        if len(trades_df) == 0:
            f.write("⚠️  No se completaron trades en el período.\n")
            f.write("\n" + "="*100 + "\n\n")
            return
        
        # Estadísticas básicas
        total_trades = len(trades_df)
        
        # Categorizar trades
        profitable = trades_df[trades_df['pnl_pct'] > 0]
        breakeven = trades_df[(trades_df['pnl_pct'] >= -0.01) & (trades_df['pnl_pct'] <= 0.01)]
        losing = trades_df[trades_df['pnl_pct'] < -0.01]
        
        # Conteos
        profitable_count = len(profitable)
        breakeven_count = len(breakeven)
        losing_count = len(losing)
        
        # Porcentajes
        profitable_pct = profitable_count / total_trades * 100
        breakeven_pct = breakeven_count / total_trades * 100
        losing_pct = losing_count / total_trades * 100
        
        f.write(f"{'ESTADÍSTICAS BÁSICAS:':30}\n")
        f.write(f"{'-'*30}\n")
        f.write(f"Total trades ejecutados:    {total_trades:>10}\n")
        f.write(f"Trades con profit (>0%):    {profitable_count:>10} ({profitable_pct:>5.1f}%)\n")
        f.write(f"Trades breakeven (±0.01%):  {breakeven_count:>10} ({breakeven_pct:>5.1f}%)\n")
        f.write(f"Trades con pérdida (<-0.01%): {losing_count:>10} ({losing_pct:>5.1f}%)\n\n")
        
        # Métricas de rendimiento
        f.write(f"{'MÉTRICAS DE RENDIMIENTO:':30}\n")
        f.write(f"{'-'*30}\n")
        
        # P&L
        total_pnl_simple = trades_df['pnl_pct'].sum()
        total_pnl_compound = self.calculate_compound_pnl(trades_df)
        avg_pnl = trades_df['pnl_pct'].mean()
        median_pnl = trades_df['pnl_pct'].median()
        
        # Best/Worst
        best_trade = trades_df['pnl_pct'].max()
        worst_trade = trades_df['pnl_pct'].min()
        
        # Win/Loss
        avg_win = profitable['pnl_pct'].mean() if len(profitable) > 0 else 0
        avg_loss = losing['pnl_pct'].mean() if len(losing) > 0 else 0
        
        f.write(f"P&L Total (simple):         {total_pnl_simple:>+10.2f}%\n")
        f.write(f"P&L Total (compuesto):      {total_pnl_compound:>+10.2f}%\n")
        f.write(f"P&L Promedio por trade:     {avg_pnl:>+10.2f}%\n")
        f.write(f"P&L Mediano:                {median_pnl:>+10.2f}%\n")
        f.write(f"\n")
        f.write(f"Mejor trade:                {best_trade:>+10.2f}%\n")
        f.write(f"Peor trade:                 {worst_trade:>+10.2f}%\n")
        f.write(f"\n")
        f.write(f"Ganancia promedio:          {avg_win:>+10.2f}%\n")
        f.write(f"Pérdida promedio:           {avg_loss:>+10.2f}%\n")
        
        # Profit Factor y Expectancy
        total_gross_profit = profitable['pnl_pct'].sum()
        total_gross_loss = abs(losing['pnl_pct'].sum())
        
        profit_factor = total_gross_profit / total_gross_loss if total_gross_loss > 0 else float('inf')
        expectancy = (profitable_pct/100 * avg_win) + (losing_pct/100 * avg_loss)
        
        f.write(f"\n")
        f.write(f"Profit Factor:              {profit_factor:>10.2f}\n")
        f.write(f"Expectancy:                 {expectancy:>+10.2f}%\n")
        
        # Duración de trades
        avg_duration = trades_df['duration_minutes'].mean() if 'duration_minutes' in trades_df.columns else 0
        f.write(f"Duración promedio:          {avg_duration:>10.1f} minutos\n")
        
        f.write("\n" + "="*100 + "\n\n")
    
    def _write_drawdown_analysis(self, f, trades_df):
        """Escribe análisis de drawdown"""
        f.write("📉 ANÁLISIS DE DRAWDOWN\n")
        f.write("-"*100 + "\n\n")
        
        if len(trades_df) == 0:
            f.write("No hay datos para análisis de drawdown.\n")
            f.write("\n" + "="*100 + "\n\n")
            return
        
        drawdown_metrics = self.calculate_drawdown_metrics(trades_df)
        
        f.write(f"Máximo Drawdown:           {drawdown_metrics['max_drawdown_pct']:>10.2f}%\n")
        f.write(f"Drawdown promedio:         {drawdown_metrics['avg_drawdown_pct']:>10.2f}%\n")
        f.write(f"Recovery Factor:           {drawdown_metrics['recovery_factor']:>10.2f}\n")
        f.write(f"Calmar Ratio:              {drawdown_metrics['calmar_ratio']:>10.2f}\n")
        
        # Interpretación
        f.write(f"\n📋 INTERPRETACIÓN:\n")
        f.write(f"- Drawdown máximo < 10%: Excelente gestión de riesgo\n")
        f.write(f"- Drawdown máximo 10-20%: Aceptable\n")
        f.write(f"- Drawdown máximo > 20%: Alto riesgo\n")
        
        if drawdown_metrics['max_drawdown_pct'] > 20:
            f.write(f"⚠️  ALERTA: Drawdown máximo superior al 20%\n")
        elif drawdown_metrics['max_drawdown_pct'] > 10:
            f.write(f"📊 Drawdown en rango aceptable\n")
        else:
            f.write(f"✅ Excelente control de drawdown\n")
        
        f.write("\n" + "="*100 + "\n\n")
    
    def _write_trade_categories(self, f, trades_df):
        """Escribe análisis por categoría de trade"""
        f.write("🏷️  ANÁLISIS POR CATEGORÍA DE TRADE\n")
        f.write("-"*100 + "\n\n")
        
        if len(trades_df) == 0:
            f.write("No hay trades para categorizar.\n")
            f.write("\n" + "="*100 + "\n\n")
            return
        
        # Usar la columna categorizada si existe, sino usar la original
        if 'exit_reason_categorized' in trades_df.columns:
            category_col = 'exit_reason_categorized'
        else:
            category_col = 'exit_reason'
        
        categories = trades_df[category_col].value_counts()
        
        f.write(f"{'CATEGORÍA':25} {'CANTIDAD':>10} {'%':>8} {'P&L TOTAL':>12} {'P&L AVG':>10}\n")
        f.write("-"*65 + "\n")
        
        for category, count in categories.items():
            category_trades = trades_df[trades_df[category_col] == category]
            category_pnl_total = category_trades['pnl_pct'].sum()
            category_pnl_avg = category_trades['pnl_pct'].mean()
            category_pct = count / len(trades_df) * 100
            
            f.write(f"{category:25} {count:>10} {category_pct:>7.1f}% "
                   f"{category_pnl_total:>+11.2f}% {category_pnl_avg:>+9.2f}%\n")
        
        # Análisis de protective stops
        if 'protective_stop' in trades_df[category_col].values:
            protective_trades = trades_df[trades_df[category_col] == 'protective_stop']
            protective_count = len(protective_trades)
            
            f.write(f"\n🛡️  PROTECTIVE STOPS:\n")
            f.write(f"   Total: {protective_count} trades\n")
            f.write(f"   Profit promedio: {protective_trades['pnl_pct'].mean():.4f}%\n")
            f.write(f"   Efectividad: {(protective_trades['pnl_pct'] > 0).sum() / protective_count * 100:.1f}% positivos\n")
        
        f.write("\n" + "="*100 + "\n\n")
    
    def _write_ml_stats(self, f, final_state, config):
        """Escribe estadísticas del ML"""
        if not config.get('use_ml'):
            return
        
        f.write("🤖 ESTADÍSTICAS DEL MODELO ML\n")
        f.write("-"*100 + "\n\n")
        
        # Tu código existente aquí...
        # [Mantén tu código actual de _write_ml_stats]
    
    def _write_trade_distribution(self, f, trades_df):
        """Escribe distribución de trades"""
        if len(trades_df) == 0:
            return
        
        f.write("📈 DISTRIBUCIÓN DE TRADES\n")
        f.write("-"*100 + "\n\n")
        
        # Tu código existente aquí...
        # [Mantén tu código actual de _write_trade_distribution]
    
    def _write_monthly_performance(self, f, final_state, trades_df):
        """Escribe rendimiento mensual"""
        if len(trades_df) == 0:
            return
        
        f.write("📅 RENDIMIENTO MENSUAL\n")
        f.write("-"*100 + "\n\n")
        
        # Tu código existente aquí...
        # [Mantén tu código actual de _write_monthly_performance]
    
    def _write_detailed_trades(self, f, trades_df):
        """Escribe detalle de todos los trades"""
        if len(trades_df) == 0:
            return
        
        f.write("📋 DETALLE DE TODOS LOS TRADES\n")
        f.write("-"*100 + "\n\n")
        
        # Usar columna categorizada si existe
        if 'exit_reason_categorized' in trades_df.columns:
            reason_col = 'exit_reason_categorized'
        else:
            reason_col = 'exit_reason'
        
        f.write(f"{'#':>4} {'Entry':>8} {'Exit':>8} {'Dir':>5} {'Entry $':>10} "
               f"{'Exit $':>10} {'P&L%':>8} {'Cat':>15} {'Dur':>6}\n")
        f.write("-"*100 + "\n")
        
        for idx, trade in trades_df.iterrows():
            duration = trade['duration_minutes'] if 'duration_minutes' in trade else 0
            
            f.write(f"{idx+1:>4} "
                   f"{trade['entry_index']:>8} "
                   f"{trade['exit_index']:>8} "
                   f"{trade['direction']:>5} "
                   f"{trade['entry_price']:>10.2f} "
                   f"{trade['exit_price']:>10.2f} "
                   f"{trade['pnl_pct']:>+7.2f}% "
                   f"{trade[reason_col]:>15} "
                   f"{duration:>6}\n")
        
        f.write("\n" + "="*100 + "\n\n")
    
    def _write_footer(self, f):
        """Escribe pie del reporte"""
        f.write("="*100 + "\n")
        f.write(f"🔚 Reporte generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"📁 Timestamp: {self.timestamp}\n")
        f.write("="*100 + "\n")
    
    def _generate_equity_curve_plot(self, trades_df):
        """Genera gráfico de la curva de equity"""
        if len(trades_df) < 2:
            return
        
        try:
            import matplotlib.pyplot as plt
            import matplotlib
            
            # Calcular curva de equity
            cumulative = (1 + trades_df['pnl_pct']/100).cumprod()
            
            plt.figure(figsize=(12, 6))
            plt.plot(cumulative, linewidth=2)
            plt.title('Curva de Equity', fontsize=16, fontweight='bold')
            plt.xlabel('Número de Trade', fontsize=12)
            plt.ylabel('Capital Relativo', fontsize=12)
            plt.grid(True, alpha=0.3)
            
            # Añadir línea en 1.0 (break even)
            plt.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5)
            
            # Guardar gráfico
            plot_file = f"{self.output_dir}/equity_curve_{self.timestamp}.png"
            plt.tight_layout()
            plt.savefig(plot_file, dpi=150)
            plt.close()
            
            print(f"📈 Gráfico de equity guardado: {plot_file}")
            
        except ImportError:
            print("⚠️  Matplotlib no disponible para generar gráficos")
        except Exception as e:
            print(f"⚠️  Error generando gráfico: {e}")
    
    def generate_summary_file(self, final_state, config):
        """Genera archivo resumen corto"""
        summary_file = f"{self.output_dir}/summary_{self.timestamp}.txt"
        
        # Crear trades_df si no existe en final_state
        if hasattr(final_state, 'completed_trades'):
            trades_df = pd.DataFrame([
                {
                    'entry_index': t.entry_index,
                    'exit_index': t.exit_index,
                    'direction': t.direction.name,
                    'entry_price': t.entry_price,
                    'exit_price': t.exit_price,
                    'pnl_pct': ((t.exit_price - t.entry_price) / t.entry_price * 100) 
                               if t.direction.name == 'LONG' else 
                               ((t.entry_price - t.exit_price) / t.entry_price * 100),
                    'exit_reason': t.exit_reason,
                    'result': t.result
                }
                for t in final_state.completed_trades
            ])
        else:
            trades_df = pd.DataFrame()
        
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write("="*70 + "\n")
            f.write("RESUMEN RÁPIDO DEL BACKTEST\n")
            f.write("="*70 + "\n\n")
            
            if len(trades_df) > 0:
                total_trades = len(trades_df)
                profitable = trades_df[trades_df['pnl_pct'] > 0]
                win_rate = len(profitable) / total_trades * 100
                
                # Drawdown
                drawdown_metrics = self.calculate_drawdown_metrics(trades_df)
                
                f.write(f"Total trades:         {total_trades}\n")
                f.write(f"Win Rate:             {win_rate:.1f}%\n")
                f.write(f"P&L Total:           {trades_df['pnl_pct'].sum():+.2f}%\n")
                f.write(f"P&L Compuesto:       {self.calculate_compound_pnl(trades_df):+.2f}%\n")
                f.write(f"Max Drawdown:        {drawdown_metrics['max_drawdown_pct']:.2f}%\n")
                f.write(f"Profit Factor:       {trades_df[trades_df['pnl_pct'] > 0]['pnl_pct'].sum() / abs(trades_df[trades_df['pnl_pct'] < 0]['pnl_pct'].sum()):.2f}\n")
                f.write(f"\nML Entry:            {'ON' if config.get('use_ml') else 'OFF'}\n")
                f.write(f"Protective Stop:     ON\n")
                f.write(f"Partial TP:          ON\n")
                f.write(f"\nTimestamp:           {self.timestamp}\n")
            else:
                f.write("No trades completados\n")
        
        print(f"✅ Resumen rápido guardado: {summary_file}")
        return summary_file

# ==================================================
# MAIN - BACKTEST CON ML
# ==================================================

import pandas as pd
from engine import BacktestEngine
from indicators_test import add_indicators, check_trade_entry_1min_strategy, determine_trade_signal, first
from indicator_pool import calculate_required_indicators
from correlation_manager import CorrelationManager
import numpy as np
correlation = CorrelationManager()
# ==================================================
# 1. CARGAR Y PREPARAR DATOS
# ==================================================

print("="*70)
print("📊 CARGANDO DATOS")
print("="*70) 

df = pd.read_csv('/home/seba/Documents/btc/backtest/BTCUSDT1.csv', parse_dates=['timestamp'])


fecha_inicio = '2025-10-01'
fecha_fin = '2025-12-30'

# Filtrar el DataFrame para obtener registros dentro del rango
df = df[(df['timestamp'] >= fecha_inicio) & (df['timestamp'] <= fecha_fin)]

df = df.reset_index(drop=True)
print(df.shape)
# Aplicar indicadores técnicos
print("\n🔧 Aplicando indicadores técnicos...")
df = add_indicators(df)
df = determine_trade_signal(df)
#df = first(df)

df = df.sort_values('timestamp').reset_index(drop=True)

print(f"✅ Datos preparados: {len(df):,} velas")

print(df.columns)

# ==================================================                                                                   
# EN TU MAIN - DESPUÉS DE APLICAR INDICADORES
# ==================================================

print("\n" + "="*70)
print("🔧 PREPARANDO DATOS PARA ML")
print("="*70)

# Rellenar columnas que se generan durante el backtest
fill_columns = {
    'invalid_tp_level': False,
    'signal_score': 0.0,
    'trade_direction_at_open': 0,
    'entry_price': 0.0,
    'support_touches': 0,
    'resistance_touches': 0,
    'signal_pending': None,
    'signal_data': None,
    'is_signal_pending': False
}

for col, fill_value in fill_columns.items():
    if col in df.columns:
        # Primero intentar forward-fill
        df[col] = df[col].fillna(method='ffill')
        # Luego rellenar los que quedan con el valor por defecto
        df[col] = df[col].fillna(fill_value)
        
        nan_count = df[col].isna().sum()
        if nan_count > 0:
            print(f"⚠️  {col}: {nan_count} NaN restantes")
        else:
            print(f"✅ {col}: preparado")

if 'fh_trend' in df.columns:
    df['fh_trend'] = df['fh_trend'].map({'up': 1, 'down': -1, 'neutral': 0}).fillna(0)

print("\n" + "="*70)

print("\n✅ DataFrame preparado para ML")

# ==================================================
# 2. CONFIGURAR BACKTESTING
# ==================================================

print("\n" + "="*70)
print("⚙️  CONFIGURACIÓN")
print("="*70)

# Configuración
config = {
    # ═══════ ENTRY MODEL (Fase 1) ═══════
    'ml_model_path': '/home/seba/Documents/btc/models/current_model.pkl',
    'ml_confidence_threshold': 0.63,
    'use_ml': True,

    # ═══════ EARLY MODEL (Fase 2) ═══════ 
    'use_early_exit': False,  # ← NUEVO FLAG
    'early_exit_path': '/home/seba/Documents/btc/models/sl_prediction_improved/sl_model_improved_20251227_073640.pkl',
    'early_exit_threshold': 0.58,
    # ═══════ TP MODEL (Fase 2) ═══════ 
    #'use_early_exit': False,  # ← NUEVO FLAG
    #'tp_model_path': '/home/seba/Documents/btc/one/models_backtest/tp.pkl',
    #'tp_confidence_threshold': 0.33,
    
    # ═══════ EXTEND MODEL (Fase 3) ═══════
    'use_extend_model':False,
    'extend_model_path': '/home/seba/Documents/btc/one/models_backtest/extension.pkl',
    'extend_confidence_threshold': 0.51,

    # ═══════ INTEGRATION STRATEGY ═══════
    'use_tp_position_sizing': False,
    'base_position_size': 1.0,
    'tp_position_multiplier': 0.5,
    
    # Logging
    'log_level': LogLevel.INFO,
    'log_to_file': False,
    'log_to_console': False,
    'log_file': 'backtest_log.txt',
    'log_buffer_size': 1000,
}



print(f"\n⚙️  Configuración:")
print(f"   🤖 ML: {'ACTIVADO' if config['use_ml'] else 'DESACTIVADO'}")
if config['use_ml']:
    print(f"      Modelo: {config['ml_model_path']}")
    print(f"      Umbral: {config['ml_confidence_threshold']:.0%}")
    print(f"   📝 Logging: {config['log_level'].name}")
    print(f"      Archivo: {config['log_to_file']}")
    print(f"      Consola: {config['log_to_console']}")

    if config['use_early_exit']:
            print(f' TP model')
            print(f"      Modelo: {config['early_exit_path']}")
            print(f"      Umbral: {config['early_exit_threshold']:.0%}")


# En el main, justo antes de ejecutar el backtest:

# Cargar las features del modelo
# OPCIÓN 1: Modificar tu código de verificación para mostrar TODAS
print("\n" + "="*70)
print("🔍 VERIFICANDO FEATURES PARA ML")
print("="*70)

import pickle  # ✅ Cambiar de joblib a pickle

  
if config['use_ml'] == False:
    df['ml_should_trade'] = False
    df['ml_prob_tp'] = False


# Solo si ML está desactivado

# AGREGAR ESTA CLASE ANTES DE USAR MLPredictor
class WeightedVotingEnsemble:
    def __init__(self, models_list):
        self.models_list = models_list
        print(f"🎯 Inicializando ensemble con {len(models_list)} modelos:")
        for model_dict in models_list:
            print(f"   {model_dict['name']}: peso {model_dict['weight']:.3f}")
        
    def fit(self, X, y):
        print(f"🚀 Entrenando {len(self.models_list)} modelos...")
        for i, model_dict in enumerate(self.models_list, 1):
            name = model_dict['name']
            model = model_dict['model']
            print(f"   Entrenando {i}/{len(self.models_list)}: {name}")
            model.fit(X, y)
        print(f"✅ Todos los modelos entrenados")
        return self
    
    def predict_proba(self, X):
        probas = []
        weights = []
        
        for model_dict in self.models_list:
            model = model_dict['model']
            weight = model_dict['weight']
            
            proba = model.predict_proba(X)[:, 1]  # Probabilidad clase positiva (TP)
            probas.append(proba)
            weights.append(weight)
        
        # Promedio ponderado
        weighted_proba = np.average(probas, axis=0, weights=weights)
        
        # Devolver formato sklearn: [prob_clase_0, prob_clase_1]
        return np.column_stack([1 - weighted_proba, weighted_proba])
    
    def predict(self, X):
        proba = self.predict_proba(X)
        return (proba[:, 1] > 0.5).astype(int)


def create_placeholder_features(df):
    """
    Crear features placeholder para verificación, se calcularán en runtime
    """
    # Features que se calculan durante backtesting
    runtime_features = {
        'signal_strength_vs_vol': 0.0,     # Se calculará cuando exista signal_score
        'tp_distance_atr_ratio': 1.0 ,      # Se calculará cuando exista trade_take_profit
        'trade_take_profit':0.0
    }
    
    for feat, default_val in runtime_features.items():
        if feat not in df.columns:
            df[feat] = default_val
            print(f"🔧 Placeholder creado: {feat} = {default_val}")
    
    return df

df = create_placeholder_features(df)
# ==================================================
# 3. EJECUTAR BACKTESTING
# ==================================================
def prepare_df_for_models(df, model_configs, calculate_required_indicators_func, skip_features=None):
    """
    Prepara DataFrame para múltiples modelos ML con manejo robusto de errores
    """
    print("🔧 PREPARANDO DF PARA MÚLTIPLES MODELOS ML...")
    
    all_required_features = set()
    model_features = {}
    failed_models = []
    if skip_features is None:
        skip_features = []

    # 1. Extraer features de todos los modelos
    for config in model_configs:
        model_path = config['path']
        model_name = config['name']
        
        print(f"\n📋 Analizando {model_name}...")
        
        try:
            with open(model_path, 'rb') as f:
                model_pkg = pickle.load(f)
            
            # Extraer features según formato
            if isinstance(model_pkg, dict):
                features = model_pkg['features']
                model_type = model_pkg.get('model_type', 'unknown')
                print(f"✅ {model_name}: {len(features)} features ({model_type})")
            elif isinstance(model_pkg, tuple):
                features = model_pkg[1]
                print(f"✅ {model_name}: {len(features)} features (tuple format)")
            else:
                raise ValueError(f"Formato inesperado: {type(model_pkg)}")
            
            model_features[model_name] = features
            all_required_features.update(features)
            
        except Exception as e:
            error_msg = str(e)
            
            if "WeightedVotingEnsemble" in error_msg:
                print(f"⚠️ {model_name}: Modelo con ensemble personalizado no compatible")
                print(f"   Causa: {error_msg}")
                print(f"   Solución: El modelo se puede usar directamente en BacktestEngine")
            elif "Can't get attribute" in error_msg:
                print(f"⚠️ {model_name}: Modelo con clase personalizada no disponible")
                print(f"   Causa: {error_msg}")
            else:
                print(f"❌ {model_name}: Error inesperado - {error_msg}")
            
            failed_models.append({'name': model_name, 'error': error_msg})
    
    # 2. Continuar con modelos que sí pudieron cargarse
    if len(model_features) == 0:
        print("❌ No se pudo cargar ningún modelo para análisis de features")
        print("🔧 Usando solo Entry Model para preparar DF...")
        
        # Fallback: cargar solo entry model
        try:
            with open(model_configs[0]['path'], 'rb') as f:
                entry_pkg = pickle.load(f)
            features = entry_pkg['features'] if isinstance(entry_pkg, dict) else entry_pkg[1]
            model_features['Entry_Model_Fallback'] = features
            all_required_features.update(features)
        except:
            raise ValueError("No se puede cargar ni siquiera el Entry Model")
    
    print(f"\n🔢 RESUMEN:")
    print(f"   Modelos cargados exitosamente: {len(model_features)}")
    print(f"   Modelos con problemas: {len(failed_models)}")
    print(f"   Total features únicas necesarias: {len(all_required_features)}")
    
    for name, features in model_features.items():
        print(f"   ✅ {name}: {len(features)} features")
    
    for failed in failed_models:
        print(f"   ⚠️ {failed['name']}: SKIP (se usará en runtime)")
    
    # Resto de la función igual...
    missing_in_df = [f for f in all_required_features if f not in df.columns and f not in skip_features]
    
    if missing_in_df:
        print(f"\n❌ Faltan en DF ({len(missing_in_df)}):")
        for i, feat in enumerate(missing_in_df):
            print(f"   {i+1:2d}. {feat}")
        
        print(f"\n🔧 Calculando indicadores faltantes...")
        df = calculate_required_indicators_func(df, missing_in_df)
        print(f"✅ Indicadores calculados")

        if skip_features:
            skipped_present = [f for f in skip_features if f in all_required_features]
            if skipped_present:
                print(f"\n⏭️ Features saltadas (se calculan en runtime):")
                for feat in skipped_present:
                    print(f"   • {feat}")
    
    # Reordenar DF
    all_required_list = list(all_required_features)
    other_columns = [col for col in df.columns if col not in all_required_features]
    df_reordered = df[all_required_list + other_columns]
    
    # Label encoding
    categorical_cols = df_reordered.select_dtypes(include=['object']).columns
    if len(categorical_cols) > 0:
        print(f"\n🔤 Codificando {len(categorical_cols)} columnas categóricas...")
        from sklearn.preprocessing import LabelEncoder
        for col in categorical_cols:
            le = LabelEncoder()
            df_reordered[col] = le.fit_transform(df_reordered[col].astype(str))
    
    print(f"✅ DataFrame preparado: {df_reordered.shape}")
    
    return df_reordered, model_features


# Configuración de modelos
model_configs = []

# 1. Entry Model (solo si use_ml es True)
if config.get('use_ml', False):
    model_configs.append({
        'path': config['ml_model_path'],
        'name': 'Entry_Model'
    })

# 2. TP Model (solo si use_early_exit es True)
if config.get('use_early_exit', False) and config.get('early_exit_path'):
    model_configs.append({
        'path': config['early_exit_path'],
        'name': 'Early Exit'
    })

# 3. Extension Model (solo si use_extend_model es True)
if config.get('use_extend_model', False) and config.get('extend_model_path'):
    model_configs.append({
        'path': config['extend_model_path'],
        'name': 'Extension_Model'
    })

# 4. Solo preparar DF si hay al menos un modelo activo
if model_configs:
    df, model_features_info = prepare_df_for_models(
        df, 
        model_configs, 
        calculate_required_indicators
    )
    print(f"✅ Preparados {len(model_configs)} modelos activos")
else:
    # Si no hay modelos activos, no calcular features especiales
    model_features_info = {}
    print("ℹ️  Sin modelos ML activos - omitiendo preparación de features")

print(f"\n📊 DF FINAL PREPARADO:")
print(f"   Shape: {df.shape}")
print(f"   Modelos soportados: {list(model_features_info.keys())}")


from trade_utils import manage_open_trade, manage_partial_trade, check_invalid_signal, calculate_stop_loss_take_profit
from indicators_test import calculate_signal_score, should_close_remaining_partial, check_trade_exit




engine = BacktestEngine(
    df=df,
    correlation_manager=correlation,
    check_trade_entry_func=check_trade_entry_1min_strategy,
    calculate_signal_score_func=calculate_signal_score,
    manage_open_trade_func=manage_open_trade,
    manage_partial_trade_func=manage_partial_trade,
    should_close_remaining_partial_func=should_close_remaining_partial,
    check_invalid_signal_func=check_invalid_signal,
    check_trade_exit_func=check_trade_exit,
    ml_model_path= config['ml_model_path'],
    ml_confidence_threshold=config['ml_confidence_threshold'],
    tp_model_path=config.get('tp_model_path'),  # ← NUEVO
    tp_confidence_threshold=config.get('tp_confidence_threshold', 0.5),  # ← NUEVO
    extend_model_path=config['extend_model_path'],
    extend_threshold=config.get('extend_confidence_threshold',0.5),
    use_early_exit=config.get('use_early_exit', False),  # ← NUEVO
    use_extend_model=config.get('use_extend_model',False),
    early_exit_model_path=config.get('early_exit_path',False),
    early_exit_threshold=config.get('early_exit_threshold',False),
    use_ml=config['use_ml'],
    log_level=config['log_level'],           # ← Pasar config
    log_to_file=config['log_to_file'],       # ← Pasar config
    log_to_console=config['log_to_console'], # ← Pasar config
    log_file=config['log_file'],
    log_buffer_size=config['log_buffer_size']
)

# Ejecutar
final_state = engine.run()

# ==================================================
# 5. MÉTRICAS FINALES
# ==================================================
print("\n" + "="*70)
print("📄 GENERANDO REPORTES")
print("="*70)


# AGREGAR AQUÍ LA CATEGORIZACIÓN
def categorize_trade_result(trade):
    exit_reason = trade.exit_reason
    pnl = trade.pnl_pct
    
    if exit_reason == 'partial_tp':
        return 'partial_tp'  # El 50% inicial
    elif exit_reason == 'partial_close':
        # El 50% restante - categorizar según PnL
        if pnl > 0.001:  # Ganancia significativa
            return 'trailing_win'
        elif abs(pnl) <= 0.001:  # Break even
            return 'break_even'
        else:
            return 'trailing_loss'
    elif exit_reason == 'stop_loss':
        return 'stop_loss'
    else:
        return 'other'

# Categorizar todos los trades
for trade in final_state.completed_trades:
    trade.trade_category = categorize_trade_result(trade)

# Debug de trades específicos
print("🔍 ANÁLISIS DE TRAILING WINS:")
trailing_wins = [t for t in final_state.completed_trades if t.trade_category == 'trailing_win']

for i, trade in enumerate(trailing_wins[:5]):  # Primeros 5
    print(f"Trade {i+1}:")
    print(f"   Entry: {trade.entry_price:.2f}")
    print(f"   Exit: {trade.exit_price:.2f}")
    print(f"   PnL: {trade.pnl_pct:.4f}")
    print(f"   Exit reason: {trade.exit_reason}")
    print(f"   Entry index: {trade.entry_index}")
    print(f"   Exit index: {trade.exit_index}")


# Crear reporter
reporter = BacktestReporter(output_dir="backtest_results")


import pandas as pd
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import time
import multiprocessing as mp
from pathlib import Path

def save_ultrafast(df, filepath, format='parquet', use_multiprocessing=True):
    """
    Guarda DataFrame con máxima velocidad usando formatos binarios
    """
    start = time.time()
    print(f"⚡ Guardando {df.shape[0]:,}x{df.shape[1]}...")
    
    # 1. Convertir a PyArrow Table (3-10x más rápido que CSV)
    table = pa.Table.from_pandas(df)
    
    # 2. Elegir formato basado en tamaño
    if format == 'parquet' and len(df) > 50000:
        # PARQUET: ~5-10x más rápido que CSV, 60-80% menos espacio
        pq.write_table(
            table,
            filepath.replace('.csv', '.parquet'),
            compression='snappy',  # Rápido compresión
            use_dictionary=True,   # Mejor compresión para strings
            write_statistics=True
        )
        print(f"✅ Guardado como Parquet (Snappy)")
        
    elif format == 'feather':
        # FEATHER: ~20x más rápido que CSV, lectura/escritura ultra rápida
        import pyarrow.feather as feather
        feather.write_feather(table, filepath.replace('.csv', '.feather'))
        print(f"✅ Guardado como Feather")
        
    else:
        # CSV optimizado como fallback
        # Dividir y guardar en paralelo si es muy grande
        if use_multiprocessing and len(df) > 200000:
            save_csv_parallel(df, filepath)
        else:
            df.to_csv(filepath, index=False, compression='gzip')
    
    elapsed = time.time() - start
    print(f"🏁 Tiempo total: {elapsed:.2f}s ({len(df)/elapsed:,.0f} filas/seg)")
    return elapsed

def save_csv_parallel(df, filepath, num_processes=None):
    """
    Guarda CSV usando múltiples procesos (para DataFrames > 500k filas)
    """
    if num_processes is None:
        num_processes = mp.cpu_count() - 1  # Usar todos los cores menos 1
    
    print(f"🔀 Guardando en paralelo con {num_processes} procesos...")
    
    # Dividir DataFrame
    chunk_size = len(df) // num_processes
    chunks = []
    for i in range(num_processes):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size if i < num_processes - 1 else len(df)
        chunks.append(df.iloc[start_idx:end_idx].copy())
    
    # Función para guardar cada chunk
    def save_chunk(chunk_df, chunk_idx):
        temp_file = f"{filepath}.part{chunk_idx}"
        chunk_df.to_csv(temp_file, index=False, mode='w')
        return temp_file
    
    # Ejecutar en paralelo
    with mp.Pool(num_processes) as pool:
        temp_files = pool.starmap(save_chunk, [(chunk, i) for i, chunk in enumerate(chunks)])
    
    # Combinar archivos
    with open(filepath, 'wb') as outfile:
        for i, temp_file in enumerate(temp_files):
            with open(temp_file, 'rb') as infile:
                if i > 0:  # Saltar header después del primero
                    infile.readline()  # Leer y descartar header
                outfile.write(infile.read())
            Path(temp_file).unlink()  # Eliminar archivo temporal
    
    print(f"✅ Combinados {num_processes} chunks en {filepath}")

# USO:
save_ultrafast(
    final_state.df,
    f'{reporter.output_dir}/backtest_full_{reporter.timestamp}.parquet',
    format='parquet'  # o 'feather' para aún más velocidad
)

# Añade esto antes de crear el trades_df
def categorize_exit_reason(exit_reason: str, pnl_pct: float) -> str:
    """Categoriza mejor las razones de salida"""
    if exit_reason == 'breakeven':
        return 'breakeven'
    elif exit_reason == 'stop_loss' and abs(pnl_pct) < 0.01:  # Menos de 0.01% de pérdida
        return 'breakeven_near'
    elif exit_reason == 'stop_loss':
        return 'stop_loss'
    elif exit_reason == 'take_profit':
        return 'take_profit'
    elif exit_reason == 'partial_tp':
        return 'partial_tp'
    elif exit_reason == 'protective_stop':
        return 'protective_stop'
    elif exit_reason == 'early_exit':
        return 'early_exit'
    else:
        return exit_reason

def calculate_drawdown(trades_series):
    """Calcula drawdown máximo de una serie de P&L"""
    cumulative = (1 + trades_series/100).cumprod()
    running_max = cumulative.expanding().max()
    drawdown = (cumulative - running_max) / running_max * 100
    return drawdown.min()  # Drawdown máximo negativo

# # Guardar CSV
# final_state.df.to_csv(f'{reporter.output_dir}/backtest_full_{reporter.timestamp}.csv', index=False)
# print(f"✅ DataFrame completo guardado")
def calculate_pnl_correct(trade):
    """
    Calcula P&L correctamente según dirección
    """
    if trade.direction.name == 'SHORT':
        # Para SHORT: Ganancia si exit < entry
        pnl = ((trade.entry_price - trade.exit_price) / trade.entry_price) * 100
    elif trade.direction.name == 'LONG':
        # Para LONG: Ganancia si exit > entry
        pnl = ((trade.exit_price - trade.entry_price) / trade.entry_price) * 100
    else:
        pnl = 0.0
    
    return pnl

# Crear DataFrame de trades con mejor categorización
trades_data = []
for t in final_state.completed_trades:
    # Calcular P&L
    pnl_pct = calculate_pnl_correct(t)
    
    # Categorizar exit reason
    categorized_reason = categorize_exit_reason(t.exit_reason, pnl_pct)
    
    trades_data.append({
        'entry_index': t.entry_index,
        'exit_index': t.exit_index,
        'direction': t.direction.name,
        'entry_price': t.entry_price,
        'exit_price': t.exit_price,
        'pnl_pct': pnl_pct,
        'exit_reason': t.exit_reason,
        'exit_reason_categorized': categorized_reason,
        'result': t.result,
        'entry_timestamp': t.entry_timestamp,
        'exit_timestamp': t.exit_timestamp
    })

trades_df = pd.DataFrame(trades_data)

# Calcular duration en minutos
trades_df['duration_minutes'] = trades_df['exit_index'] - trades_df['entry_index']

# Guardar CSV con todas las columnas
trades_df.to_csv(f'{reporter.output_dir}/trades_{reporter.timestamp}.csv', index=False)
print(f"✅ Trades guardados en CSV")
# Generar reporte completo en TXT
report_file = reporter.generate_full_report(final_state, config, trades_df)

# Generar resumen corto
summary_file = reporter.generate_summary_file(final_state, config)

# Mostrar en consola también (opcional)
print("\n" + "="*70)
print("📊 VISTA PREVIA DE RESULTADOS")
print("="*70)
def add_trade_final_column(df, completed_trades):
    """
    Agregar columna trade_final con la categorización definitiva
    """
    
    # Inicializar columna trade_final
    df['trade_final'] = 'no_trade'
    
    # Mapear cada trade completado a su índice en el DataFrame
    for trade in completed_trades:
        exit_index = trade.exit_index
        category = trade.trade_category
        
        # Asignar la categoría al índice de exit
        df.loc[exit_index, 'trade_final'] = category
    
    return df

# Aplicar la función
final_state.df = add_trade_final_column(final_state.df, final_state.completed_trades)


# Modificar esta sección:
total_trades = len(final_state.completed_trades)
if total_trades > 0:
    # ✅ CATEGORIZACIÓN CORRECTA
    partial_tps = sum(1 for t in final_state.completed_trades if t.trade_category == 'partial_tp')
    trailing_wins = sum(1 for t in final_state.completed_trades if t.trade_category == 'trailing_win')
    break_evens = sum(1 for t in final_state.completed_trades if t.trade_category == 'break_even')
    stop_losses = sum(1 for t in final_state.completed_trades if t.trade_category == 'stop_loss')
    trailing_losses = sum(1 for t in final_state.completed_trades if t.trade_category == 'trailing_loss')

    print(f"\n💰 Total trades: {total_trades}")
    print(f"🎯 Partial TPs (50%): {partial_tps}")
    print(f"🚀 Trailing wins: {trailing_wins}")
    print(f"⚖️  Break evens: {break_evens}")
    print(f"📉 Trailing losses: {trailing_losses}")
    print(f"❌ Stop losses: {stop_losses}")

    real_wins = partial_tps + trailing_wins
    win_rate = real_wins / total_trades * 100
    print(f"📈 Real Win Rate: {win_rate:.2f}%")
    
    avg_pnl = sum(t.pnl_pct for t in final_state.completed_trades) / total_trades * 100
    print(f"💵 P&L promedio: {avg_pnl:+.2f}%")

print("\n" + "="*70)
print("✅ BACKTEST COMPLETADO")
print("="*70)

# Al final del main
#final_state.df.to_csv('btc_longs_ml_test.csv', index=False)

# CORRECTO:
# Solo analizar filas donde HUBO una señal (signal_score existe)
if config['use_ml'] == True:

    ml_signals = final_state.df[
        (final_state.df['signal_score'].notna()) &
        (final_state.df['ml_should_trade'].notna())
    ]

    print("\n" + "="*70)
    print("🔍 ESTADÍSTICAS DEL ML EN BACKTEST")
    print("="*70)
    print(f"Señales generadas:          {len(ml_signals):,}")
    print(f"ML aprobó:                  {ml_signals['ml_should_trade'].sum():,}")
    print(f"ML rechazó:                 {(~ml_signals['ml_should_trade']).sum():,}")
    print(f"Tasa de aprobación:         {ml_signals['ml_should_trade'].mean()*100:.1f}%")

    # Win rate solo de señales con resultado
    signals_with_result = ml_signals[ml_signals['trade_result'] != 0]

    if len(signals_with_result) > 0:
        approved = signals_with_result[signals_with_result['ml_should_trade']]
        rejected = signals_with_result[~signals_with_result['ml_should_trade']]
        
        print(f"\nSeñales con resultado:      {len(signals_with_result):,}")
        print(f"  Aprobadas con resultado:  {len(approved):,}")
        print(f"  Rechazadas con resultado: {len(rejected):,}")
        
        if len(approved) > 0:
            wr_approved = (approved['trade_result'].isin([1,-1])).mean()*100
            print(f"\nWin Rate aprobadas:  {wr_approved:.1f}%")
        
        if len(rejected) > 0:
            wr_rejected = (rejected['trade_result'].isin([1,-1])).mean()*100
            print(f"Win Rate rechazadas: {wr_rejected:.1f}%")

    print(f"\nProbabilidades promedio en SEÑALES:")
    print(f"P(TP) cuando aprueba:  {ml_signals[ml_signals['ml_should_trade']]['ml_prob_tp'].mean():.3f}")
    print(f"P(TP) cuando rechaza:  {ml_signals[~ml_signals['ml_should_trade']]['ml_prob_tp'].mean():.3f}")
else:
    pass

def log_dynamic_expiration_stats(self, logger):
    """Log estadísticas de expiración dinámica"""
    
    # Contar por DataFramo las señales que expiraron
    expired_signals = self.state.df[self.state.df['signal_expired'] == True]
    
    if len(expired_signals) > 0:
        stats = {
            'premium_expired': 0,   # >= 0.80
            'good_expired': 0,      # >= 0.70  
            'normal_expired': 0,    # >= 0.60
            'weak_expired': 0       # < 0.60
        }
        
        # Esto requeriría guardar ml_confidence en el DataFrame también
        logger.log("EXPIRATION_STATS", "Estadísticas de expiración dinámica", [
            f"Total señales expiradas: {len(expired_signals)}",
            "Implementación completa de estadísticas en progreso..."
        ])


partial_tp = trades_df[trades_df['exit_reason'] == 'partial_tp']
partial_close = trades_df[trades_df['exit_reason'] == 'partial_close']
stop_loss = trades_df[trades_df['exit_reason'] == 'stop_loss']

print("="*80)
print("🔍 ANÁLISIS DETALLADO DE PARTIALS")
print("="*80)

# 1. Stats de partial_tp (primer 50%)
print(f"\n1️⃣  PARTIAL TP (primer 50% cuando llega a TP):")
print(f"   Count: {len(partial_tp)}")
print(f"   Avg PnL: {partial_tp['pnl_pct'].mean():.2f}%")
print(f"   Min PnL: {partial_tp['pnl_pct'].min():.2f}%")
print(f"   Max PnL: {partial_tp['pnl_pct'].max():.2f}%")

# 2. Stats de partial_close (segundo 50%)
print(f"\n2️⃣  PARTIAL CLOSE (segundo 50% después del TP):")
print(f"   Count: {len(partial_close)}")
print(f"   Avg PnL: {partial_close['pnl_pct'].mean():.2f}%")

# Categorizar partial_close
pc_wins = partial_close[partial_close['pnl_pct'] > 0.1]
pc_be = partial_close[partial_close['pnl_pct'].abs() <= 0.1]
pc_loss = partial_close[partial_close['pnl_pct'] < -0.1]


# 3. Stats de stop_loss (100% directo a SL)
print(f"\n3️⃣  STOP LOSS (nunca llegó a TP):")
print(f"   Count: {len(stop_loss)}")
print(f"   Avg Loss: {stop_loss['pnl_pct'].mean():.2f}%")

# 4. TRADES COMPLETOS (weighted)
print(f"\n{'='*80}")
print("📊 TRADES COMPLETOS (agrupados por entry_index)")
print("="*80)

real_trades = trades_df.groupby('entry_index').agg({
    'pnl_pct': 'sum',
    'result': 'first',
    'exit_reason': 'last',
    'direction': 'first'
}).reset_index()

winners = real_trades[real_trades['pnl_pct'] > 0]
losers = real_trades[real_trades['pnl_pct'] < 0]

print(f"\nTotal trades reales: {len(real_trades)}")
print(f"Winners: {len(winners)} ({len(winners)/len(real_trades)*100:.1f}%)")
print(f"Losers: {len(losers)} ({len(losers)/len(real_trades)*100:.1f}%)")
print(f"\nAvg Win: {winners['pnl_pct'].mean():.2f}%")
print(f"Avg Loss: {losers['pnl_pct'].mean():.2f}%")
print(f"Avg Trade: {real_trades['pnl_pct'].mean():.2f}%")

# 5. PROFIT FACTOR REAL
total_wins = winners['pnl_pct'].sum()
total_losses = abs(losers['pnl_pct'].sum())
pf = total_wins / total_losses if total_losses > 0 else 0

print(f"\n💰 Profit Factor REAL: {pf:.2f}")

# 6. EXPECTANCY REAL
wr = len(winners) / len(real_trades)
expectancy = (wr * winners['pnl_pct'].mean()) + ((1-wr) * losers['pnl_pct'].mean())
print(f"📈 Expectancy REAL: {expectancy:.2f}%")

print("\n" + "="*80)


# Toma UN trade específico de partial_close
sample_trade = [t for t in final_state.completed_trades if t.exit_reason == 'partial_close'][0]

print("🔍 DEBUG DE UN PARTIAL CLOSE:")
print(f"Entry index: {sample_trade.entry_index}")
print(f"Exit index: {sample_trade.exit_index}")
print(f"Direction: {sample_trade.direction}")
print(f"Entry price: {sample_trade.entry_price}")
print(f"Exit price: {sample_trade.exit_price}")
print(f"PnL calculado: {sample_trade.pnl_pct}")

# Ahora ve al DataFrame en ese índice
entry_row = final_state.df.iloc[sample_trade.entry_index]
exit_row = final_state.df.iloc[sample_trade.exit_index]

print(f"\n📊 EN EL DATAFRAME:")
print(f"Entry timestamp: {entry_row['timestamp']}")
print(f"Entry price (close): {entry_row['close']}")
print(f"Exit timestamp: {exit_row['timestamp']}")
print(f"Exit price (close): {exit_row['close']}")

# Calcular PnL manualmente para SHORT
if sample_trade.direction.name == 'SHORT':
    manual_pnl = (sample_trade.entry_price - sample_trade.exit_price) / sample_trade.entry_price
    print(f"\n✅ PnL manual (SHORT): {manual_pnl * 100:.2f}%")
    print(f"❌ PnL reportado: {sample_trade.pnl_pct:.2f}%")

print("\n🧪 TEST DE CONVERSIÓN:")
sample = [t for t in final_state.completed_trades if t.exit_reason == 'partial_close'][0]

print(f"PnL interno: {sample.pnl_pct}")  # Debería ser ~0.0026
print(f"PnL × 100: {sample.pnl_pct * 100}")  # Debería ser ~0.26
print(f"PnL formateado: {sample.pnl_pct * 100:.2f}%")  # Debería ser "0.26%"

# Ahora chequea qué hay en trades_df:
print(f"\nEn trades_df:")
row = trades_df[trades_df['entry_index'] == sample.entry_index]
print(f"pnl_pct en CSV: {row['pnl_pct'].iloc[0]}")  # ¿Qué sale?
