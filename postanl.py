# analyze_backtest_detailed.py
"""
Análisis profundo del backtest - Exporta a Markdown
"""

import pandas as pd
import numpy as np
from datetime import datetime

def analyze_backtest_detailed(csv_path, output_md=None):
    """Análisis exhaustivo del backtest"""
    
    df = pd.read_csv(csv_path)
    
    # Si no se especifica output, crear uno automático
    if output_md is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_md = f"backtest_analysis_{timestamp}.md"
    
    # Abrir archivo para escribir
    with open(output_md, 'w', encoding='utf-8') as f:
        
        # Header
        f.write("# 🔍 Análisis Detallado del Backtest\n\n")
        f.write(f"**Fecha:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"**Archivo analizado:** `{csv_path}`\n\n")
        f.write("---\n\n")
        
        # 1. RESUMEN GENERAL
        f.write("## 📊 Resumen General\n\n")
        f.write(f"- **Total trades:** {len(df)}\n")
        f.write(f"- **P&L Total:** {df['pnl_pct'].sum():.4f}%\n")
        f.write(f"- **P&L Promedio:** {df['pnl_pct'].mean():.4f}%\n")
        f.write(f"- **P&L Mediano:** {df['pnl_pct'].median():.4f}%\n\n")
        
        # 2. P&L POR EXIT REASON
        f.write("## 📈 P&L por Razón de Salida\n\n")
        
        for reason in df['exit_reason'].unique():
            subset = df[df['exit_reason'] == reason]
            
            f.write(f"### {reason.replace('_', ' ').title()}\n\n")
            f.write(f"| Métrica | Valor |\n")
            f.write(f"|---------|-------|\n")
            f.write(f"| Count | {len(subset)} ({len(subset)/len(df)*100:.1f}%) |\n")
            f.write(f"| P&L Promedio | {subset['pnl_pct'].mean():.4f}% |\n")
            f.write(f"| P&L Mediano | {subset['pnl_pct'].median():.4f}% |\n")
            f.write(f"| P&L Total | {subset['pnl_pct'].sum():.4f}% |\n")
            f.write(f"| P&L Min | {subset['pnl_pct'].min():.4f}% |\n")
            f.write(f"| P&L Max | {subset['pnl_pct'].max():.4f}% |\n\n")
        
        # 3. ANÁLISIS DE PARTIAL TP
        f.write("## 🎯 Análisis de Partial TP\n\n")
        
        partial_tp = df[df['exit_reason'] == 'partial_tp']
        
        if len(partial_tp) > 0:
            f.write(f"**Total partial_tp:** {len(partial_tp)}\n\n")
            f.write(f"**P&L Promedio:** {partial_tp['pnl_pct'].mean():.4f}%\n\n")
            
            # Distribución
            f.write("### Distribución de P&L\n\n")
            f.write("| Rango | Count | Porcentaje | Avg P&L |\n")
            f.write("|-------|-------|------------|----------|\n")
            
            bins = [-10, -0.01, -0.001, 0, 0.001, 0.01, 0.1, 10]
            labels = ['< -0.01%', '-0.01 a -0.001%', '-0.001 a 0%', '0 a 0.001%', 
                      '0.001 a 0.01%', '0.01 a 0.1%', '> 0.1%']
            
            partial_tp_copy = partial_tp.copy()
            partial_tp_copy['pnl_bin'] = pd.cut(partial_tp_copy['pnl_pct'], bins=bins, labels=labels)
            
            for label in labels:
                count = (partial_tp_copy['pnl_bin'] == label).sum()
                pct = count / len(partial_tp) * 100
                avg_pnl = partial_tp_copy[partial_tp_copy['pnl_bin'] == label]['pnl_pct'].mean()
                if pd.isna(avg_pnl):
                    avg_pnl = 0
                f.write(f"| {label} | {count} | {pct:.1f}% | {avg_pnl:.4f}% |\n")
            
            f.write("\n")
        
        # 4. ANÁLISIS DE PARTIAL CLOSE (TRAILING)
        f.write("## 🔄 Análisis de Partial Close (Trailing Stop)\n\n")
        
        partial_close = df[df['exit_reason'] == 'partial_close']
        
        if len(partial_close) > 0:
            f.write(f"**Total partial_close:** {len(partial_close)}\n\n")
            f.write(f"**P&L Promedio:** {partial_close['pnl_pct'].mean():.4f}%\n\n")
            f.write(f"**P&L Mediano:** {partial_close['pnl_pct'].median():.4f}%\n\n")
            
            # Positivos vs negativos
            positive = (partial_close['pnl_pct'] > 0).sum()
            negative = (partial_close['pnl_pct'] < 0).sum()
            zero = (partial_close['pnl_pct'] == 0).sum()
            
            f.write("### Resultados\n\n")
            f.write(f"- ✅ **Positivos:** {positive} ({positive/len(partial_close)*100:.1f}%)\n")
            f.write(f"- ❌ **Negativos:** {negative} ({negative/len(partial_close)*100:.1f}%)\n")
            f.write(f"- ⚪ **Cero:** {zero} ({zero/len(partial_close)*100:.1f}%)\n\n")
            
            # Distribución
            f.write("### Distribución de P&L\n\n")
            f.write("| Rango | Count | Porcentaje | Avg P&L |\n")
            f.write("|-------|-------|------------|----------|\n")
            
            partial_close_copy = partial_close.copy()
            partial_close_copy['pnl_bin'] = pd.cut(partial_close_copy['pnl_pct'], bins=bins, labels=labels)
            
            for label in labels:
                count = (partial_close_copy['pnl_bin'] == label).sum()
                pct = count / len(partial_close) * 100
                avg_pnl = partial_close_copy[partial_close_copy['pnl_bin'] == label]['pnl_pct'].mean()
                if pd.isna(avg_pnl):
                    avg_pnl = 0
                f.write(f"| {label} | {count} | {pct:.1f}% | {avg_pnl:.4f}% |\n")
            
            f.write("\n")
        
        # 5. ANÁLISIS DE STOP LOSS
        f.write("## ❌ Análisis de Stop Loss\n\n")
        
        stop_loss = df[df['exit_reason'] == 'stop_loss']
        
        if len(stop_loss) > 0:
            f.write(f"**Total stop_loss:** {len(stop_loss)}\n\n")
            f.write(f"**P&L Promedio:** {stop_loss['pnl_pct'].mean():.4f}%\n\n")
            f.write(f"**P&L Mediano:** {stop_loss['pnl_pct'].median():.4f}%\n\n")
            
            # Distribución
            f.write("### Distribución de P&L\n\n")
            f.write("| Rango | Count | Porcentaje |\n")
            f.write("|-------|-------|------------|\n")
            
            sl_bins = [-10, -0.01, -0.005, -0.001, 0, 10]
            sl_labels = ['< -0.01%', '-0.01 a -0.005%', '-0.005 a -0.001%', '-0.001 a 0%', '> 0%']
            
            stop_loss_copy = stop_loss.copy()
            stop_loss_copy['pnl_bin'] = pd.cut(stop_loss_copy['pnl_pct'], bins=sl_bins, labels=sl_labels)
            
            for label in sl_labels:
                count = (stop_loss_copy['pnl_bin'] == label).sum()
                pct = count / len(stop_loss) * 100
                f.write(f"| {label} | {count} | {pct:.1f}% |\n")
            
            f.write("\n")
        
        # 6. ANÁLISIS DE MEJOR PRECIO ALCANZADO
        f.write("## 📈 Análisis de Mejor Precio Alcanzado\n\n")
        
        if 'best_price' in df.columns and 'entry_price' in df.columns:
            # Para SHORT: best_price menor que entry = profit
            df['potential_profit'] = ((df['entry_price'] - df['best_price']) / df['entry_price']) * 100
            df['realized_profit'] = df['pnl_pct']
            df['profit_given_back'] = df['potential_profit'] - df['realized_profit']
            
            f.write(f"**Potencial promedio:** {df['potential_profit'].mean():.4f}%\n\n")
            f.write(f"**Realizado promedio:** {df['realized_profit'].mean():.4f}%\n\n")
            f.write(f"**Devuelto promedio:** {df['profit_given_back'].mean():.4f}%\n\n")
            
            # Por exit reason
            f.write("### Por Exit Reason\n\n")
            f.write("| Exit Reason | Potencial | Realizado | Devuelto |\n")
            f.write("|-------------|-----------|-----------|----------|\n")
            
            for reason in df['exit_reason'].unique():
                subset = df[df['exit_reason'] == reason]
                pot = subset['potential_profit'].mean()
                real = subset['realized_profit'].mean()
                dev = subset['profit_given_back'].mean()
                f.write(f"| {reason} | {pot:.4f}% | {real:.4f}% | {dev:.4f}% |\n")
            
            f.write("\n")
        
        # 7. ANÁLISIS TEMPORAL
        f.write("## ⏱️ Análisis Temporal\n\n")
        
        if 'duration_minutes' in df.columns:
            f.write(f"**Duración promedio:** {df['duration_minutes'].mean():.1f} minutos\n\n")
            f.write(f"**Duración mediana:** {df['duration_minutes'].median():.1f} minutos\n\n")
            
            f.write("### Por Exit Reason\n\n")
            f.write("| Exit Reason | Duración Avg | P&L por minuto |\n")
            f.write("|-------------|--------------|----------------|\n")
            
            for reason in df['exit_reason'].unique():
                subset = df[df['exit_reason'] == reason]
                dur = subset['duration_minutes'].mean()
                pnl_per_min = subset['pnl_pct'].sum() / subset['duration_minutes'].sum()
                f.write(f"| {reason} | {dur:.1f} min | {pnl_per_min:.6f}%/min |\n")
            
            f.write("\n")
        
        # 8. DIAGNÓSTICO FINAL
        f.write("## 🎯 Diagnóstico y Conclusiones\n\n")
        
        # Contribución al P&L
        total_pnl = df['pnl_pct'].sum()
        
        f.write("### Contribución al P&L Total\n\n")
        f.write("| Exit Reason | P&L Total | % del Total |\n")
        f.write("|-------------|-----------|-------------|\n")
        
        for reason in df['exit_reason'].unique():
            reason_pnl = df[df['exit_reason'] == reason]['pnl_pct'].sum()
            pct_contrib = (reason_pnl / total_pnl * 100) if total_pnl != 0 else 0
            f.write(f"| {reason} | {reason_pnl:.4f}% | {pct_contrib:.1f}% |\n")
        
        f.write("\n")
        
        # Problemas identificados
        f.write("### 🔍 Problemas Identificados\n\n")
        
        problems = []
        
        if len(partial_close) > 0 and partial_close['pnl_pct'].mean() < 0:
            problems.append("❌ **partial_close (trailing) tiene P&L NEGATIVO promedio**")
            problems.append("   → El trailing stop está devolviendo MÁS de lo que gana\n")
        
        if len(partial_tp) > 0 and partial_tp['pnl_pct'].mean() < 0.005:
            problems.append("⚠️ **partial_tp tiene P&L muy bajo (<0.5%)**")
            problems.append("   → Los TPs están muy cerca o el trailing los arruina\n")
        
        if len(stop_loss) > 0 and stop_loss['pnl_pct'].mean() > -0.005:
            problems.append("⚠️ **stop_loss tiene pérdida muy pequeña**")
            problems.append("   → Los SLs están muy cerca del entry\n")
        
        if 'profit_given_back' in df.columns:
            avg_given_back = df['profit_given_back'].mean()
            if avg_given_back > 0.01:
                problems.append(f"❌ **Se devuelve en promedio {avg_given_back:.4f}% de profit**")
                problems.append("   → El trailing stop es demasiado loose\n")
        
        if len(problems) == 0:
            f.write("✅ No se detectaron problemas críticos\n\n")
        else:
            for problem in problems:
                f.write(f"{problem}\n")
        
        f.write("\n---\n\n")
        f.write(f"*Análisis generado el {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n")
    
    print(f"✅ Análisis guardado en: {output_md}")
    return output_md


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    else:
        csv_path = input("Path al CSV de trades: ")
    
    if len(sys.argv) > 2:
        output_md = sys.argv[2]
    else:
        output_md = None
    
    analyze_backtest_detailed(csv_path, output_md)