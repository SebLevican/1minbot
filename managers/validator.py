# managers/validator.py
import numpy as np
from managers.state import BacktestState

class SignalValidator:
    def __init__(self, logger=None):
        self.logger = logger
    
    def check_invalid_tp_level(
        self,
        state: BacktestState,
        row,
        i: int
    ) -> bool:
        """
        Verifica si la señal alcanzó el nivel inválido de TP
        Returns:
            True si se invalidó, False si no
        """
        # Verificar si hay señal pendiente
        if not state.has_pending_signal:
            return False
        
        signal = state.pending_signal
        invalid_level = signal.invalid_tp_level
        
        if invalid_level is None:
            return False
        
        # ✅ Obtener dirección desde el objeto Signal
        direction = signal.direction.value  # 1 o -1
        
        # Verificar si se alcanzó el nivel
        reached = False
        if direction == 1 and row.high >= invalid_level:
            reached = True
        elif direction == -1 and row.low <= invalid_level:
            reached = True
        
        if reached:
            pending_idx = signal.index
            
            # Invalidar señal
            state.df.loc[pending_idx, 'signal_pending'] = None
            state.df.loc[pending_idx, 'signal_data'] = None
            state.df.loc[pending_idx, 'invalid_tp_level'] = np.nan
            state.df.loc[pending_idx, 'is_signal_pending'] = False
            state.df.loc[pending_idx, 'signal_invalidated'] = True
            state.df.loc[pending_idx, 'invalidation_reason'] = 'reached_invalid_tp_level'
            
            # Limpiar señal pendiente del estado
            state.pending_signal = None
            
            if self.logger:
                print(f"❌ Signal invalidated at {i}: reached invalid TP level {invalid_level:.2f}")
            
            return True
        
        return False

