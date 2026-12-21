"""TCG Vision engine.

The engine *reports observations*; it never decides game state, writes to the database or talks
to frontend components. Its only output is the observation contract in ``contracts``.
"""

__version__ = "0.1.0"
CONTRACT_VERSION = "0.1"
