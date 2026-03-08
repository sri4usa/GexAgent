
from abc import ABC, abstractmethod
from typing import Optional, Callable, List
from schemas.data_contracts import StandardChain, StandardOHLCV, StandardQuote, StandardPosition

class DataProvider(ABC):
    """
    Abstract base class for all data providers.
    All providers must implement this interface and normalize outputs to Standard models.
    """

    @abstractmethod
    async def get_options_chain(self, ticker: str, expiry: Optional[str] = None) -> StandardChain:
        """
        Fetch the full options chain for a given ticker, optionally filtered by expiry.
        Must normalize all contracts to StandardChain and set is_spxw/is_0dte flags as required.
        Args:
            ticker (str): The underlying symbol (e.g., 'SPX', 'SPY').
            expiry (Optional[str]): Optional expiry date (YYYY-MM-DD). If None, return all expiries.
        Returns:
            StandardChain: Normalized options chain.
        """
        pass

    @abstractmethod
    async def get_intraday_bars(self, ticker: str, timeframe: str = "5m") -> StandardOHLCV:
        """
        Fetch intraday OHLCV bars for a given ticker and timeframe.
        Args:
            ticker (str): The underlying symbol.
            timeframe (str): Bar size (e.g., '1m', '5m'). Default is '5m'.
        Returns:
            StandardOHLCV: Normalized OHLCV bar data.
        """
        pass

    @abstractmethod
    async def get_quote(self, ticker: str) -> StandardQuote:
        """
        Fetch the latest quote for a given ticker.
        Args:
            ticker (str): The underlying symbol.
        Returns:
            StandardQuote: Normalized quote data.
        """
        pass

    @abstractmethod
    async def stream_quotes(self, tickers: List[str], callback: Callable) -> None:
        """
        Stream real-time quotes for a list of tickers. Calls the callback on each update.
        Args:
            tickers (List[str]): List of symbols to stream.
            callback (Callable): Function to call on each update (signature: callback(StandardQuote)).
        Returns:
            None
        """
        pass

    @abstractmethod
    async def get_account_positions(self) -> List[StandardPosition]:
        """
        Fetch all current account positions from the provider.
        Returns:
            List[StandardPosition]: List of normalized account positions.
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Perform a health check on the provider (e.g., ping endpoint, check auth).
        Returns:
            bool: True if provider is healthy, False otherwise.
        """
        pass
