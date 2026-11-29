import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from xtuml_go.compiler import compile_source

source = Path("counter.xtuml").read_text(encoding="utf-8")
result = compile_source(source)

Path("generated.go").write_text(result.output, encoding="utf-8")

print("Generated successfully!")
print(result.output)
