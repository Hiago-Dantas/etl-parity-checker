"""ETL parity checker: compare a legacy table/query with its replacement."""
from .core import ParityResult, compare, fetch

__all__ = ["ParityResult", "compare", "fetch"]
__version__ = "0.1.0"
