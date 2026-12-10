"""Allow running via `python3 -m manuscript_pipeline`."""
import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
