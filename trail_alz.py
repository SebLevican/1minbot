"""
Encuentra el mejor trailing stop usando datos reales
"""

import pandas as pd
import numpy as np


base_trades_csv = '/home/seba/Documents/btc/backtest/backtest_results/trades_20251227_112230.csv'
base_df_parquet = '/home/seba/Documents/btc/backtest/backtest_results/backtest_full_20251227_112230.parquet'

# ==================== CARGAR DATOS ====================
trades_df = pd.read_csv(base_trades_csv)
candles_df = pd.read_parquet(base_df_parquet)

print("="*70)
print("🔍 OPTIMIZACIÓN DE TRAILING STOP")
print("="*70)

# ==================== IDENTIFICAR EXTENSIONES ====================
# Agrupar trades por entry_index
grouped = trades_df.groupby('entry_index')

extensions_data = []

for entry_idx, group in grouped:
    # Debe tener partial_tp y partial_close
    has_partial_tp = (group['exit_reason'] == 'partial_tp').any()
    has_partial_close = (group['exit_reason'] == 'partial_close').any()
    
    if not (has_partial_tp and has_partial_close):
        continue
    
    group = group.sort_values('exit_index')
    
    partial_tp_trade = group[group['exit_reason'] == 'partial_tp'].iloc[0]
    partial_close_trade = group[group['exit_reason'] == 'partial_close'].iloc[0]
    
    entry_price = partial_tp_trade['entry_price']
    direction = partial_tp_trade['direction']
    
    partial_tp_idx = int(partial_tp_trade['exit_index'])
    partial_close_idx = int(partial_close_trade['exit_index'])
    
    # Velas de la extensión
    extension_candles = candles_df.iloc[partial_tp_idx:partial_close_idx + 1].copy()
    
    if len(extension_candles) < 2:
        continue
    
    extension_start_price = extension_candles.iloc[0]['close']
    
    # Calcular profit minuto a minuto
    max_profit = -np.inf
    max_profit_idx = 0
    min_low = np.inf  # Para SHORT
    profits = []
    lows = []
    highs = []
    
    for i, (idx, row) in enumerate(extension_candles.iterrows()):
        current_price = row['close']
        
        if direction == 'SHORT':
            profit = (extension_start_price - current_price) / extension_start_price * 100
            lows.append(row['low'])
            highs.append(row['high'])
        else:
            profit = (current_price - extension_start_price) / extension_start_price * 100
        
        profits.append(profit)
        
        if profit > max_profit:
            max_profit = profit
            max_profit_idx = i
    
    final_profit = profits[-1]
    extension_pnl = partial_close_trade['pnl_pct'] * 100
    
    extensions_data.append({
        'entry_index': entry_idx,
        'duration': len(extension_candles),
        'max_profit': max_profit,
        'final_profit': final_profit,
        'extension_pnl': extension_pnl,
        'time_to_peak': max_profit_idx,
        'direction': direction,
        'profits': profits,
        'lows': lows if direction == 'SHORT' else [],
        'highs': highs if direction == 'SHORT' else []
    })

ext_df = pd.DataFrame(extensions_data)

print(f"\n✅ Extensiones analizadas: {len(ext_df)}")
print(f"   Max profit promedio: {ext_df['max_profit'].mean():.3f}%")
print(f"   Final profit promedio: {ext_df['final_profit'].mean():.3f}%")
print(f"   Actual P&L (CSV): {ext_df['extension_pnl'].mean():.3f}%")

# ==================== SIMULAR TRAILING STOPS ====================
print("\n" + "="*70)
print("🧪 SIMULANDO DIFERENTES TRAILING STOPS")
print("="*70)

def simulate_trailing_stop(row, trailing_pct, lookback=10):
    """
    Simula trailing stop en un trade real
    
    Para SHORT:
    - Sigue el mínimo de las últimas X velas
    - SL = min_low * (1 + trailing_pct)
    - Cierra si high >= SL
    """
    
    if row['direction'] != 'SHORT':
        return None
    
    profits = row['profits']
    lows = row['lows']
    highs = row['highs']
    
    # Convertir a listas si no lo son
    if not isinstance(profits, list):
        return None
    if not isinstance(lows, list):
        return None
    if not isinstance(highs, list):
        return None
    
    max_profit_achieved = -np.inf
    
    for i in range(len(profits)):
        current_profit = profits[i]
        
        # Actualizar max
        if current_profit > max_profit_achieved:
            max_profit_achieved = current_profit
        
        # Trailing stop: desde el mínimo de últimas X velas
        start_idx = max(0, i - lookback + 1)  # ← FIX: +1 para incluir vela actual
        
        # ← FIX: Asegurar que son índices enteros
        start_idx = int(start_idx)
        end_idx = int(i + 1)
        
        # Obtener ventana de lows
        low_window = lows[start_idx:end_idx]
        
        if len(low_window) == 0:
            continue
        
        min_low_window = min(low_window)
        
        # SL = min_low * (1 + trailing_pct)
        trailing_sl_price = min_low_window * (1 + trailing_pct / 100)
        
        # Verificar si tocó el SL
        current_high = highs[i]
        
        # Si high >= trailing_sl, cierra
        if current_high >= trailing_sl_price:
            return current_profit
    
    # Nunca tocó trailing, llegó al final
    return profits[-1]


# ==================== SIMULAR TRAILING STOPS ====================
print("\n" + "="*70)
print("🧪 SIMULANDO DIFERENTES TRAILING STOPS")
print("="*70)

# Probar diferentes configuraciones
trailing_configs = []

print("\nProbando configuraciones...")

# Trailing percentages
for trail_pct in [3, 5, 7, 10, 15, 20, 25, 30, 40, 50]:
    # Lookback periods
    for lookback in [5, 10, 15, 20]:
        
        exits = []
        for idx, row in ext_df.iterrows():
            if row['direction'] == 'SHORT':
                try:
                    exit_profit = simulate_trailing_stop(row, trail_pct, lookback)
                    if exit_profit is not None:
                        exits.append(exit_profit)
                except Exception as e:
                    # Skip problematic trades
                    continue
        
        if len(exits) > 0:
            avg_profit = np.mean(exits)
            
            trailing_configs.append({
                'trailing_pct': trail_pct,
                'lookback': lookback,
                'avg_profit': avg_profit,
                'trades': len(exits)
            })
            
            print(f"   Trail {trail_pct:>2}%, Lookback {lookback:>2}: {avg_profit:.3f}% ({len(exits)} trades)")

if len(trailing_configs) == 0:
    print("\n❌ No se pudieron simular trailing stops")
    print("   Verifica que ext_df tenga datos correctos")
    exit()

# Ordenar por avg_profit
trailing_configs_df = pd.DataFrame(trailing_configs)
trailing_configs_df = trailing_configs_df.sort_values('avg_profit', ascending=False)

print(f"\n🏆 TOP 10 CONFIGURACIONES:")
print(f"{'Trailing %':<12} {'Lookback':<10} {'Avg Profit':<12} {'Trades':<10}")
print("-" * 50)

for idx, row in trailing_configs_df.head(10).iterrows():
    print(f"{row['trailing_pct']:<12.0f} {row['lookback']:<10.0f} {row['avg_profit']:<12.3f}% {row['trades']:<10.0f}")

best_config = trailing_configs_df.iloc[0]

print(f"\n✅ MEJOR CONFIGURACIÓN:")
print(f"   Trailing: {best_config['trailing_pct']:.0f}%")
print(f"   Lookback: {best_config['lookback']:.0f} velas")
print(f"   Avg Profit: {best_config['avg_profit']:.3f}%")

# ==================== COMPARAR CON ACTUAL ====================
print("\n" + "="*70)
print("📊 COMPARACIÓN")
print("="*70)

actual_avg = ext_df['final_profit'].mean()
best_avg = best_config['avg_profit']
improvement = best_avg - actual_avg

print(f"\nTu trailing actual: {actual_avg:.3f}%")
print(f"Mejor trailing: {best_avg:.3f}%")
print(f"Mejora: {improvement:+.3f}%")

if improvement > 0.05:
    print(f"\n✅ VALE LA PENA CAMBIAR")
    print(f"   Mejora significativa: {improvement:.3f}%")
elif improvement > 0:
    print(f"\n👌 MEJORA MARGINAL")
    print(f"   Mejora pequeña: {improvement:.3f}%")
else:
    print(f"\n✅ TU TRAILING YA ESTÁ OPTIMIZADO")
    print(f"   No hay mejora significativa")

# ==================== ANÁLISIS ADICIONAL ====================
print("\n" + "="*70)
print("📈 ANÁLISIS POR TRAILING %")
print("="*70)

# Agrupar por trailing_pct
summary = trailing_configs_df.groupby('trailing_pct').agg({
    'avg_profit': 'max',
    'lookback': 'first'
}).reset_index()

summary = summary.sort_values('avg_profit', ascending=False)

print(f"\n{'Trailing %':<15} {'Mejor Lookback':<20} {'Avg Profit':<15}")
print("-" * 50)

for idx, row in summary.iterrows():
    marker = " ← MEJOR" if abs(row['avg_profit'] - best_avg) < 0.001 else ""
    print(f"{row['trailing_pct']:<15.0f} {row['lookback']:<20.0f} {row['avg_profit']:<15.3f}%{marker}")

# ==================== DISTRIBUCIÓN DE RESULTADOS ====================
print("\n" + "="*70)
print("📊 IMPACTO EN DIFERENTES TIPOS DE TRADES")
print("="*70)

# Simular con mejor config
best_trail = best_config['trailing_pct']
best_lookback = int(best_config['lookback'])

improved_trades = 0
worsened_trades = 0
unchanged_trades = 0
total_improvement = 0

for idx, row in ext_df.iterrows():
    if row['direction'] == 'SHORT':
        try:
            optimized_profit = simulate_trailing_stop(row, best_trail, best_lookback)
            if optimized_profit is None:
                continue
                
            actual_profit = row['final_profit']
            
            diff = optimized_profit - actual_profit
            total_improvement += diff
            
            if diff > 0.01:  # Mejora > 0.01%
                improved_trades += 1
            elif diff < -0.01:  # Empeora > 0.01%
                worsened_trades += 1
            else:
                unchanged_trades += 1
        except:
            continue

print(f"\nCon trailing optimizado:")
print(f"   Mejoran: {improved_trades} trades")
print(f"   Empeoran: {worsened_trades} trades")
print(f"   Sin cambio: {unchanged_trades} trades")
print(f"\n   Mejora total: {total_improvement:.3f}%")
print(f"   Mejora por trade: {total_improvement/len(ext_df):.3f}%")

# ==================== RECOMENDACIÓN FINAL ====================
print("\n" + "="*70)
print("💡 RECOMENDACIÓN FINAL")
print("="*70)

print(f"\n📌 Tu trailing actual:")
print(f"   Resultado: {actual_avg:.3f}%")

print(f"\n🎯 Trailing óptimo encontrado:")
print(f"   Trailing: {best_trail:.0f}%")
print(f"   Lookback: {best_lookback:.0f} velas")
print(f"   Resultado: {best_avg:.3f}%")
print(f"   Mejora: {improvement:+.3f}%")

print(f"\n🔧 Implementación en tu código (SHORT):")



# Exportar
trailing_configs_df.to_csv('trailing_optimization.csv', index=False)
print(f"\n💾 Resultados: trailing_optimization.csv")

print("\n" + "="*70)
# Probar diferentes configuraciones
trailing_configs = []

# Trailing percentages
for trail_pct in [3, 5, 7, 10, 15, 20, 25, 30, 40, 50]:
    # Lookback periods
    for lookback in [5, 10, 15, 20]:
        
        exits = []
        for idx, row in ext_df.iterrows():
            if row['direction'] == 'SHORT':
                exit_profit = simulate_trailing_stop(row, trail_pct, lookback)
                if exit_profit is not None:
                    exits.append(exit_profit)
        
        if len(exits) > 0:
            avg_profit = np.mean(exits)
            
            trailing_configs.append({
                'trailing_pct': trail_pct,
                'lookback': lookback,
                'avg_profit': avg_profit,
                'trades': len(exits)
            })

# Ordenar por avg_profit
trailing_configs_df = pd.DataFrame(trailing_configs)
trailing_configs_df = trailing_configs_df.sort_values('avg_profit', ascending=False)

print(f"\n🏆 TOP 10 CONFIGURACIONES:")
print(f"{'Trailing %':<12} {'Lookback':<10} {'Avg Profit':<12} {'Trades':<10}")
print("-" * 50)

for idx, row in trailing_configs_df.head(10).iterrows():
    print(f"{row['trailing_pct']:<12.0f} {row['lookback']:<10.0f} {row['avg_profit']:<12.3f}% {row['trades']:<10.0f}")

best_config = trailing_configs_df.iloc[0]

print(f"\n✅ MEJOR CONFIGURACIÓN:")
print(f"   Trailing: {best_config['trailing_pct']:.0f}%")
print(f"   Lookback: {best_config['lookback']:.0f} velas")
print(f"   Avg Profit: {best_config['avg_profit']:.3f}%")

# ==================== COMPARAR CON ACTUAL ====================
print("\n" + "="*70)
print("📊 COMPARACIÓN")
print("="*70)

actual_avg = ext_df['final_profit'].mean()
best_avg = best_config['avg_profit']
improvement = best_avg - actual_avg

print(f"\nTu trailing actual: {actual_avg:.3f}%")
print(f"Mejor trailing: {best_avg:.3f}%")
print(f"Mejora: {improvement:+.3f}%")

if improvement > 0.05:
    print(f"\n✅ VALE LA PENA CAMBIAR")
    print(f"   Mejora significativa: {improvement:.3f}%")
elif improvement > 0:
    print(f"\n👌 MEJORA MARGINAL")
    print(f"   Mejora pequeña: {improvement:.3f}%")
else:
    print(f"\n✅ TU TRAILING YA ESTÁ OPTIMIZADO")
    print(f"   No hay mejora significativa")

# ==================== ANÁLISIS ADICIONAL ====================
print("\n" + "="*70)
print("📈 ANÁLISIS POR TRAILING %")
print("="*70)

# Agrupar por trailing_pct, promediar lookback
summary = trailing_configs_df.groupby('trailing_pct').agg({
    'avg_profit': 'max',
    'lookback': lambda x: x[trailing_configs_df.groupby('trailing_pct')['avg_profit'].idxmax()[x.name]]
}).reset_index()

print(f"\n{'Trailing %':<15} {'Mejor Lookback':<20} {'Avg Profit':<15}")
print("-" * 50)

for idx, row in summary.iterrows():
    marker = " ← MEJOR" if row['avg_profit'] == best_avg else ""
    print(f"{row['trailing_pct']:<15.0f} {row['lookback']:<20.0f} {row['avg_profit']:<15.3f}%{marker}")

# ==================== DISTRIBUCIÓN DE RESULTADOS ====================
print("\n" + "="*70)
print("📊 IMPACTO EN DIFERENTES TIPOS DE TRADES")
print("="*70)

# Simular con mejor config
best_trail = best_config['trailing_pct']
best_lookback = best_config['lookback']

improved_trades = 0
worsened_trades = 0
total_improvement = 0

for idx, row in ext_df.iterrows():
    if row['direction'] == 'SHORT':
        optimized_profit = simulate_trailing_stop(row, best_trail, best_lookback)
        actual_profit = row['final_profit']
        
        diff = optimized_profit - actual_profit
        total_improvement += diff
        
        if diff > 0:
            improved_trades += 1
        elif diff < 0:
            worsened_trades += 1

print(f"\nCon trailing optimizado:")
print(f"   Mejoran: {improved_trades} trades")
print(f"   Empeoran: {worsened_trades} trades")
print(f"   Sin cambio: {len(ext_df) - improved_trades - worsened_trades}")
print(f"\n   Mejora total: {total_improvement:.3f}%")

# ==================== RECOMENDACIÓN FINAL ====================
print("\n" + "="*70)
print("💡 RECOMENDACIÓN FINAL")
print("="*70)

print(f"\n📌 Tu trailing actual:")
print(f"   Trailing: ~30% (estimado del análisis anterior)")
print(f"   Lookback: ~10 velas")
print(f"   Resultado: {actual_avg:.3f}%")

print(f"\n🎯 Trailing óptimo encontrado:")
print(f"   Trailing: {best_trail:.0f}%")
print(f"   Lookback: {best_lookback:.0f} velas")
print(f"   Resultado: {best_avg:.3f}%")
print(f"   Mejora: {improvement:+.3f}%")

print(f"\n🔧 Implementación en tu código:")
print(f"   TRAILING_PERCENTAGE = {best_trail / 100:.3f}  # {best_trail:.0f}%")
print(f"   lookback_period = {best_lookback:.0f}")

# Exportar
trailing_configs_df.to_csv('trailing_optimization.csv', index=False)
print(f"\n💾 Resultados: trailing_optimization.csv")

print("\n" + "="*70)