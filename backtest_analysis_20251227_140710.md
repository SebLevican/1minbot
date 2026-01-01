# 🔍 Análisis Detallado del Backtest

**Fecha:** 2025-12-27 14:07:10

**Archivo analizado:** `/home/seba/Documents/btc/backtest/backtest_results/trades_20251227_135346.csv`

---

## 📊 Resumen General

- **Total trades:** 382
- **P&L Total:** -0.2259%
- **P&L Promedio:** -0.0006%
- **P&L Mediano:** -0.0015%

## 📈 P&L por Razón de Salida

### Partial Tp

| Métrica | Valor |
|---------|-------|
| Count | 138 (36.1%) |
| P&L Promedio | 0.0005% |
| P&L Mediano | 0.0001% |
| P&L Total | 0.0744% |
| P&L Min | -0.0017% |
| P&L Max | 0.0077% |

### Partial Close

| Métrica | Valor |
|---------|-------|
| Count | 138 (36.1%) |
| P&L Promedio | 0.0012% |
| P&L Mediano | -0.0019% |
| P&L Total | 0.1676% |
| P&L Min | -0.0097% |
| P&L Max | 0.1118% |

### Stop Loss

| Métrica | Valor |
|---------|-------|
| Count | 106 (27.7%) |
| P&L Promedio | -0.0044% |
| P&L Mediano | -0.0039% |
| P&L Total | -0.4679% |
| P&L Min | -0.0129% |
| P&L Max | -0.0020% |

## 🎯 Análisis de Partial TP

**Total partial_tp:** 138

**P&L Promedio:** 0.0005%

### Distribución de P&L

| Rango | Count | Porcentaje | Avg P&L |
|-------|-------|------------|----------|
| < -0.01% | 0 | 0.0% | 0.0000% |
| -0.01 a -0.001% | 6 | 4.3% | -0.0013% |
| -0.001 a 0% | 59 | 42.8% | -0.0004% |
| 0 a 0.001% | 40 | 29.0% | 0.0004% |
| 0.001 a 0.01% | 33 | 23.9% | 0.0027% |
| 0.01 a 0.1% | 0 | 0.0% | 0.0000% |
| > 0.1% | 0 | 0.0% | 0.0000% |

## 🔄 Análisis de Partial Close (Trailing Stop)

**Total partial_close:** 138

**P&L Promedio:** 0.0012%

**P&L Mediano:** -0.0019%

### Resultados

- ✅ **Positivos:** 13 (9.4%)
- ❌ **Negativos:** 125 (90.6%)
- ⚪ **Cero:** 0 (0.0%)

### Distribución de P&L

| Rango | Count | Porcentaje | Avg P&L |
|-------|-------|------------|----------|
| < -0.01% | 0 | 0.0% | 0.0000% |
| -0.01 a -0.001% | 114 | 82.6% | -0.0025% |
| -0.001 a 0% | 11 | 8.0% | -0.0007% |
| 0 a 0.001% | 1 | 0.7% | 0.0001% |
| 0.001 a 0.01% | 1 | 0.7% | 0.0084% |
| 0.01 a 0.1% | 10 | 7.2% | 0.0340% |
| > 0.1% | 1 | 0.7% | 0.1118% |

## ❌ Análisis de Stop Loss

**Total stop_loss:** 106

**P&L Promedio:** -0.0044%

**P&L Mediano:** -0.0039%

### Distribución de P&L

| Rango | Count | Porcentaje |
|-------|-------|------------|
| < -0.01% | 3 | 2.8% |
| -0.01 a -0.005% | 26 | 24.5% |
| -0.005 a -0.001% | 77 | 72.6% |
| -0.001 a 0% | 0 | 0.0% |
| > 0% | 0 | 0.0% |

## 📈 Análisis de Mejor Precio Alcanzado

## ⏱️ Análisis Temporal

## 🎯 Diagnóstico y Conclusiones

### Contribución al P&L Total

| Exit Reason | P&L Total | % del Total |
|-------------|-----------|-------------|
| partial_tp | 0.0744% | -32.9% |
| partial_close | 0.1676% | -74.2% |
| stop_loss | -0.4679% | 207.1% |

### 🔍 Problemas Identificados

⚠️ **partial_tp tiene P&L muy bajo (<0.5%)**
   → Los TPs están muy cerca o el trailing los arruina

⚠️ **stop_loss tiene pérdida muy pequeña**
   → Los SLs están muy cerca del entry


---

*Análisis generado el 2025-12-27 14:07:10*
