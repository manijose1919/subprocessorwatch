"""SubProcessorWatch — vendor sub-processor & DPA drift monitoring.

The ``core`` package is the standalone Free tier. Paid capabilities live in
``modules/`` and register themselves into the core :class:`Registry` at load
time. The core never imports from ``modules`` — see ``loader.py``.
"""

__version__ = "1.0.0"
