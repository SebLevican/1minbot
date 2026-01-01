# state_manager.py
import json
import os
from typing import Optional, Dict, Any
from datetime import datetime
from domain import TradeDirection, TradeStatus

class TradingStateManager:
    """Gestiona la persistencia del estado de trading entre ejecuciones"""
    
    def __init__(self, state_file: str = "trading_state.json"):
        self.state_file = state_file
        self.state = self._load_state()
    
    def _load_state(self) -> Dict[str, Any]:
        """Carga el estado desde archivo"""
        if not os.path.exists(self.state_file):
            return self._get_default_state()
        
        try:
            with open(self.state_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error cargando estado: {e}. Usando estado por defecto.")
            return self._get_default_state()
    
    def _get_default_state(self) -> Dict[str, Any]:
        """Retorna el estado por defecto"""
        return {
            'active_trade': None,
            'pending_signal': None,
            'last_check': None,
            'last_data_update': None,
            'trade_history': []
        }
    
    def save_state(self):
        """Guarda el estado actual en archivo"""
        try:
            with open(self.state_file, 'w') as f:
                json.dump(self.state, f, indent=2, default=str)
        except Exception as e:
            print(f"❌ Error guardando estado: {e}")
    
    def has_active_trade(self) -> bool:
        """Verifica si hay un trade activo"""
        return self.state['active_trade'] is not None
    
    def has_pending_signal(self) -> bool:
        """Verifica si hay una señal pendiente"""
        return self.state['pending_signal'] is not None
    
    def set_pending_signal(self, signal_data: Dict[str, Any]):
        """Guarda una señal pendiente"""
        self.state['pending_signal'] = {
            **signal_data,
            'created_at': datetime.now().isoformat()
        }
        self.save_state()
    
    def clear_pending_signal(self):
        """Limpia la señal pendiente"""
        self.state['pending_signal'] = None
        self.save_state()
    
    def set_active_trade(self, trade_data: Dict[str, Any]):
        """Guarda un trade activo"""
        self.state['active_trade'] = {
            **trade_data,
            'opened_at': datetime.now().isoformat()
        }
        self.save_state()
    
    def update_active_trade(self, updates: Dict[str, Any]):
        """Actualiza el trade activo"""
        if self.state['active_trade']:
            self.state['active_trade'].update(updates)
            self.state['active_trade']['last_update'] = datetime.now().isoformat()
            self.save_state()
    
    def close_active_trade(self, exit_data: Dict[str, Any]):
        """Cierra el trade activo y lo guarda en historial"""
        if self.state['active_trade']:
            trade_result = {
                **self.state['active_trade'],
                **exit_data,
                'closed_at': datetime.now().isoformat()
            }
            
            # Agregar a historial
            if 'trade_history' not in self.state:
                self.state['trade_history'] = []
            self.state['trade_history'].append(trade_result)
            
            # Limpiar trade activo
            self.state['active_trade'] = None
            self.save_state()
            
            return trade_result
        return None
    
    def get_active_trade(self) -> Optional[Dict[str, Any]]:
        """Obtiene el trade activo"""
        return self.state['active_trade']
    
    def get_pending_signal(self) -> Optional[Dict[str, Any]]:
        """Obtiene la señal pendiente"""
        return self.state['pending_signal']
    
    def update_last_check(self):
        """Actualiza el timestamp del último chequeo"""
        self.state['last_check'] = datetime.now().isoformat()
        self.save_state()
    
    def update_last_data_update(self):
        """Actualiza el timestamp de la última actualización de datos"""
        self.state['last_data_update'] = datetime.now().isoformat()
        self.save_state()
    
    def get_trade_history(self, limit: int = 10) -> list:
        """Obtiene el historial de trades"""
        history = self.state.get('trade_history', [])
        return history[-limit:] if limit else history
    
    def get_stats(self) -> Dict[str, Any]:
        """Calcula estadísticas del trading"""
        history = self.state.get('trade_history', [])
        
        if not history:
            return {
                'total_trades': 0,
                'wins': 0,
                'losses': 0,
                'win_rate': 0.0,
                'avg_pnl': 0.0,
                'total_pnl': 0.0
            }
        
        wins = sum(1 for t in history if t.get('pnl_pct', 0) > 0)
        losses = len(history) - wins
        pnls = [t.get('pnl_pct', 0) for t in history]
        
        return {
            'total_trades': len(history),
            'wins': wins,
            'losses': losses,
            'win_rate': wins / len(history) * 100,
            'avg_pnl': sum(pnls) / len(pnls) * 100,
            'total_pnl': sum(pnls) * 100
        }