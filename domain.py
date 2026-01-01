# domain.py
from dataclasses import dataclass, field
from typing import Optional, List, Dict
from enum import Enum
import pandas as pd

class TradeDirection(Enum):
    LONG = 1
    SHORT = -1
    NONE = 0

class TradeStatus(Enum):
    NONE = "none"
    PENDING = "pending"
    OPEN = "open"
    PARTIAL = "partial"
    CLOSED = "closed"
    EXPIRED = "expired"
    REJECTED = "rejected"

@dataclass
class Signal:
    index: int
    direction: TradeDirection
    entry_price: float
    stop_loss: float
    take_profit: float
    original_sl: float
    ema12_level: float
    invalid_tp_level: float
    created_at: int
    score: float = 0.0
    ml_confidence: Optional[float] = None

    def get_dynamic_expiration(self) -> int:
        if self.ml_confidence is None:
            return 12
            
        if self.ml_confidence >= 0.80:
            return 20
        elif self.ml_confidence >= 0.70:
            return 15
        elif self.ml_confidence >= 0.60:
            return 12
        else:
            return 8
    
    def is_expired(self, current_index: int, max_age: int = None) -> bool:
        if max_age is None:
            max_age = self.get_dynamic_expiration()
        return (current_index - self.created_at) > max_age
    
    def can_activate(self, crosses_above: bool, crosses_below: bool) -> bool:
        if self.direction == TradeDirection.LONG:
            return crosses_above
        elif self.direction == TradeDirection.SHORT:
            return crosses_below
        return False

# domain.py (actualizar la clase Trade)
@dataclass
class Trade:
    direction: TradeDirection
    entry_price: float
    stop_loss: float
    take_profit: float
    original_sl: float
    original_tp: float
    entry_index: int
    status: TradeStatus = TradeStatus.OPEN
    is_partial: bool = False
    partial_entry_price: Optional[float] = None
    breakeven_triggered: bool = False
    partial_tp_achieved: bool = False
    max_profit_since_partial: float = 0.0
    # ↓ NUEVOS CAMPOS PARA PROTECTIVE STOP ↓
    max_profit_since_entry: float = 0.0  # Máximo profit desde la entrada
    protective_active: bool = False  # Si el protective stop está activo
    protective_trigger_level: float = 0.0002  # 0.02% en decimal
    protective_sl_pct: float = 0.0002  # 0.02% protective SL
    
    def __post_init__(self):
        """
        Inicializar campos después de crear el objeto
        """
        # ⭐ CRÍTICO: partial_entry_price siempre es el entry original
        if self.partial_entry_price is None:
            self.partial_entry_price = self.entry_price
        
        # Inicializar max_profit
        self.max_profit_since_entry = 0.0
        self.protective_active = False
    
    def update_stop_loss(self, new_sl: float):
        """Actualiza el stop loss"""
        old_sl = self.stop_loss
        self.stop_loss = new_sl
        return old_sl, new_sl
    
    def to_partial(self, partial_price: float):
        """
        Convierte el trade a partial después de cerrar 50% en TP
        
        Args:
            partial_price: Precio donde se cerró el partial TP (NO es el nuevo entry)
        """
        print(f"\n🔍 [DEBUG] Converting trade to PARTIAL:")
        print(f"   Original entry: {self.entry_price}")
        print(f"   Partial price: {partial_price}")
        print(f"   Previous status: {self.status}")
        self.is_partial = True
        # ⭐ NO CAMBIAR partial_entry_price (ya es entry_price desde __post_init__)
        # partial_entry_price SIEMPRE es el entry original
        self.status = TradeStatus.PARTIAL
        self.max_profit_since_partial = 0.0  # Resetear para partial phase
        
        # Debug
        print(f"   🔄 Trade convertido a PARTIAL:")
        print(f"      Entry original: {self.entry_price:.2f}")
        print(f"      Partial entry (NO CAMBIA): {self.partial_entry_price:.2f}")
        print(f"      TP cerrado en: {partial_price:.2f}")
        print(f"      SL actual: {self.stop_loss:.2f}")
    
    def calculate_current_profit(self, current_price: float) -> float:
        """Calcula el profit actual basado en la dirección"""
        if self.direction == TradeDirection.LONG:
            return (current_price - self.partial_entry_price) / self.partial_entry_price
        else:  # SHORT
            return (self.partial_entry_price - current_price) / self.partial_entry_price
    
    def update_max_profit(self, current_price: float):
        """Actualiza el máximo profit alcanzado"""
        current_profit = self.calculate_current_profit(current_price)
        if current_profit > self.max_profit_since_partial:
            self.max_profit_since_partial = current_profit
            print(f"   📈 Max profit updated: {self.max_profit_since_partial*100:.4f}%")
        
        return current_profit
    
    def check_protective_activation(self, current_price: float) -> bool:
        """
        Verifica si se debe activar el protective stop
        
        Returns:
            True si se activa, False si no
        """
        if not self.is_partial or not self.partial_tp_achieved:
            return False
        
        current_profit = self.update_max_profit(current_price)
        
        # Si ya está activo, solo mantener
        if self.protective_active:
            return True
        
        # Activar si supera el umbral
        if current_profit >= self.protective_trigger_level:
            self.protective_active = True
            print(f"   🛡️ PROTECTIVE ACTIVADO en profit: {current_profit*100:.4f}%")
            
            # Calcular nuevo protective SL
            if self.direction == TradeDirection.LONG:
                protective_sl = self.partial_entry_price * (1 + self.protective_sl_pct)
            else:  # SHORT
                protective_sl = self.partial_entry_price * (1 - self.protective_sl_pct)
            
            # Aplicar protective SL (solo si es más favorable que el actual)
            if (self.direction == TradeDirection.LONG and protective_sl > self.stop_loss) or \
               (self.direction == TradeDirection.SHORT and protective_sl < self.stop_loss):
                old_sl = self.stop_loss
                self.stop_loss = protective_sl
                print(f"   🔄 Protective SL: {old_sl:.2f} → {self.stop_loss:.2f}")
            
            return True
        
        return False


@dataclass
class TradeResult:
    entry_index: int
    exit_index: int
    direction: TradeDirection
    entry_price: float
    exit_price: float
    stop_loss: float
    take_profit: float
    pnl_pct: float
    exit_reason: str
    result: int
    entry_timestamp: pd.Timestamp
    exit_timestamp: pd.Timestamp
