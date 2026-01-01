# managers/state.py
import pandas as pd
import numpy as np
from typing import Optional, List
from domain import Trade, Signal, TradeResult, TradeStatus
from dataclasses import dataclass

class BacktestState:
    def __init__(self, df: pd.DataFrame, use_ml: bool = False):
        self.df = df
        self.current_index = 0
        self.use_ml = use_ml
        
        self.pending_signal: Optional[Signal] = None
        self.active_trade: Optional[Trade] = None
        
        self.support_touch_count = 0
        self.resistance_touch_count = 0
        self.support_touched_index = -100
        self.resistance_touched_index = -100
        
        self.completed_trades: List[TradeResult] = []
        
        self._initialize_dataframe_columns()
    
    # managers/state.py (actualizar _initialize_dataframe_columns)
    def _initialize_dataframe_columns(self):
        columns = {
            'is_signal_pending': False,
            'signal_pending': None,
            'signal_data': None,
            'invalid_tp_level': np.nan,
            'trade_direction_at_open': None,
            'entry_price': np.nan,
            'signal_expired': np.nan,
            'signa_expired_at': np.nan,
            'trade_opened': 0,
            'valid_trade': 0,
            'trade_status': TradeStatus.NONE.value,
            'trade_stop_loss': None,
            'trade_take_profit': None,
            'exit_price': np.nan,
            'trade_pnl_pct': np.nan,
            'exit_reason': None,
            'trade_result': 0,
            'trade_phase': 'none',
            'breakeven_triggered': False,
            'partial_tp_achieved': False,
            'trailing_active': False,
            'partial_tp_candle': False,
            'trailing_sl_update': False,
            'price_above_tp': False,
            'trade_entry_candle': False,
            'time_in_trade': 0,
            'current_profit_pct': 0.0,
            'max_profit_since_entry': 0.0,
            # ↓ NUEVAS COLUMNAS PARA PROTECTIVE STOP ↓
            'max_profit_since_partial': 0.0,
            'protective_active': False,
            'protective_sl_level': np.nan,
            'protective_triggered': False,
            # Fin nuevas columnas
            'extension_after_tp_pct': 0.0,
            'future_outcome': 'unknown',
            'candles_to_outcome': 0,
            'final_profit_pct': 0.0,
            'support_touches': 0,
            'resistance_touches': 0,
            'signal_score': np.nan,
            'signal_invalidated': False,
            'invalidation_reason': None,
            'early_exit_checked': False,
            'early_exit_decision': None,
            'early_exit_confidence': np.nan,
            'early_exit_reason': None,
            'early_exit_applied': False,
            'early_profit_at_check': np.nan,
            'early_max_profit': np.nan,
            'early_min_profit': np.nan,
            'early_volatility': np.nan,
            'early_trend_slope': np.nan,
        }
        
        if self.use_ml:
            ml_columns = {
                'ml_should_trade': False,
                'ml_confidence': np.nan,
                'ml_predicted_class': None,
                'ml_prob_sl': np.nan,
                'ml_prob_none': np.nan,
                'ml_prob_tp': np.nan,
                'ml_rejection_reason': None,
                'ml_error': False,
                'ml_error_reason': None,
            }
            columns.update(ml_columns)
        
        for col, default_value in columns.items():
            if col not in self.df.columns:
                self.df[col] = default_value
    @property
    def in_trade(self) -> bool:
        return self.active_trade is not None and self.active_trade.status == TradeStatus.OPEN
    
    @property
    def in_partial_trade(self) -> bool:
        return self.active_trade is not None and self.active_trade.status == TradeStatus.PARTIAL
    
    @property
    def has_pending_signal(self) -> bool:
        return self.pending_signal is not None