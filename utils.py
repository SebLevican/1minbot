# utils.py
import pandas as pd

def run_backtest_clean(df: pd.DataFrame, correlation_manager, debug: bool = False):
    from trade_utils import check_trade_entry, manage_open_trade, manage_partial_trade, check_invalid_signal
    from one.indicators_test import calculate_signal_score
    
    engine = BacktestEngine(
        df=df,
        correlation_manager=correlation_manager,
        check_trade_entry_func=check_trade_entry,
        calculate_signal_score_func=calculate_signal_score,
        manage_open_trade_func=manage_open_trade,
        manage_partial_trade_func=manage_partial_trade,
        check_invalid_signal_func=check_invalid_signal,
        debug=debug
    )
    
    final_state = engine.run()
    return final_state.df, final_state.completed_trades