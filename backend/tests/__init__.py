import os
import sys

# Ensure backend root is in Python sys.path so modules like config, database, routes can be imported
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
