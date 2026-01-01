"""
Compara resultados de backtest CON y SIN SL Detector - VERSIÓN CORREGIDA
"""

import pandas as pd
import numpy as np

# ==================== CONFIGURACIÓN ====================
base_csv = '/home/seba/Documents/btc/backtest/backtest_results/trades_20251227_083911.csv'  # SIN SL Detector
sl_detector_csv = '/home/seba/Documents/btc/backtest/backtest_results/trades_20251227_080210.csv'  # CON SL Detector


# ==================== CARGAR DATOS ====================
print("="*70)
print("📊 COMPARACIÓN: Entry Model vs Entry + SL Detector")
print("="*70)

df_base = pd.read_csv(base_csv)
df_sl = pd.read_csv(sl_detector_csv)

print(f"\n📂 Datos cargados:")
print(f"   Base (solo Entry): {len(df_base)} trades")
print(f"   Con SL Detector: {len(df_sl)} trades")

# ==================== ANÁLISIS GENERAL ====================
def analyze_backtest(df, name):
    """Analiza métricas de un backtest"""
    
    total = len(df)
    tp_trades = df[df['exit_reason'].isin(['partial_tp'])].copy()
    sl_trades = df[df['exit_reason'] == 'stop_loss'].copy()
    early_trades = df[df['exit_reason'] == 'early_exit'].copy()
    partial_close = df[df['exit_reason'] == 'partial_close'].copy()
    
    win_rate = len(tp_trades) / total * 100 if total > 0 else 0
    avg_pnl = df['pnl_pct'].mean() * 100
    total_pnl = df['pnl_pct'].sum() * 100
    
    avg_tp = tp_trades['pnl_pct'].mean() * 100 if len(tp_trades) > 0 else 0
    avg_sl = sl_trades['pnl_pct'].mean() * 100 if len(sl_trades) > 0 else 0
    avg_early = early_trades['pnl_pct'].mean() * 100 if len(early_trades) > 0 else 0
    
    return {
        'name': name,
        'total_trades': total,
        'partial_tp': len(tp_trades),
        'stop_loss': len(sl_trades),
        'early_exit': len(early_trades),
        'partial_close': len(partial_close),
        'win_rate': win_rate,
        'avg_pnl': avg_pnl,
        'total_pnl': total_pnl,
        'avg_tp_pnl': avg_tp,
        'avg_sl_pnl': avg_sl,
        'avg_early_pnl': avg_early
    }

base_metrics = analyze_backtest(df_base, "Base (Entry)")
sl_metrics = analyze_backtest(df_sl, "Con SL Detector")

print("\n" + "="*70)
print("📈 MÉTRICAS GENERALES")
print("="*70)

metrics_to_show = [
    ('Total Trades', 'total_trades', ''),
    ('Win Rate', 'win_rate', '%'),
    ('P&L Promedio', 'avg_pnl', '%'),
    ('P&L Total', 'total_pnl', '%'),
    ('', '', ''),
    ('Partial TP', 'partial_tp', ''),
    ('Stop Loss', 'stop_loss', ''),
    ('Early Exit', 'early_exit', ''),
    ('Partial Close', 'partial_close', ''),
    ('', '', ''),
    ('Avg TP P&L', 'avg_tp_pnl', '%'),
    ('Avg SL P&L', 'avg_sl_pnl', '%'),
    ('Avg Early P&L', 'avg_early_pnl', '%'),
]

print(f"\n{'Métrica':<20} {'Base':<15} {'Con SL Detector':<15} {'Diferencia':<15}")
print("-" * 70)

for label, key, unit in metrics_to_show:
    if label == '':
        print()
        continue
    
    base_val = base_metrics.get(key, 0)
    sl_val = sl_metrics.get(key, 0)
    diff = sl_val - base_val
    
    if unit == '%':
        print(f"{label:<20} {base_val:>8.2f}{unit:<6} {sl_val:>8.2f}{unit:<6} {diff:>+8.2f}{unit}")
    else:
        print(f"{label:<20} {base_val:>8.0f}{unit:<6} {sl_val:>8.0f}{unit:<6} {diff:>+8.0f}{unit}")

# ==================== ANÁLISIS TRADE-BY-TRADE (CORREGIDO) ====================
print("\n" + "="*70)
print("🔍 ANÁLISIS TRADE-BY-TRADE (MATCHING POR ENTRY_INDEX)")
print("="*70)

# ========== USAR SOLO ENTRY_INDEX PARA MATCHING ==========
# Agrupar por entry_index (puede haber partial_tp + partial_close con mismo entry)
df_base_grouped = df_base.groupby('entry_index').agg({
    'exit_reason': lambda x: list(x),
    'pnl_pct': 'sum',  # Sumar PnL de partial
    'exit_index': 'last'
}).reset_index()

df_sl_grouped = df_sl.groupby('entry_index').agg({
    'exit_reason': lambda x: list(x),
    'pnl_pct': 'sum',
    'exit_index': 'last'
}).reset_index()

# Indexar por entry_index
df_base_indexed = df_base_grouped.set_index('entry_index')
df_sl_indexed = df_sl_grouped.set_index('entry_index')

# Encontrar trades comunes
common_entries = df_base_indexed.index.intersection(df_sl_indexed.index)

print(f"\nTrades comunes (por entry_index): {len(common_entries)}")

if len(common_entries) == 0:
    print("⚠️ No hay trades comunes")
else:
    comparisons = []
    
    for entry_idx in common_entries:
        base_trade = df_base_indexed.loc[entry_idx]
        sl_trade = df_sl_indexed.loc[entry_idx]
        
        # Extraer exit_reasons (pueden ser listas)
        base_exits = base_trade['exit_reason'] if isinstance(base_trade['exit_reason'], list) else [base_trade['exit_reason']]
        sl_exits = sl_trade['exit_reason'] if isinstance(sl_trade['exit_reason'], list) else [sl_trade['exit_reason']]
        
        # Determinar tipo principal de exit
        def get_main_exit(exit_list):
            if 'early_exit' in exit_list:
                return 'early_exit'
            elif 'stop_loss' in exit_list:
                return 'stop_loss'
            elif 'partial_tp' in exit_list:
                return 'partial_tp'
            elif 'partial_close' in exit_list:
                return 'partial_close'
            else:
                return exit_list[0] if exit_list else 'unknown'
        
        base_main_exit = get_main_exit(base_exits)
        sl_main_exit = get_main_exit(sl_exits)
        
        base_pnl = base_trade['pnl_pct'] * 100
        sl_pnl = sl_trade['pnl_pct'] * 100
        
        pnl_diff = sl_pnl - base_pnl
        
        comparisons.append({
            'entry_index': entry_idx,
            'base_exit': base_main_exit,
            'sl_exit': sl_main_exit,
            'base_pnl': base_pnl,
            'sl_pnl': sl_pnl,
            'pnl_diff': pnl_diff,
            'changed': base_main_exit != sl_main_exit
        })
    
    comp_df = pd.DataFrame(comparisons)
    
    # ========== ESTADÍSTICAS DE CAMBIOS ==========
    changed_trades = comp_df[comp_df['changed'] == True]
    unchanged_trades = comp_df[comp_df['changed'] == False]
    
    print(f"\n📊 Cambios en exit_reason:")
    print(f"   Trades sin cambio: {len(unchanged_trades)} ({len(unchanged_trades)/len(comp_df)*100:.1f}%)")
    print(f"   Trades cambiados: {len(changed_trades)} ({len(changed_trades)/len(comp_df)*100:.1f}%)")
    
    # ========== ANALIZAR QUÉ CAMBIÓ ==========
    if len(changed_trades) > 0:
        print(f"\n🔄 Tipos de cambio:")
        
        # SL → Early Exit
        sl_to_early = changed_trades[
            (changed_trades['base_exit'] == 'stop_loss') & 
            (changed_trades['sl_exit'] == 'early_exit')
        ]
        
        # TP → Early Exit
        tp_to_early = changed_trades[
            (changed_trades['base_exit'].isin(['partial_tp', 'partial_close'])) & 
            (changed_trades['sl_exit'] == 'early_exit')
        ]
        
        # Otros
        other_changes = changed_trades[
            ~changed_trades.index.isin(sl_to_early.index.union(tp_to_early.index))
        ]
        
        print(f"\n   ✅ SL → Early Exit: {len(sl_to_early)} trades")
        if len(sl_to_early) > 0:
            avg_base = sl_to_early['base_pnl'].mean()
            avg_sl = sl_to_early['sl_pnl'].mean()
            improvement = avg_sl - avg_base
            total_improvement = sl_to_early['pnl_diff'].sum()
            
            print(f"      P&L antes (SL): {avg_base:.3f}%")
            print(f"      P&L después (Early): {avg_sl:.3f}%")
            print(f"      Mejora por trade: {improvement:.3f}%")
            print(f"      Ahorro total: {total_improvement:.3f}%")
        
        print(f"\n   ❌ TP → Early Exit: {len(tp_to_early)} trades (falsos positivos)")
        if len(tp_to_early) > 0:
            avg_base = tp_to_early['base_pnl'].mean()
            avg_sl = tp_to_early['sl_pnl'].mean()
            loss = avg_sl - avg_base
            total_loss = tp_to_early['pnl_diff'].sum()
            
            print(f"      P&L antes (TP): {avg_base:.3f}%")
            print(f"      P&L después (Early): {avg_sl:.3f}%")
            print(f"      Pérdida por trade: {loss:.3f}%")
            print(f"      Pérdida total: {total_loss:.3f}%")
        
        if len(other_changes) > 0:
            print(f"\n   ⚙️ Otros cambios: {len(other_changes)} trades")
            for idx, row in other_changes.iterrows():
                print(f"      {row['base_exit']} → {row['sl_exit']}: {row['pnl_diff']:.3f}%")
    
    # ========== IMPACTO NETO ==========
    print("\n" + "="*70)
    print("💰 IMPACTO NETO DEL SL DETECTOR")
    print("="*70)
    
    total_pnl_base = comp_df['base_pnl'].sum()
    total_pnl_sl = comp_df['sl_pnl'].sum()
    net_improvement = total_pnl_sl - total_pnl_base
    
    avg_pnl_base = comp_df['base_pnl'].mean()
    avg_pnl_sl = comp_df['sl_pnl'].mean()
    avg_improvement = avg_pnl_sl - avg_pnl_base
    
    print(f"\n📈 P&L Total:")
    print(f"   Base: {total_pnl_base:.2f}%")
    print(f"   Con SL Detector: {total_pnl_sl:.2f}%")
    print(f"   Mejora neta: {net_improvement:+.2f}%")
    
    print(f"\n📉 P&L Promedio por trade:")
    print(f"   Base: {avg_pnl_base:.3f}%")
    print(f"   Con SL Detector: {avg_pnl_sl:.3f}%")
    print(f"   Mejora: {avg_improvement:+.3f}%")
    
    if total_pnl_base != 0:
        improvement_pct = (net_improvement / abs(total_pnl_base) * 100)
        print(f"\n🎯 Mejora relativa: {improvement_pct:+.1f}%")
    
    # ========== VEREDICTO ==========
    print("\n" + "="*70)
    print("🏆 VEREDICTO")
    print("="*70)
    
    if net_improvement > 0:
        print(f"\n✅ EL SL DETECTOR MEJORA EL BACKTEST")
        print(f"   Mejora total: {net_improvement:.2f}%")
        print(f"   Mejora por trade: {avg_improvement:.3f}%")
        
        if len(sl_to_early) > 0 and len(tp_to_early) > 0:
            ratio = len(sl_to_early) / len(tp_to_early)
            print(f"   Ratio SL evitados / TP perdidos: {ratio:.2f}")
            
            if ratio > 2:
                print(f"   👍 Excelente ratio")
            elif ratio > 1:
                print(f"   👌 Buen ratio")
            else:
                print(f"   ⚠️ Ratio bajo")
    else:
        print(f"\n❌ EL SL DETECTOR EMPEORA EL BACKTEST")
        print(f"   Pérdida: {net_improvement:.2f}%")
        print(f"\n   💡 NO usar SL Detector")
    
    # Exportar
    output_file = 'comparison_sl_detector_corrected.csv'
    comp_df.to_csv(output_file, index=False)
    print(f"\n💾 Análisis guardado: {output_file}")

print("\n" + "="*70)