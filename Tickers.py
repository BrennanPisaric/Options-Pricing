import datetime as dt
import pandas as pd
import matplotlib.pyplot as plt
import yfinance as yf

class Ticker:
    @staticmethod
    def get_data(ticker, start_date=None, end_date=None):
        if start_date is None:
            start_date = dt.datetime.now() - dt.timedelta(days=365)
        if end_date is None:
            end_date = dt.datetime.now()

        stock = yf.Ticker(ticker)
        data = stock.history(start=start_date, end=end_date)

        if data.empty:
            return None
        else:
            return data

    @staticmethod
    def get_columns(data):
        if not isinstance(data, pd.DataFrame):
            return None
        else:
            return data.columns

    @staticmethod
    def get_last_price(data, column_name):
        if not isinstance(data, pd.DataFrame) or data.empty:
            return None
        elif column_name not in data.columns:
            return None
        else:
            return data[column_name].iloc[-1]

    @staticmethod
    def plot_data(data, ticker, column_name):
        if not isinstance(data, pd.DataFrame):
            return None
        elif column_name not in data.columns:
            return None
        else:
            plt.figure(figsize=(10, 6))
            data[column_name].plot()
            plt.ylabel(column_name)
            plt.xlabel('Date')
            plt.title(f'Historical data for {ticker} - {column_name}')
            plt.legend(loc='best')
            return plt
