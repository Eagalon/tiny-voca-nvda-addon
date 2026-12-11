"""Text normalisation for the 14 voices: numbers, dates, times, money and units -> words in the language around them.

  from indic_text import normalize
  normalize("மீட்டிங் 5 pm-க்கு, கட்டணம் ₹250", "ta")
"""
from .normalize_hi import normalize_hi
from .normalize_indic import normalize

__all__ = ["normalize", "normalize_hi"]
