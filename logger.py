# logging.py
from enum import Enum
from typing import Optional, List
from datetime import datetime

class LogLevel(Enum):
    NONE = 0
    ERROR = 1
    WARNING = 2
    INFO = 3
    DEBUG = 4

class BacktestLogger:
    def __init__(
        self,
        log_level: LogLevel = LogLevel.INFO,
        log_to_file: bool = True,
        log_to_console: bool = True,
        log_file: str = "backtest_log.txt",
        buffer_size: int = 100
    ):
        self.log_level = log_level
        self.log_to_file = log_to_file
        self.log_to_console = log_to_console
        self.log_file = log_file
        self.buffer_size = buffer_size
        
        self.buffer = []
        self.stats = {
            'signals_created': 0,
            'signals_rejected': 0,
            'signals_expired': 0,
            'trades_opened': 0,
            'trades_closed': 0,
            'ml_approved': 0,
            'ml_rejected': 0,
            'ml_errors': 0
        }
        
        self._initialize_log_file()
    
    def _initialize_log_file(self):
        if self.log_to_file and self.log_level != LogLevel.NONE:
            with open(self.log_file, 'w', encoding='utf-8') as f:
                f.write("="*70 + "\n")
                f.write(f"🚀 BACKTEST LOG - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Log Level: {self.log_level.name}\n")
                f.write("="*70 + "\n\n")
    
    def log(
        self, 
        event_type: str, 
        message: str, 
        details: Optional[List[str]] = None,
        level: LogLevel = LogLevel.INFO,
        increment_stat: Optional[str] = None
    ):
        """
        Registra un evento
        
        Args:
            event_type: Tipo de evento (ej: "SIGNAL_CREATED")
            message: Mensaje principal
            details: Lista de detalles opcionales
            level: Nivel del log
            increment_stat: Nombre de stat a incrementar
        """
        # Verificar si debemos loggear según el nivel
        if self.log_level == LogLevel.NONE or level.value > self.log_level.value:
            # Actualizar stats aunque no loggeemos
            if increment_stat and increment_stat in self.stats:
                self.stats[increment_stat] += 1
            return
        
        # Incrementar estadística
        if increment_stat and increment_stat in self.stats:
            self.stats[increment_stat] += 1
        
        # Construir mensaje
        timestamp = datetime.now().strftime('%H:%M:%S')
        log_entry = f"[{timestamp}] {event_type}: {message}"
        
        if details:
            for detail in details:
                log_entry += f"\n    → {detail}"
        
        # Añadir a buffer
        self.buffer.append(log_entry)
        
        # Mostrar en consola si está activado
        if self.log_to_console:
            print(log_entry)
        
        # Escribir a archivo si el buffer está lleno
        if self.log_to_file and len(self.buffer) >= self.buffer_size:
            self.flush()
    
    def error(self, message: str, details: Optional[List[str]] = None):
        self.log("ERROR", message, details, LogLevel.ERROR)
    
    def warning(self, message: str, details: Optional[List[str]] = None):
        self.log("WARNING", message, details, LogLevel.WARNING)
    
    def info(self, message: str, details: Optional[List[str]] = None):
        self.log("INFO", message, details, LogLevel.INFO)
    
    def debug(self, message: str, details: Optional[List[str]] = None):
        self.log("DEBUG", message, details, LogLevel.DEBUG)
    
    def signal_created(self, index: int, direction: str, score: float):
            """Log especializado para señales creadas"""
            self.log(
                "SIGNAL_CREATED",
                f"Señal creada en índice {index}",
                [f"Dirección: {direction}", f"Score: {score:.2f}"],
                level=LogLevel.INFO,
                increment_stat='signals_created'  # ← Aquí SÍ va increment_stat
            )
    
    def signal_rejected(self, index: int, reason: str):
        """Log especializado para señales rechazadas"""
        self.log(
            "SIGNAL_REJECTED",
            f"Señal rechazada en índice {index}",
            [f"Razón: {reason}"],
            level=LogLevel.WARNING,
            increment_stat='signals_rejected'  # ← Aquí SÍ
        )
    
    def ml_approved(self, index: int, confidence: float, predicted_class: str):
        """Log especializado para ML aprobado"""
        self.log(
            "ML_APPROVED",
            f"ML aprobó señal en índice {index}",
            [f"Confianza: {confidence:.2%}", f"Predicción: {predicted_class}"],
            level=LogLevel.INFO,
            increment_stat='ml_approved'  # ← Aquí SÍ
        )
    
    def ml_rejected(self, index: int, reason: str):
        """Log especializado para ML rechazado"""
        self.log(
            "ML_REJECTED",
            f"ML rechazó señal en índice {index}",
            [f"Razón: {reason}"],
            level=LogLevel.WARNING,
            increment_stat='ml_rejected'  # ← Aquí SÍ
        )
    
    def ml_error(self, index: int, reason: str):
        """Log especializado para errores de ML"""
        self.log(
            "ML_ERROR",
            f"ML error en índice {index}",
            [f"Razón: {reason}"],
            level=LogLevel.ERROR,
            increment_stat='ml_errors'  # ← Aquí SÍ
        )
    
    def trade_opened(self, index: int, direction: str, price: float):
        """Log especializado para trades abiertos"""
        self.log(
            "TRADE_OPENED",
            f"Trade abierto en índice {index}",
            [f"Dirección: {direction}", f"Precio: {price:.2f}"],
            level=LogLevel.INFO,
            increment_stat='trades_opened'  # ← Aquí SÍ
        )
    
    def trade_closed(self, index: int, pnl: float, reason: str):
        """Log especializado para trades cerrados"""
        emoji = "✅" if pnl > 0 else "❌"
        self.log(
            "TRADE_CLOSED",
            f"{emoji} Trade cerrado en índice {index}",
            [f"P&L: {pnl*100:+.2f}%", f"Razón: {reason}"],
            level=LogLevel.INFO,
            increment_stat='trades_closed'  # ← Aquí SÍ
        )
    
    def flush(self):
        if not self.log_to_file or len(self.buffer) == 0:
            return
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            for log in self.buffer:
                f.write(log + "\n")
        
        self.buffer = []
    
    def summary(self, state):
        total_trades = len(state.completed_trades)
        wins = sum(1 for t in state.completed_trades if t.result == 1)
        
        summary_lines = [
            "",
            "="*70,
            "📊 RESUMEN DE ESTADÍSTICAS",
            "="*70,
            "",
            f"Señales creadas:        {self.stats['signals_created']:>6}",
            f"Señales rechazadas:     {self.stats['signals_rejected']:>6}",
            f"Señales expiradas:      {self.stats['signals_expired']:>6}",
            "",
            f"Trades abiertos:        {self.stats['trades_opened']:>6}",
            f"Trades cerrados:        {self.stats['trades_closed']:>6}",
        ]
        
        if self.stats['ml_approved'] > 0 or self.stats['ml_rejected'] > 0:
            summary_lines.extend([
                "ML Stats:",
                f"  Aprobadas:            {self.stats['ml_approved']:>6}",
                f"  Rechazadas:           {self.stats['ml_rejected']:>6}",
                f"  Errores:              {self.stats['ml_errors']:>6}",
                "",
            ])
        
        summary_lines.extend([
            f"Win Rate: {wins/total_trades*100:.2f}%" if total_trades > 0 else "Win Rate: N/A",
            "="*70
        ])
        
        for line in summary_lines:
            self.log("SUMMARY", line, level=LogLevel.INFO)
        
        self.flush()
    
    def progress(self, current: int, total: int, interval: int = 1000):
        if current % interval == 0:
            pct = (current / total * 100)
            self.info(f"Progreso: {current:,}/{total:,} ({pct:.1f}%)")