# cogs/shared_state.py
"""
Estado compartido entre todos los cogs
Evita duplicación y mantiene consistencia
"""
import asyncio
from pathlib import Path
from typing import Optional
from datetime import datetime

from state_manager import TradingStateManager
from live_trader import LiveTrader
from data_manager import DataManager
from real_trades_manager import RealTradesManager
from ml_predictions_manager import MLPredictionsManager

# ⭐ IMPORTAR NUEVO TASK MANAGER
from .background_tasks import BackgroundTaskManager, TaskPriority
import config


class SharedBotState:
    """
    Estado compartido del bot accesible por todos los cogs
    Singleton pattern
    """
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        # Solo inicializar una vez
        if self._initialized:
            return
        
        print("🔧 Inicializando estado compartido...")
        
        # Managers principales
        self.state_manager = TradingStateManager(config.STATE_FILE)
        self.trader = LiveTrader(self.state_manager)
        self.data_manager = DataManager(base_dir='data')
        self.real_trades = RealTradesManager(trades_file='data/real_trades.csv')
        self.ml_predictions = MLPredictionsManager(predictions_file='data/ml_predictions_log.csv')
        
        # Estado del bot
        self.is_running = False
        self.alert_channel = None
        
        # ⭐ LOCKS SEPARADOS para diferentes operaciones
        self.data_file_lock = asyncio.Lock()      # Para acceso al archivo CSV
        self.ml_lock = asyncio.Lock()             # Para operaciones ML
        self.state_lock = asyncio.Lock()          # Para estado del bot
        self.trades_lock = asyncio.Lock()         # Para operaciones de trades
        
        # ⭐ TASK MANAGER EN BACKGROUND
        self.task_manager = BackgroundTaskManager(max_concurrent_tasks=3)
        
        # Archivo de último archivado
        self.last_archive_file = Path('data/last_archive.txt')
        self.last_archive_file.parent.mkdir(exist_ok=True)
        
        self._initialized = True
        print("✅ Estado compartido inicializado")
    
    async def start_background_tasks(self):
        """Inicia todos los procesos en background"""
        await self.task_manager.start(num_workers=2)
        print("✅ Background tasks iniciados")
    
    async def stop_background_tasks(self):
        """Detiene todos los procesos en background"""
        await self.task_manager.stop()
        print("⏹️ Background tasks detenidos")
    
    # Métodos para archivado
    def get_last_archive_date(self) -> Optional[datetime]:
        """Lee la fecha del último archivado"""
        try:
            if self.last_archive_file.exists():
                timestamp = self.last_archive_file.read_text().strip()
                return datetime.fromisoformat(timestamp)
        except:
            pass
        return None
    
    def save_last_archive_date(self, dt: datetime):
        """Guarda la fecha del último archivado"""
        self.last_archive_file.write_text(dt.isoformat())
    
    def should_archive_now(self) -> bool:
        """Determina si debe archivar ahora"""
        now = datetime.now()
        last_archive = self.get_last_archive_date()
        
        if last_archive is None:
            return True
        
        if last_archive.date() == now.date():
            return False
        
        return True
    
    # ⭐ MÉTODO HELPER para tareas comunes
    async def execute_with_lock(self, lock_name: str, func, *args, **kwargs):
        """
        Ejecuta una función con un lock específico
        Útil para comandos que necesitan acceso a recursos compartidos
        """
        lock = getattr(self, lock_name, None)
        if not lock:
            raise ValueError(f"Lock '{lock_name}' no encontrado")
        
        async with lock:
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            else:
                # Si no es async, ejecutar en thread
                return await asyncio.to_thread(func, *args, **kwargs)


def get_shared_state() -> SharedBotState:
    """
    Helper function para obtener el estado compartido
    Usar esto en los cogs
    """
    return SharedBotState()