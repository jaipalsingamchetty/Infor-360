import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("INFOR360_DATA", tempfile.mkdtemp(prefix="infor360_test_"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
