# conftest.py at repo root
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# put the repo root at the front so `import files_data_pytorch` works
sys.path.insert(0, str(ROOT))
