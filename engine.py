# engine.py
import pandas as pd
from typing import Optional, Callable
from logger import BacktestLogger, LogLevel
from managers.state import BacktestState
from ml.predictor import MLPredictor
from managers.signal import SignalProcessor
from managers.trade import TradeManager
from managers.partial import PartialTradeManager
from managers.validator import SignalValidator
import numpy as np

class BacktestEngine:
    def __init__(
        self,
        df: pd.DataFrame,
        correlation_manager,
        check_trade_entry_func: Callable,
        calculate_signal_score_func: Callable,
        manage_open_trade_func: Callable,
        manage_partial_trade_func: Callable,
        should_close_remaining_partial_func: Callable,
        check_invalid_signal_func: Callable,
        check_trade_exit_func: Callable,
        ml_model_path: Optional[str] = None,
        ml_confidence_threshold: float = 0.90,
        tp_model_path: Optional[str] = None,
        tp_confidence_threshold: float = 0.50,
        extend_model_path: str = None,
        extend_threshold: float = 0.50,
        early_exit_model_path: str = None,  # ← NUEVO
        early_exit_threshold: float = 0.5,   # ← NUEVO
        use_early_exit: bool = False,  # ← NUEVO PARÁMETRO
        use_extend_model: bool = False,
        use_ml: bool = True,
        debug: bool = False,
        log_level: LogLevel = LogLevel.INFO,
        log_to_file: bool = True,
        log_to_console: bool = True,
        log_file: str = "backtest_log.txt",
        log_buffer_size: int = 100
    ):
        self.state = BacktestState(df, use_ml=use_ml)
        
        self.logger = BacktestLogger(
            log_level=log_level,
            log_to_file=log_to_file,
            log_to_console=log_to_console,
            log_file=log_file,
            buffer_size=log_buffer_size
        )
        
        ml_predictor = None
        if use_ml and ml_model_path:
            actual_early_exit_path = early_exit_model_path if use_early_exit else None
            ml_predictor = MLPredictor(
                model_path=ml_model_path,
                confidence_threshold=ml_confidence_threshold,
                tp_model_path=tp_model_path,
                tp_threshold=tp_confidence_threshold,
                extend_model_path=extend_model_path,
                extend_threshold=extend_threshold,
                early_exit_model_path=actual_early_exit_path,
                early_exit_threshold=early_exit_threshold     # ← NUEVO
            )
            
            log_msg = f"ML: Entry model loaded"
            if tp_model_path:
                log_msg += " + TP model"
            if use_early_exit and early_exit_model_path:  # ← CONDICIONAL
                log_msg += " + Early-Exit model"
            if extend_model_path:
                log_msg += " + Extend model"
            
            print(log_msg)
        
        self.signal_processor = SignalProcessor(
            correlation_manager, ml_predictor, use_ml, self.logger
        )
        self.trade_manager = TradeManager(
            logger=self.logger, 
            ml_predictor=ml_predictor
        )
        self.partial_manager = PartialTradeManager(
            logger=self.logger,
            ml_predictor=ml_predictor if use_extend_model else None,
            use_extend_model=use_extend_model
        )
        self.signal_validator = SignalValidator(logger=self.logger)
        
        self.check_trade_exit = check_trade_exit_func
        self.check_trade_entry = check_trade_entry_func
        self.calculate_signal_score = calculate_signal_score_func
        self.manage_open_trade = manage_open_trade_func
        self.manage_partial_trade = manage_partial_trade_func
        self.should_close_remaining_partial = should_close_remaining_partial_func
        self.check_invalid_signal = check_invalid_signal_func
        self.debug = debug
    
    def run(self):
        self.logger.log("START", f"Iniciando backtesting con {len(self.state.df)} velas")
        
        debug_stats = {
            'total_velas': len(self.state.df),
            'check_trade_entry_called': 0,
            'check_trade_entry_failed': 0,
            'signal_score_calculated': 0,
            'signal_score_rejected': 0,
            'ml_evaluated': 0,
            'ml_rejected': 0,
            'signals_created': 0,
            'trades_activated': 0,
            'tp_model_used': 0,
            'tp_model_rejected': 0
        }
        
        previous_row = None
        
        for i, row in enumerate(self.state.df.itertuples()):
            self.state.current_index = i
            
            if i == 0:
                previous_row = row
                continue
            
            self._process_candle(i, row, previous_row, debug_stats)
            previous_row = row
            
            if i % 1000 == 0:
                self.logger.flush()
        
        self._print_debug_summary(debug_stats)
        self.logger.summary(self.state)
        self.state.df = self._calculate_future_targets(self.state.df)
        
        return self.state
    
    def _process_candle(self, i, row, previous_row, debug_stats):
        # 1. Verificar señales con invalid_tp_level
        if self.signal_validator.check_invalid_tp_level(self.state, row, i):
            return
        
        # 2. Verificar señales pendientes expiradas
        if self.state.has_pending_signal and self.state.pending_signal.is_expired(i):
            self._expire_signal()
            return
        
        # 3. Si NO hay trade activo ni parcial
        if not self.state.in_trade and not self.state.in_partial_trade:
            self._process_no_active_trade(i, row, previous_row, debug_stats)
        
        # 4. Si hay trade activo, gestionarlo
        elif self.state.in_trade:
            self._process_active_trade(i, row)
        
        # 5. Si hay trade parcial, gestionarlo
        elif self.state.in_partial_trade:
            self._process_partial_trade(i, row)
        
        # Propagar invalid_tp_level
        self._propagate_invalid_tp_level(i)
    
    def _process_no_active_trade(self, i, row,previous_row ,debug_stats):
        if self.state.has_pending_signal:
            activated = self.trade_manager.activate_signal(
                self.state, row, self.state.pending_signal
            )
            if activated:
                self.logger.log("TRADE_OPEN", f"Trade activado en índice {i}")
        else:
            signal = self.signal_processor.check_for_signal(
                self.state, row, previous_row,
                self.check_trade_entry,
                self.calculate_signal_score,
                ml_result=None
            )
            
            if signal:
                debug_stats['signals_created'] += 1
                self.state.pending_signal = signal
                self.logger.log("SIGNAL_CREATED", f"Señal creada en índice {i}")
            else:
                debug_stats['check_trade_entry_failed'] += 1
    
    def _process_active_trade(self, i, row):
        closed = self.trade_manager.check_and_close_trade(
            self.state, row, self.manage_open_trade, self.check_trade_exit
        )
        if closed:
            self.logger.log("TRADE_CLOSED", f"Trade cerrado en índice {i}")
    
    def _process_partial_trade(self, i, row):
        closed = self.partial_manager.check_and_close_partial(
            self.state, row, self.should_close_remaining_partial
        )
        if closed:
            self.logger.log("PARTIAL_CLOSED", f"Trade parcial cerrado en índice {i}")
    
    def _propagate_invalid_tp_level(self, i):
        current_val = self.state.df.loc[i, 'invalid_tp_level']
        
        if self.state.has_pending_signal or self.state.in_trade or self.state.in_partial_trade:
            if pd.isna(current_val):
                prev_val = self.state.df.loc[i-1, 'invalid_tp_level']
                if pd.notna(prev_val):
                    self.state.df.loc[i, 'invalid_tp_level'] = prev_val
                else:
                    self.state.df.loc[i, 'invalid_tp_level'] = 0.0
        else:
            if pd.isna(current_val):
                self.state.df.loc[i, 'invalid_tp_level'] = 0.0
    
    def _expire_signal(self):
        i = self.state.current_index
        signal = self.state.pending_signal
        
        self.state.df.loc[signal.index, 'signal_pending'] = None
        self.state.df.loc[signal.index, 'signal_data'] = None
        self.state.df.loc[signal.index, 'invalid_tp_level'] = np.nan
        self.state.df.loc[signal.index, 'is_signal_pending'] = False
        self.state.df.loc[signal.index, 'signal_expired'] = True
        self.state.df.loc[signal.index, 'signa_expired_at'] = i
        
        self.state.pending_signal = None
        self.logger.log("SIGNAL_EXPIRED", f"Señal expirada en índice {i}")
    
    def _print_debug_summary(self, debug_stats):
        print("\n" + "="*70)
        print("🔍 DEBUG DE FILTROS")
        print("="*70)
        for key, value in debug_stats.items():
            print(f"{key:30} {value:>10,}")
        
        if debug_stats['tp_model_used'] > 0:
            tp_rejection_rate = debug_stats['tp_model_rejected'] / debug_stats['tp_model_used'] * 100
            self.logger.log("SUMMARY", f"TP Model: {debug_stats['tp_model_used']} evaluations, "
                                    f"{debug_stats['tp_model_rejected']} rejections ({tp_rejection_rate:.1f}%)")
        
        total = debug_stats['total_velas']
        print(f"\n{'% que llega a check_trade_entry:':30} {debug_stats['check_trade_entry_called']/total*100:>9.2f}%")
        print(f"{'% que pasa check_trade_entry:':30} {debug_stats['signal_score_calculated']/total*100:>9.2f}%")
        print(f"{'% señales creadas:':30} {debug_stats['signals_created']/total*100:>9.2f}%")
    
    def _calculate_future_targets(self, df):
        for i in range(len(df)):
            if df.loc[i, 'trade_entry_candle']:
                trade_rows = df[i:].copy()
                exit_row = trade_rows[trade_rows['exit_reason'].notna()].iloc[0] if any(trade_rows['exit_reason'].notna()) else None
                
                if exit_row is not None:
                    exit_index = exit_row.name
                    outcome = exit_row['exit_reason']
                    candles_to_outcome = exit_index - i
                    final_profit = exit_row['trade_pnl_pct']
                    
                    for j in range(i, exit_index + 1):
                        if j < len(df):
                            df.loc[j, 'future_outcome'] = outcome
                            df.loc[j, 'candles_to_outcome'] = exit_index - j
                            df.loc[j, 'final_profit_pct'] = final_profit
        return df