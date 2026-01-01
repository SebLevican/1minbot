"""
Test de estrategias alternativas para extensions - VERSIÓN MEJORADA
Análisis detallado del Protective Stop optimizado
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
import seaborn as sns
from datetime import datetime

# ==================== CARGAR DATOS ====================
# Ajusta estas rutastrades_20251229_123151
trades_df = pd.read_csv('/home/seba/Documents/btc/backtest/backtest_results/trades_20251229_123151.csv')
candles_df = pd.read_parquet('/home/seba/Documents/btc/backtest/backtest_results/backtest_full_20251229_123151.parquet')

print("="*80)
print("🧪 ANÁLISIS DETALLADO DE PROTECTIVE STOP OPTIMO")
print("="*80)
print(f"📊 Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"📈 Total trades: {len(trades_df)}")
print(f"🕰️  Período analizado: {trades_df['entry_index'].min()} - {trades_df['exit_index'].max()} candles")
print("="*80)

# ==================== PREPARAR DATOS ====================
grouped = trades_df.groupby('entry_index')
extensions_data = []

for entry_idx, group in grouped:
    has_partial_tp = (group['exit_reason'] == 'partial_tp').any()
    has_partial_close = (group['exit_reason'] == 'partial_close').any() or (group['exit_reason'] == 'breakeven').any()
    
    if not (has_partial_tp and has_partial_close):
        continue
    
    group = group.sort_values('exit_index')
    partial_tp_trade = group[group['exit_reason'] == 'partial_tp'].iloc[0]
    partial_close_trade = group[(group['exit_reason'] == 'partial_close') | (group['exit_reason'] == 'breakeven')].iloc[0]
    
    entry_price = partial_tp_trade['entry_price']
    direction = partial_tp_trade['direction']
    
    partial_tp_idx = int(partial_tp_trade['exit_index'])
    partial_close_idx = int(partial_close_trade['exit_index'])
    
    extension_candles = candles_df.iloc[partial_tp_idx:partial_close_idx + 1].copy()
    
    if len(extension_candles) < 2:
        continue
    
    extension_start_price = extension_candles.iloc[0]['close']
    
    # Calcular profit minuto a minuto
    minute_profits = []
    for i, (idx, row) in enumerate(extension_candles.iterrows()):
        current_price = row['close']
        
        if direction == 'SHORT':
            profit = (extension_start_price - current_price) / extension_start_price * 100
        else:
            profit = (current_price - extension_start_price) / extension_start_price * 100
        
        minute_profits.append({
            'minute': i,
            'profit': profit,
            'price': current_price
        })
    
    # Estadísticas importantes
    profits = [m['profit'] for m in minute_profits]
    max_profit = max(profits)
    min_profit = min(profits)
    final_profit = profits[-1]
    
    # ¿Cuándo se alcanzó el máximo profit?
    max_profit_minute = next(i for i, m in enumerate(minute_profits) if m['profit'] == max_profit)
    
    extensions_data.append({
        'entry_idx': entry_idx,
        'direction': direction,
        'minute_profits': minute_profits,
        'duration': len(extension_candles),
        'final_profit': final_profit,
        'max_profit': max_profit,
        'min_profit': min_profit,
        'max_profit_minute': max_profit_minute,
        'entry_price': entry_price
    })

print(f"\n✅ Extensions analizadas: {len(extensions_data)}")

# ==================== ANÁLISIS DESCRIPTIVO ====================
print("\n" + "="*80)
print("📈 ESTADÍSTICAS DESCRIPTIVAS DE LAS EXTENSIONS")
print("="*80)

if len(extensions_data) > 0:
    final_profits = [ext['final_profit'] for ext in extensions_data]
    max_profits = [ext['max_profit'] for ext in extensions_data]
    durations = [ext['duration'] for ext in extensions_data]
    
    print(f"📊 Profit final promedio:          {np.mean(final_profits):>8.4f}%")
    print(f"📊 Profit máximo promedio:         {np.mean(max_profits):>8.4f}%")
    print(f"📊 Duración promedio:              {np.mean(durations):>8.1f} minutos")
    print(f"\n📊 Profit final mediano:           {np.median(final_profits):>8.4f}%")
    print(f"📊 Profit máximo mediano:          {np.median(max_profits):>8.4f}%")
    print(f"📊 Duración mediana:               {np.median(durations):>8.1f} minutos")
    
    print(f"\n📊 Mínimo profit final:            {min(final_profits):>8.4f}%")
    print(f"📊 Máximo profit final:            {max(final_profits):>8.4f}%")
    print(f"📊 Rango intercuartílico (IQR):    {np.percentile(final_profits, 75) - np.percentile(final_profits, 25):>8.4f}%")
    
    # Distribución de profits
    print(f"\n📊 Distribución de profits finales:")
    bins = [-100, -0.5, -0.2, -0.1, 0, 0.1, 0.2, 0.5, 100]
    labels = ['< -0.5%', '-0.5% a -0.2%', '-0.2% a -0.1%', '-0.1% a 0%', 
              '0% a 0.1%', '0.1% a 0.2%', '0.2% a 0.5%', '> 0.5%']
    
    profit_ranges = pd.cut(final_profits, bins=bins, labels=labels)
    range_counts = profit_ranges.value_counts().sort_index()
    
    for pnl_range, count in range_counts.items():
        percentage = count / len(final_profits) * 100
        print(f"   {pnl_range:20} : {count:>3} trades ({percentage:>5.1f}%)")
    
    # ¿Cuántas extensions terminan en profit?
    profitable_extensions = sum(1 for p in final_profits if p > 0)
    print(f"\n📊 Extensions con profit (>0%):     {profitable_extensions:>3} ({profitable_extensions/len(final_profits)*100:>5.1f}%)")
    print(f"📊 Extensions con loss (<0%):       {sum(1 for p in final_profits if p < 0):>3} ({sum(1 for p in final_profits if p < 0)/len(final_profits)*100:>5.1f}%)")
    
    # Test de normalidad
    print(f"\n📊 Test de Shapiro-Wilk (normalidad):")
    if len(final_profits) >= 3 and len(final_profits) <= 5000:
        shapiro_stat, shapiro_p = stats.shapiro(final_profits)
        print(f"   Estadístico: {shapiro_stat:.4f}")
        print(f"   p-value: {shapiro_p:.4f}")
        if shapiro_p > 0.05:
            print("   ✅ Los profits se distribuyen normalmente (p > 0.05)")
        else:
            print("   ⚠️  Los profits NO se distribuyen normalmente (p ≤ 0.05)")

# ==================== FUNCIÓN PROTECTIVE STOP DETALLADA ====================
def strategy_protective_stop_detailed(extensions, stop_profit_pct):
    """
    Protective stop detallado con estadísticas
    Returns: (avg_profit, stats_dict)
    """
    results = []
    stats = {
        'stops_hit': 0,
        'final_profits': 0,
        'improved': 0,
        'worsened': 0,
        'stopped_profits': [],
        'final_profits_list': []
    }
    
    for ext in extensions:
        # Profit final actual
        final_profit = ext['final_profit']
        
        # ¿Se alcanzó el profit objetivo en algún momento?
        max_profit_reached = ext['max_profit']
        
        if max_profit_reached >= stop_profit_pct:
            # Alcanzó el target, protective stop se activa
            # Garantizar al menos stop_profit_pct
            exit_profit = max(stop_profit_pct, final_profit)
            stats['stops_hit'] += 1
            stats['stopped_profits'].append(exit_profit)
            
            # ¿Mejoró vs dejar correr?
            if exit_profit > final_profit:
                stats['improved'] += 1
            elif exit_profit < final_profit:
                stats['worsened'] += 1
        else:
            # Nunca alcanzó el target, dejar correr
            exit_profit = final_profit
            stats['final_profits'] += 1
            stats['final_profits_list'].append(exit_profit)
        
        results.append(exit_profit)
    
    stats['avg_stopped'] = np.mean(stats['stopped_profits']) if stats['stopped_profits'] else 0
    stats['avg_final'] = np.mean(stats['final_profits_list']) if stats['final_profits_list'] else 0
    
    return np.mean(results), stats

# ==================== BÚSQUEDA DEL ÓPTIMO ====================
print("\n" + "="*80)
print("🔍 BÚSQUEDA DEL PROTECTIVE STOP ÓPTIMO")
print("="*80)

# Definir rango de búsqueda
stop_values = np.arange(0.005, 0.20, 0.001)  # De 0.05% a 2.0% en pasos de 0.01%
results = []

print("\n📊 Probando valores de 0.05% a 2.0%...")

best_avg = -np.inf
best_stop = None
best_stats = None

for stop_pct in stop_values:
    avg_profit, stats = strategy_protective_stop_detailed(extensions_data, stop_pct)
    
    results.append({
        'stop_pct': stop_pct,
        'avg_profit': avg_profit,
        'stops_hit': stats['stops_hit'],
        'final_profits': stats['final_profits'],
        'improved': stats['improved'],
        'worsened': stats['worsened'],
        'avg_stopped': stats['avg_stopped'],
        'avg_final': stats['avg_final']
    })
    
    if avg_profit > best_avg:
        best_avg = avg_profit
        best_stop = stop_pct
        best_stats = stats

# Convertir a DataFrame
results_df = pd.DataFrame(results)

# Encontrar top 10
top_10 = results_df.nlargest(10, 'avg_profit')
print("\n🏆 TOP 10 VALORES ÓPTIMOS:")
print("-" * 80)
print(f"{'Rank':<6} {'Stop %':<10} {'Avg Profit %':<15} {'Stops Hit':<12} {'Improve/Worse':<15}")
print("-" * 80)

for i, (idx, row) in enumerate(top_10.iterrows(), 1):
    improve_rate = row['improved'] / row['stops_hit'] * 100 if row['stops_hit'] > 0 else 0
    worsen_rate = row['worsened'] / row['stops_hit'] * 100 if row['stops_hit'] > 0 else 0
    
    marker = " 🎯" if i == 1 else ""
    print(f"{i:<6} {row['stop_pct']*100:>8.3f}% {row['avg_profit']:>13.4f}% "
          f"{row['stops_hit']:>11} {row['improved']:>3}/{row['worsened']:<3} "
          f"({improve_rate:>5.1f}%/{worsen_rate:<5.1f}%){marker}")

# ==================== ANÁLISIS DEL ÓPTIMO ====================
print("\n" + "="*80)
print(f"💡 ANÁLISIS DEL VALOR ÓPTIMO: {best_stop*100:.3f}%")
print("="*80)

print(f"\n📊 Performance del optimal stop ({best_stop*100:.3f}%):")
print(f"   Profit promedio:           {best_avg:>8.4f}%")
print(f"   Profit baseline (actual):  {np.mean([ext['final_profit'] for ext in extensions_data]):>8.4f}%")
print(f"   Mejora:                    {(best_avg - np.mean([ext['final_profit'] for ext in extensions_data])):>+8.4f}%")
print(f"\n📊 Activaciones:")
print(f"   Stops activados:           {best_stats['stops_hit']:>8} ({best_stats['stops_hit']/len(extensions_data)*100:>5.1f}%)")
print(f"   Sin activación:            {best_stats['final_profits']:>8} ({best_stats['final_profits']/len(extensions_data)*100:>5.1f}%)")
print(f"\n📊 Efectividad cuando se activa:")
print(f"   Mejoró vs dejar correr:    {best_stats['improved']:>8} ({best_stats['improved']/best_stats['stops_hit']*100 if best_stats['stops_hit'] > 0 else 0:>5.1f}%)")
print(f"   Empeoró vs dejar correr:   {best_stats['worsened']:>8} ({best_stats['worsened']/best_stats['stops_hit']*100 if best_stats['stops_hit'] > 0 else 0:>5.1f}%)")
print(f"   Neutral:                   {(best_stats['stops_hit'] - best_stats['improved'] - best_stats['worsened']):>8} ({(best_stats['stops_hit'] - best_stats['improved'] - best_stats['worsened'])/best_stats['stops_hit']*100 if best_stats['stops_hit'] > 0 else 0:>5.1f}%)")

print(f"\n📊 Profit promedio por categoría:")
print(f"   Cuando stop activa:        {best_stats['avg_stopped']:>8.4f}%")
print(f"   Cuando no activa:          {best_stats['avg_final']:>8.4f}%")

# ==================== CURVA DE OPTIMIZACIÓN ====================
print("\n" + "="*80)
print("📈 CURVA DE OPTIMIZACIÓN")
print("="*80)

plt.figure(figsize=(14, 8))

# Subplot 1: Profit vs Stop %
plt.subplot(2, 2, 1)
plt.plot(results_df['stop_pct']*100, results_df['avg_profit'], 'b-', linewidth=2)
plt.axvline(x=best_stop*100, color='r', linestyle='--', alpha=0.7, label=f'Óptimo: {best_stop*100:.3f}%')
plt.axhline(y=np.mean([ext['final_profit'] for ext in extensions_data]), color='g', linestyle='--', alpha=0.7, label='Baseline')
plt.xlabel('Protective Stop (%)')
plt.ylabel('Profit Promedio (%)')
plt.title('Profit vs Protective Stop')
plt.grid(True, alpha=0.3)
plt.legend()

# Subplot 2: Frecuencia de activación
plt.subplot(2, 2, 2)
plt.plot(results_df['stop_pct']*100, results_df['stops_hit']/len(extensions_data)*100, 'r-', linewidth=2)
plt.axvline(x=best_stop*100, color='r', linestyle='--', alpha=0.7)
plt.xlabel('Protective Stop (%)')
plt.ylabel('% de Trades que Activan')
plt.title('Frecuencia de Activación')
plt.grid(True, alpha=0.3)

# Subplot 3: Improve/Worsen ratio
plt.subplot(2, 2, 3)
improve_ratio = []
for i, row in results_df.iterrows():
    if row['stops_hit'] > 0:
        ratio = row['improved'] / max(1, row['worsened'])
    else:
        ratio = 0
    improve_ratio.append(ratio)

plt.plot(results_df['stop_pct']*100, improve_ratio, 'g-', linewidth=2)
plt.axvline(x=best_stop*100, color='r', linestyle='--', alpha=0.7)
plt.xlabel('Protective Stop (%)')
plt.ylabel('Ratio Improve/Worsen')
plt.title('Efectividad del Stop')
plt.grid(True, alpha=0.3)

# Subplot 4: Distribución de profits con stop óptimo
plt.subplot(2, 2, 4)
optimal_profits = []
for ext in extensions_data:
    max_profit_reached = ext['max_profit']
    final_profit = ext['final_profit']
    
    if max_profit_reached >= best_stop:
        exit_profit = max(best_stop, final_profit)
    else:
        exit_profit = final_profit
    optimal_profits.append(exit_profit)

plt.hist(optimal_profits, bins=30, alpha=0.7, label='Con Stop Óptimo')
plt.hist([ext['final_profit'] for ext in extensions_data], bins=30, alpha=0.5, label='Sin Stop')
plt.xlabel('Profit (%)')
plt.ylabel('Frecuencia')
plt.title('Distribución de Profits')
plt.legend()
plt.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(f'protective_stop_optimization_{datetime.now().strftime("%Y%m%d_%H%M%S")}.png', dpi=150)
print(f"\n📊 Gráficos guardados como: protective_stop_optimization_*.png")

# ==================== SENSITIVITY ANALYSIS ====================
print("\n" + "="*80)
print("🔬 ANÁLISIS DE SENSIBILIDAD")
print("="*80)

# ¿Qué pasa si nos equivocamos un poco?
print(f"\n📊 Sensibilidad alrededor del óptimo ({best_stop*100:.3f}%):")
print("-" * 60)
print(f"{'Variación':<15} {'Stop %':<12} {'Avg Profit %':<15} {'Diferencia':<12}")
print("-" * 60)

variations = [-0.010, -0.005, -0.002, 0, 0.002, 0.005, 0.010]
for var in variations:
    test_stop = best_stop + var
    if test_stop > 0:
        avg_profit, _ = strategy_protective_stop_detailed(extensions_data, test_stop)
        diff = avg_profit - best_avg
        marker = ""
        if var == 0:
            marker = " ← ÓPTIMO"
        print(f"{f'{var*100:+.1f}%':<15} {test_stop*100:>10.3f}% {avg_profit:>13.4f}% {diff:>+11.4f}%{marker}")

# ==================== SIMULACIÓN MONTE CARLO ====================
print("\n" + "="*80)
print("🎲 SIMULACIÓN MONTE CARLO (Robustez)")
print("="*80)

# Tomar muestras aleatorias para testear robustez
n_samples = 1000
sample_size = int(len(extensions_data) * 0.8)  # 80% de los datos
monte_carlo_results = []

print(f"\n📊 Ejecutando {n_samples} simulaciones con {sample_size} trades cada una...")

for sim in range(n_samples):
    # Muestra aleatoria
    sample_indices = np.random.choice(len(extensions_data), sample_size, replace=True)
    sample_data = [extensions_data[i] for i in sample_indices]
    
    # Evaluar con stop óptimo
    avg_profit, _ = strategy_protective_stop_detailed(sample_data, best_stop)
    monte_carlo_results.append(avg_profit)

# Estadísticas
print(f"\n📊 Resultados Monte Carlo para stop {best_stop*100:.3f}%:")
print(f"   Profit promedio:      {np.mean(monte_carlo_results):>8.4f}%")
print(f"   Desviación estándar:  {np.std(monte_carlo_results):>8.4f}%")
print(f"   Mínimo:               {np.min(monte_carlo_results):>8.4f}%")
print(f"   Máximo:               {np.max(monte_carlo_results):>8.4f}%")
print(f"   Intervalo 95% CI:     [{np.percentile(monte_carlo_results, 2.5):>7.4f}%, {np.percentile(monte_carlo_results, 97.5):>7.4f}%]")

# Probabilidad de mejora
baseline_profits = [np.mean([ext['final_profit'] for ext in sample_data]) for _ in range(100)]
prob_improvement = sum(mc > bl for mc, bl in zip(monte_carlo_results[:100], baseline_profits)) / 100
print(f"   Prob. mejora vs baseline: {prob_improvement*100:>5.1f}%")

# ==================== COMPARACIÓN CON OTRAS ESTRATEGIAS ====================
print("\n" + "="*80)
print("🏆 COMPARACIÓN CON ESTRATEGIAS ALTERNATIVAS")
print("="*80)

# Definir estrategias alternativas
strategies = [
    ('Baseline (actual)', lambda exts: np.mean([ext['final_profit'] for ext in exts])),
    ('Breakeven inmediato', lambda exts: 0.0),
    ('Profit Target 0.10%', lambda exts: strategy_protective_stop_detailed(exts, 0.0010)[0]),
    ('Profit Target 0.20%', lambda exts: strategy_protective_stop_detailed(exts, 0.0020)[0]),
    (f'Óptimo encontrado ({best_stop*100:.3f}%)', lambda exts: strategy_protective_stop_detailed(exts, best_stop)[0]),
    ('Aggressive (0.50%)', lambda exts: strategy_protective_stop_detailed(exts, 0.0050)[0]),
    ('Conservative (0.05%)', lambda exts: strategy_protective_stop_detailed(exts, 0.0005)[0]),
]

print(f"\n{'Estrategia':<30} {'Avg Profit %':<15} {'Mejora vs Baseline':<20} {'Rank'}")
print("-" * 80)

strategy_results = []
for name, func in strategies:
    profit = func(extensions_data)
    improvement = profit - strategies[0][1](extensions_data)
    strategy_results.append((name, profit, improvement))

# Ordenar
strategy_results.sort(key=lambda x: x[1], reverse=True)

for i, (name, profit, improvement) in enumerate(strategy_results, 1):
    marker = " 🏆" if i == 1 else ""
    print(f"{name:<30} {profit:>13.4f}% {improvement:>+18.4f}% {i:>4}{marker}")

# ==================== RECOMENDACIÓN FINAL ====================
print("\n" + "="*80)
print("💡 RECOMENDACIÓN FINAL")
print("="*80)

optimal_strategy = strategy_results[0]
print(f"\n🎯 ESTRATEGIA RECOMENDADA: {optimal_strategy[0]}")

if optimal_strategy[0].startswith("Óptimo encontrado"):
    print(f"\n📝 PARÁMETROS ÓPTIMOS:")
    print(f"   Protective Stop: {best_stop*100:.3f}%")
    print(f"   Profit esperado: {optimal_strategy[1]:.4f}%")
    print(f"   Mejora vs actual: {optimal_strategy[2]:+.4f}%")
    
    if best_stats['stops_hit'] / len(extensions_data) > 0.5:
        print(f"\n✅ VENTAJAS:")
        print(f"   • Se activa en {best_stats['stops_hit']/len(extensions_data)*100:.1f}% de los trades")
        print(f"   • Cuando activa, mejora {best_stats['improved']/best_stats['stops_hit']*100:.1f}% de las veces")
        print(f"   • Profit garantizado mínimo del {best_stop*100:.3f}%")
    else:
        print(f"\n⚠️  CONSIDERACIONES:")
        print(f"   • Solo se activa en {best_stats['stops_hit']/len(extensions_data)*100:.1f}% de los trades")
        print(f"   • La mayoría del tiempo opera como baseline")
    
    print(f"\n🔄 IMPLEMENTACIÓN:")
    print(f"   Después de partial_tp:")
    print(f"   if max_profit >= {best_stop*100:.3f}%:")
    print(f"       protective_sl = entry_price - {best_stop*100:.3f}%  # Para SHORT")
    print(f"   else:")
    print(f"       mantener_sl_en_breakeven()")

elif optimal_strategy[0] == "Breakeven inmediato":
    print(f"\n📝 CONCLUSIÓN:")
    print(f"   Las extensions no son rentables")
    print(f"   Mejor cerrar inmediatamente en breakeven después del partial TP")
    print(f"   Profit esperado: 0.00% (pero sin riesgos)")

elif optimal_strategy[0] == "Baseline (actual)":
    print(f"\n📝 CONCLUSIÓN:")
    print(f"   Tu estrategia actual es la mejor")
    print(f"   Los protective stops no mejoran significativamente")
    print(f"   Profit actual: {optimal_strategy[1]:.4f}%")

print(f"\n📊 CONFIANZA:")
print(f"   Basado en {len(extensions_data)} extensions históricas")
print(f"   Monte Carlo: {prob_improvement*100:.1f}% de probabilidad de mejora")
print(f"   Sensibilidad: ±0.5% del óptimo cambia profit en ~{abs(strategy_protective_stop_detailed(extensions_data, best_stop-0.005)[0] - best_avg):.4f}%")

print("\n" + "="*80)
print("🔚 Análisis completado")
print("="*80)

# Guardar resultados
output_df = pd.DataFrame({
    'optimal_stop_pct': [best_stop*100],
    'optimal_avg_profit': [best_avg],
    'baseline_profit': [np.mean([ext['final_profit'] for ext in extensions_data])],
    'improvement': [best_avg - np.mean([ext['final_profit'] for ext in extensions_data])],
    'n_extensions': [len(extensions_data)],
    'stops_hit': [best_stats['stops_hit']],
    'improve_rate': [best_stats['improved']/best_stats['stops_hit'] if best_stats['stops_hit'] > 0 else 0],
    'analysis_date': [datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
})

output_df.to_csv(f'protective_stop_analysis_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv', index=False)
print(f"\n📁 Resultados guardados en CSV")