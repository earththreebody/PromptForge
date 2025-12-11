import sys
import os

# Ensure src is in path so we can import promptforge even if not installed
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from promptforge.app import main

if __name__ == "__main__":
    main()
