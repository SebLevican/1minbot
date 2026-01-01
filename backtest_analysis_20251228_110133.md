# 🔍 Análisis Detallado del Backtest

**Fecha:** 2025-12-28 11:01:33

**Archivo analizado:** `/home/seba/Documents/btc/backtest/backtest_results/trades_20251228_105612.csv`

---

## 📊 Resumen General

- **Total trades:** 382
- **P&L Total:** 47.8802%
- **P&L Promedio:** 0.1253%
- **P&L Mediano:** 0.0000%

## 📈 P&L por Razón de Salida

### Partial Tp

| Métrica | Valor |
|---------|-------|
| Count | 138 (36.1%) |
| P&L Promedio | 0.2039% |
| P&L Mediano | 0.1614% |
| P&L Total | 28.1402% |
| P&L Min | -0.0160% |
| P&L Max | 0.9215% |

### Breakeven

| Métrica | Valor |
|---------|-------|
| Count | 125 (32.7%) |
| P&L Promedio | 0.0000% |
| P&L Mediano | 0.0000% |
| P&L Total | 0.0000% |
| P&L Min | 0.0000% |
| P&L Max | 0.0000% |

### Stop Loss

| Métrica | Valor |
|---------|-------|
| Count | 118 (30.9%) |
| P&L Promedio | 0.0712% |
| P&L Mediano | -0.2187% |
| P&L Total | 8.3985% |
| P&L Min | -1.1367% |
| P&L Max | 8.2835% |

### Partial Close

| Métrica | Valor |
|---------|-------|
| Count | 1 (0.3%) |
| P&L Promedio | 11.3414% |
| P&L Mediano | 11.3414% |
| P&L Total | 11.3414% |
| P&L Min | 11.3414% |
| P&L Max | 11.3414% |

## 🎯 Análisis de Partial TP

**Total partial_tp:** 138

**P&L Promedio:** 0.2039%

### Distribución de P&L

| Rango | Count | Porcentaje | Avg P&L |
|-------|-------|------------|----------|
| < -0.01% | 1 | 0.7% | -0.0160% |
| -0.01 a -0.001% | 0 | 0.0% | 0.0000% |
| -0.001 a 0% | 0 | 0.0% | 0.0000% |
| 0 a 0.001% | 0 | 0.0% | 0.0000% |
| 0.001 a 0.01% | 0 | 0.0% | 0.0000% |
| 0.01 a 0.1% | 28 | 20.3% | 0.0713% |
| > 0.1% | 109 | 79.0% | 0.2400% |

## 🔄 Análisis de Partial Close (Trailing Stop)

**Total partial_close:** 1

**P&L Promedio:** 11.3414%

**P&L Mediano:** 11.3414%

### Resultados

- ✅ **Positivos:** 1 (100.0%)
- ❌ **Negativos:** 0 (0.0%)
- ⚪ **Cero:** 0 (0.0%)

### Distribución de P&L

| Rango | Count | Porcentaje | Avg P&L |
|-------|-------|------------|----------|
| < -0.01% | 0 | 0.0% | 0.0000% |
| -0.01 a -0.001% | 0 | 0.0% | 0.0000% |
| -0.001 a 0% | 0 | 0.0% | 0.0000% |
| 0 a 0.001% | 0 | 0.0% | 0.0000% |
| 0.001 a 0.01% | 0 | 0.0% | 0.0000% |
| 0.01 a 0.1% | 0 | 0.0% | 0.0000% |
| > 0.1% | 0 | 0.0% | 0.0000% |

## ❌ Análisis de Stop Loss

**Total stop_loss:** 118

**P&L Promedio:** 0.0712%

**P&L Mediano:** -0.2187%

### Distribución de P&L

| Rango | Count | Porcentaje |
|-------|-------|------------|
| < -0.01% | 106 | 89.8% |
| -0.01 a -0.005% | 0 | 0.0% |
| -0.005 a -0.001% | 0 | 0.0% |
| -0.001 a 0% | 0 | 0.0% |
| > 0% | 12 | 10.2% |

## 📈 Análisis de Mejor Precio Alcanzado

## ⏱️ Análisis Temporal

## 🎯 Diagnóstico y Conclusiones

### Contribución al P&L Total

| Exit Reason | P&L Total | % del Total |
|-------------|-----------|-------------|
| partial_tp | 28.1402% | 58.8% |
| breakeven | 0.0000% | 0.0% |
| stop_loss | 8.3985% | 17.5% |
| partial_close | 11.3414% | 23.7% |

### 🔍 Problemas Identificados

⚠️ **stop_loss tiene pérdida muy pequeña**
   → Los SLs están muy cerca del entry


---

*Análisis generado el 2025-12-28 11:01:33*
