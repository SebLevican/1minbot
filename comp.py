"""
Análisis SL Detector - Usando backtest_full.parquet + trades.csv
"""

import pandas as pd
import numpy as np

# ==================== CONFIGURACIÓN ====================
# Sin SL Detector

# Con SL Detector
sl_trades_csv = '/home/seba/Documents/btc/backtest/backtest_results/trades_20251227_112853.csv'
sl_df_parquet = '/home/seba/Documents/btc/backtest/backtest_results/backtest_full_20251227_112853.parquet'

# ==================== CARGAR DATOS ====================
print("="*70)
print("📊 ANÁLISIS SL DETECTOR - Detallado")
print("="*70)

base_trades = pd.read_csv(base_trades_csv)
base_df = pd.read_parquet(base_df_parquet)

sl_trades = pd.read_csv(sl_trades_csv)
sl_df = pd.read_parquet(sl_df_parquet)

print(f"\n📂 Datos cargados:")
print(f"   Base: {len(base_trades)} trades, {len(base_df)} velas")
print(f"   Con SL: {len(sl_trades)} trades, {len(sl_df)} velas")

# ==================== ANÁLISIS GENERAL ====================
def analyze_trades(trades_df, name):
    """Analiza trades CSV"""
    
    total = len(trades_df)
    
    # Contar por exit_reason
    exit_counts = trades_df['exit_reason'].value_counts()
    
    tp = exit_counts.get('partial_tp', 0)
    sl = exit_counts.get('stop_loss', 0)
    early = exit_counts.get('early_exit', 0)
    partial_close = exit_counts.get('partial_close', 0)
    
    # P&L
    avg_pnl = trades_df['pnl_pct'].mean() * 100
    total_pnl = trades_df['pnl_pct'].sum() * 100
    
    # Por tipo
    avg_tp = trades_df[trades_df['exit_reason'] == 'partial_tp']['pnl_pct'].mean() * 100 if tp > 0 else 0
    avg_sl = trades_df[trades_df['exit_reason'] == 'stop_loss']['pnl_pct'].mean() * 100 if sl > 0 else 0
    avg_early = trades_df[trades_df['exit_reason'] == 'early_exit']['pnl_pct'].mean() * 100 if early > 0 else 0
    avg_partial = trades_df[trades_df['exit_reason'] == 'partial_close']['pnl_pct'].mean() * 100 if partial_close > 0 else 0
    
    return {
        'name': name,
        'total': total,
        'partial_tp': tp,
        'stop_loss': sl,
        'early_exit': early,
        'partial_close': partial_close,
        'win_rate': tp / total * 100 if total > 0 else 0,
        'avg_pnl': avg_pnl,
        'total_pnl': total_pnl,
        'avg_tp': avg_tp,
        'avg_sl': avg_sl,
        'avg_early': avg_early,
        'avg_partial': avg_partial
    }

base_stats = analyze_trades(base_trades, "Base")
sl_stats = analyze_trades(sl_trades, "SL Detector")

print("\n" + "="*70)
print("📊 RESUMEN GENERAL")
print("="*70)

print(f"\n{'Métrica':<25} {'Base':<15} {'SL Detector':<15} {'Diferencia':<15}")
print("-" * 70)

metrics = [
    ('Total Trades', 'total', ''),
    ('Win Rate', 'win_rate', '%'),
    ('P&L Promedio', 'avg_pnl', '%'),
    ('P&L Total', 'total_pnl', '%'),
    ('', '', ''),
    ('Partial TP', 'partial_tp', ''),
    ('Stop Loss', 'stop_loss', ''),
    ('Early Exit', 'early_exit', ''),
    ('Partial Close', 'partial_close', ''),
    ('', '', ''),
    ('Avg TP P&L', 'avg_tp', '%'),
    ('Avg SL P&L', 'avg_sl', '%'),
    ('Avg Early P&L', 'avg_early', '%'),
    ('Avg Partial P&L', 'avg_partial', '%'),
]

for label, key, unit in metrics:
    if label == '':
        print()
        continue
    
    base_val = base_stats.get(key, 0)
    sl_val = sl_stats.get(key, 0)
    diff = sl_val - base_val
    
    if unit == '%':
        print(f"{label:<25} {base_val:>8.2f}{unit:<6} {sl_val:>8.2f}{unit:<6} {diff:>+8.2f}{unit}")
    else:
        print(f"{label:<25} {base_val:>8.0f}{unit:<6} {sl_val:>8.0f}{unit:<6} {diff:>+8.0f}{unit}")

# ==================== ANALIZAR EARLY EXITS ====================
print("\n" + "="*70)
print("🔍 ANÁLISIS DE EARLY EXITS")
print("="*70)

# Trades que fueron early_exit en SL pero no en base
sl_early_trades = sl_trades[sl_trades['exit_reason'] == 'early_exit'].copy()

print(f"\nEarly exits en SL Detector: {len(sl_early_trades)}")

if len(sl_early_trades) > 0:
    # Para cada early exit, ver qué hubiera pasado sin SL Detector
    early_analysis = []
    
    for idx, early_trade in sl_early_trades.iterrows():
        entry_idx = early_trade['entry_index']
        
        # Buscar el mismo trade en base (por entry_index)
        base_same_entry = base_trades[base_trades['entry_index'] == entry_idx]
        
        if len(base_same_entry) == 0:
            continue
        
        # Puede haber partial_tp + partial_close
        base_exit_reasons = base_same_entry['exit_reason'].values
        base_total_pnl = base_same_entry['pnl_pct'].sum() * 100
        
        # Determinar exit principal en base
        if 'stop_loss' in base_exit_reasons:
            base_main_exit = 'stop_loss'
        elif 'partial_tp' in base_exit_reasons:
            base_main_exit = 'partial_tp'
        else:
            base_main_exit = base_exit_reasons[0]
        
        early_pnl = early_trade['pnl_pct'] * 100
        pnl_diff = early_pnl - base_total_pnl
        
        early_analysis.append({
            'entry_index': entry_idx,
            'base_exit': base_main_exit,
            'base_pnl': base_total_pnl,
            'early_pnl': early_pnl,
            'pnl_diff': pnl_diff,
            'saved_from_sl': base_main_exit == 'stop_loss'
        })
    
    early_df = pd.DataFrame(early_analysis)
    
    if len(early_df) > 0:
        # SL → Early (BUENOS)
        saved_from_sl = early_df[early_df['saved_from_sl'] == True]
        
        # TP → Early (MALOS - falsos positivos)
        killed_tp = early_df[early_df['saved_from_sl'] == False]
        
        print(f"\n✅ SL → Early Exit: {len(saved_from_sl)} trades (CORRECTOS)")
        if len(saved_from_sl) > 0:
            avg_base = saved_from_sl['base_pnl'].mean()
            avg_early = saved_from_sl['early_pnl'].mean()
            improvement = avg_early - avg_base
            total_saved = saved_from_sl['pnl_diff'].sum()
            
            print(f"   P&L sin SL Detector (SL): {avg_base:.3f}%")
            print(f"   P&L con SL Detector (Early): {avg_early:.3f}%")
            print(f"   Ahorro por trade: {improvement:.3f}%")
            print(f"   Ahorro total: {total_saved:.3f}%")
        
        print(f"\n❌ TP → Early Exit: {len(killed_tp)} trades (FALSOS POSITIVOS)")
        if len(killed_tp) > 0:
            avg_base = killed_tp['base_pnl'].mean()
            avg_early = killed_tp['early_pnl'].mean()
            loss = avg_early - avg_base
            total_loss = killed_tp['pnl_diff'].sum()
            
            print(f"   P&L sin SL Detector (TP): {avg_base:.3f}%")
            print(f"   P&L con SL Detector (Early): {avg_early:.3f}%")
            print(f"   Pérdida por trade: {loss:.3f}%")
            print(f"   Pérdida total: {total_loss:.3f}%")
        
        # ========== BALANCE ==========
        print("\n" + "="*70)
        print("💰 BALANCE NETO")
        print("="*70)
        
        total_saved = saved_from_sl['pnl_diff'].sum() if len(saved_from_sl) > 0 else 0
        total_lost = killed_tp['pnl_diff'].sum() if len(killed_tp) > 0 else 0
        net_impact = total_saved + total_lost
        
        print(f"\nAhorro (SL evitados): {total_saved:+.3f}%")
        print(f"Costo (TP perdidos): {total_lost:+.3f}%")
        print(f"────────────────────────────────")
        print(f"NETO: {net_impact:+.3f}%")
        
        # Ratio
        if len(killed_tp) > 0:
            ratio = len(saved_from_sl) / len(killed_tp)
            print(f"\nRatio correctos/falsos: {ratio:.2f}")
        
        # ========== VEREDICTO ==========
        print("\n" + "="*70)
        print("🏆 VEREDICTO")
        print("="*70)
        
        if net_impact > 0:
            print(f"\n✅ EL SL DETECTOR FUNCIONA")
            print(f"   Mejora neta: {net_impact:.3f}%")
            print(f"   SL evitados: {len(saved_from_sl)}")
            print(f"   TP perdidos: {len(killed_tp)}")
            
            if ratio > 2:
                print(f"   👍 Excelente ratio ({ratio:.1f}:1)")
            elif ratio > 1:
                print(f"   👌 Buen ratio ({ratio:.1f}:1)")
            else:
                print(f"   ⚠️ Ratio bajo ({ratio:.1f}:1) - revisar threshold")
        else:
            print(f"\n❌ EL SL DETECTOR NO FUNCIONA")
            print(f"   Pérdida neta: {net_impact:.3f}%")
            print(f"   Problema: Mata demasiados winners")
            
            print(f"\n   💡 Posibles soluciones:")
            print(f"   1. Subir threshold (de 0.586 a 0.65-0.70)")
            print(f"   2. Re-entrenar con precision > 0.75")
            print(f"   3. Agregar más features")
            print(f"   4. Desactivar SL Detector")
        
        # ========== ANÁLISIS DE CASOS EXTREMOS ==========
        print("\n" + "="*70)
        print("📋 CASOS EXTREMOS")
        print("="*70)
        
        # Peores falsos positivos
        if len(killed_tp) > 0:
            worst_fps = killed_tp.nsmallest(5, 'pnl_diff')
            print(f"\n❌ Peores falsos positivos (TP que cerró mal):")
            for idx, row in worst_fps.iterrows():
                print(f"   Entry {row['entry_index']}: {row['base_pnl']:.3f}% → {row['early_pnl']:.3f}% (pérdida: {row['pnl_diff']:.3f}%)")
        
        # Mejores aciertos
        if len(saved_from_sl) > 0:
            best_saves = saved_from_sl.nlargest(5, 'pnl_diff')
            print(f"\n✅ Mejores aciertos (SL evitados):")
            for idx, row in best_saves.iterrows():
                print(f"   Entry {row['entry_index']}: {row['base_pnl']:.3f}% → {row['early_pnl']:.3f}% (ahorro: {row['pnl_diff']:.3f}%)")
        
        # ========== EXPORTAR ==========
        early_df.to_csv('early_exit_analysis.csv', index=False)
        print(f"\n💾 Análisis exportado: early_exit_analysis.csv")

print("\n" + "="*70)