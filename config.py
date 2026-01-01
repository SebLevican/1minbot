# config.py - Configuración del Bot de Trading
"""
Configuración centralizada del bot
Todas las variables en un solo lugar, bien organizadas
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()


# ============================================
# DISCORD
# ============================================
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
DISCORD_CHANNEL_ID = int(os.getenv('DISCORD_CHANNEL_ID', '0'))
# Si DISCORD_CHANNEL_ID = 0 → modo DM (mensajes directos)
# Si tiene un ID válido → alertas a ese canal específico


# ============================================
# BINANCE API (opcional - solo si usas paper trading real)
# ============================================
BINANCE_API_KEY = os.getenv('BINANCE_API_KEY', '')
BINANCE_API_SECRET = os.getenv('BINANCE_API_SECRET', '')


# ============================================
# TRADING - CONFIGURACIÓN BÁSICA
# ============================================
SYMBOL = "BTCUSDT"
INTERVAL = "1m"  # También conocido como TIMEFRAME
CHECK_INTERVAL_SECONDS = 60  # Revisar mercado cada 60 segundos


# ============================================
# ARCHIVOS Y DIRECTORIOS
# ============================================
# CSV operacional (usado por el bot - últimos 5 días)
DATA_FILE = "data/btc_data_operational.csv"

# Estado del bot (trades activos, señales pendientes)
STATE_FILE = "data/trading_state.json"

# Histórico mensual (archivado automático)
HISTORICAL_DIR = "data/historical"

# Trades reales (registrados manualmente)
REAL_TRADES_FILE = "data/real_trades.csv"


# ============================================
# MACHINE LEARNING - MODELOS
# ============================================
USE_ML = True

# ⭐ SISTEMA ACTUAL - Modelos individuales (LO QUE USAS AHORA)
ML_MODEL_LONG_PATH = "models/entry_model_long.pkl"
ML_MODEL_SHORT_PATH = "models/entry_model_short.pkl"

# Thresholds de confianza ML (separados por dirección)
ML_CONFIDENCE_THRESHOLD_LONG = 0.32   # Threshold para trades LONG
ML_CONFIDENCE_THRESHOLD_SHORT = 0.63  # Threshold para trades SHORT

# ⭐ SISTEMA MULTI-ARQUITECTURA (para migración futura)
# Si migras a múltiples modelos, usa estas configuraciones:
ML_MODELS_DIR_1MIN = "models_1min"  # Modelos para 1 minuto
ML_MODELS_DIR_5MIN = "models_5min"  # Modelos para 5 minutos (si usas)

# Arquitecturas de ML habilitadas (SOLO si usas sistema multi-arquitectura)
# Si usas ML_MODEL_LONG_PATH / ML_MODEL_SHORT_PATH, ignora esto
ML_ARCHITECTURES = {
    'lightgbm': True,
    'catboost': True,
    'xgboost': True,
    'random_forest': True,
    'extra_trees': True,
    'gradient_boosting': True,
    'voting': True
}


# ============================================
# MODELOS LEGACY (DESHABILITADOS)
# ============================================
# Estas configuraciones son de versiones anteriores del bot
# Están comentadas para referencia pero NO se usan actualmente

USE_TP_MODEL = False
TP_MODEL_LONG_PATH = None
TP_MODEL_SHORT_PATH = None
TP_CONFIDENCE_THRESHOLD_LONG = 0.50
TP_CONFIDENCE_THRESHOLD_SHORT = 0.50

USE_EXTEND_MODEL = False
EXTEND_MODEL_LONG_PATH = None
EXTEND_MODEL_SHORT_PATH = None
EXTEND_THRESHOLD_LONG = 0.50
EXTEND_THRESHOLD_SHORT = 0.50

USE_EARLY_EXIT = False
EARLY_EXIT_MODEL_PATH = None
EARLY_EXIT_THRESHOLD = 0.50


# ============================================
# FILTROS DE TRADING
# ============================================
USE_CORRELATION_FILTER = False  # Filtrar trades muy cercanos entre sí


# ============================================
# RISK MANAGEMENT
# ============================================
# Stop Loss y Take Profit
STOP_LOSS_PCT = 0.02        # 2% - Stop Loss inicial
TAKE_PROFIT_PCT = 0.04      # 4% - Take Profit objetivo

# Gestión de trades parciales
PARTIAL_TP_PCT = 0.02       # 2% - Cerrar 50% del trade
BREAKEVEN_TRIGGER_PCT = 0.01  # 1% - Mover SL a breakeven
TRAILING_SL_TRIGGER_PCT = 0.025  # 2.5% - Activar trailing stop


# ============================================
# ARCHIVADO AUTOMÁTICO
# ============================================
AUTO_ARCHIVE_ENABLED = True
AUTO_ARCHIVE_HOUR = 9        # 9 AM - Hora del archivado diario
AUTO_ARCHIVE_MINUTE = 0      # En punto
DAYS_TO_KEEP = 5             # Días a mantener en CSV operacional


# ============================================
# ALERTAS Y NOTIFICACIONES
# ============================================
ALERT_ON_SIGNAL = True          # Notificar cuando detecta señal
ALERT_ON_TRADE_OPEN = True      # Notificar al abrir trade
ALERT_ON_TRADE_UPDATE = True    # Notificar cambios en trade activo
ALERT_ON_TRADE_CLOSE = True     # Notificar al cerrar trade


# ============================================
# BACKTEST (solo para pruebas)
# ============================================
COMMISSION_RATE = 0.0015      # 0.15% de comisión
SLIPPAGE_LIMIT_PCT = 0.003    # 0.3% de slippage


# ============================================
# LOGGING
# ============================================
LOG_LEVEL = "INFO"            # DEBUG, INFO, WARNING, ERROR
LOG_TO_FILE = True            # Guardar logs en archivo
LOG_FILE = "live_trading.log"


# ============================================
# VALIDACIÓN Y SETUP
# ============================================
def validate_config():
    """
    Valida la configuración y crea directorios necesarios
    
    Returns:
        list: Lista de problemas encontrados (vacía si todo OK)
    """
    issues = []
    
    # Verificar Discord token
    if not DISCORD_TOKEN:
        issues.append("❌ DISCORD_TOKEN no configurado en .env")
    
    # Verificar modelos ML si está habilitado
    if USE_ML:
        # Si usa sistema de paths individuales
        if 'ML_MODEL_LONG_PATH' in globals():
            if not Path(ML_MODEL_LONG_PATH).exists():
                issues.append(f"⚠️ Modelo LONG no encontrado: {ML_MODEL_LONG_PATH}")
            if not Path(ML_MODEL_SHORT_PATH).exists():
                issues.append(f"⚠️ Modelo SHORT no encontrado: {ML_MODEL_SHORT_PATH}")
        # Si usa sistema multi-arquitectura
        elif not Path(ML_MODELS_DIR_1MIN).exists():
            issues.append(f"⚠️ Directorio de modelos no encontrado: {ML_MODELS_DIR_1MIN}")
    
    # Crear directorios necesarios
    Path("data").mkdir(exist_ok=True)
    Path(HISTORICAL_DIR).mkdir(exist_ok=True)
    
    # Crear directorio de logs si el logging está habilitado
    if LOG_TO_FILE:
        Path(LOG_FILE).parent.mkdir(exist_ok=True)
    
    return issues


def print_config_summary():
    """Imprime un resumen de la configuración actual"""
    print("\n" + "="*60)
    print("📊 CONFIGURACIÓN DEL BOT")
    print("="*60)
    
    print(f"\n🤖 Discord:")
    print(f"   Token: {'✅ Configurado' if DISCORD_TOKEN else '❌ Falta'}")
    print(f"   Canal: {DISCORD_CHANNEL_ID if DISCORD_CHANNEL_ID != 0 else 'Modo DM'}")
    
    print(f"\n📈 Trading:")
    print(f"   Símbolo: {SYMBOL}")
    print(f"   Timeframe: {INTERVAL}")
    print(f"   Intervalo de chequeo: {CHECK_INTERVAL_SECONDS}s")
    
    print(f"\n🧠 Machine Learning:")
    print(f"   Habilitado: {'✅ Sí' if USE_ML else '❌ No'}")
    if USE_ML:
        print(f"   Threshold LONG: {ML_CONFIDENCE_THRESHOLD_LONG}")
        print(f"   Threshold SHORT: {ML_CONFIDENCE_THRESHOLD_SHORT}")
        if 'ML_MODEL_LONG_PATH' in globals():
            print(f"   Modelo LONG: {ML_MODEL_LONG_PATH}")
            print(f"   Modelo SHORT: {ML_MODEL_SHORT_PATH}")
        else:
            print(f"   Directorio: {ML_MODELS_DIR_1MIN}")
    
    print(f"\n⚠️ Risk Management:")
    print(f"   Stop Loss: {STOP_LOSS_PCT*100}%")
    print(f"   Take Profit: {TAKE_PROFIT_PCT*100}%")
    print(f"   Partial TP: {PARTIAL_TP_PCT*100}%")
    
    print(f"\n📦 Archivado:")
    print(f"   Automático: {'✅ Sí' if AUTO_ARCHIVE_ENABLED else '❌ No'}")
    if AUTO_ARCHIVE_ENABLED:
        print(f"   Hora: {AUTO_ARCHIVE_HOUR:02d}:{AUTO_ARCHIVE_MINUTE:02d}")
        print(f"   Mantener: {DAYS_TO_KEEP} días")
    
    print(f"\n📁 Archivos:")
    print(f"   Data: {DATA_FILE}")
    print(f"   Estado: {STATE_FILE}")
    print(f"   Histórico: {HISTORICAL_DIR}")
    print(f"   Trades Reales: {REAL_TRADES_FILE}")
    
    print("\n" + "="*60 + "\n")


# ============================================
# EJECUCIÓN DIRECTA (para testing)
# ============================================
if __name__ == "__main__":
    print("🔧 Validando configuración...")
    
    issues = validate_config()
    
    if issues:
        print("\n⚠️ Problemas encontrados:")
        for issue in issues:
            print(f"   {issue}")
        print("\n💡 Soluciona estos problemas antes de iniciar el bot")
    else:
        print("\n✅ Configuración válida")
    
    # Mostrar resumen
    print_config_summary()