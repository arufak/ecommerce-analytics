"""Run the whole pipeline: generate data -> build warehouse -> validate -> dashboard."""
import subprocess
import sys

STEPS = [
    "src/generate_data.py",
    "src/build_warehouse.py",
    "tests/validate_warehouse.py",
    "src/dashboard.py",
]

for step in STEPS:
    print(f"\n=== {step} ===")
    result = subprocess.run([sys.executable, step])
    if result.returncode != 0:
        sys.exit(f"Step failed: {step}")
print("\nDone. Open reports/dashboard.html")
