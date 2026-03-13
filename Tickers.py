import datetime as dt
import pandas as pd
import matplotlib.pyplot as plt
import yfinance as yf

class Tickers:
    @staticmethod
    def get_data(ticker, start_date=None, end_date=None):
        if start_date is None:
            start_date = dt.datetime.now() - dt.timedelta(days=365)
        if end_date is None:
            end_date = dt.datetime.now()
