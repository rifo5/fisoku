import os
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
# Testler gerçek kayıtlara asla dokunmaz: uygulama içe aktarılmadan geçici klasöre yönlendirilir
os.environ["FISOKU_VERI"] = tempfile.mkdtemp(prefix="fisoku-test-")
