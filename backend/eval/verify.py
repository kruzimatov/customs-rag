"""Free checks before any paid run, in one command: unit tests, every eval selftest, then the stage report.

  python -m eval.verify                          tests and selftests
  python -m eval.verify GOLDEN RUN [BASE]        also the stage report of RUN (paired against BASE)

No API calls. Stops at the first failure.
"""
import importlib
import subprocess
import sys
from pathlib import Path


def selftest_modules() -> list[str]:
    """eval modules that define selftest(); read as text first so no other module is imported."""
    return sorted(p.stem for p in Path(__file__).parent.glob("*.py") if p.stem != "verify" and "\ndef selftest(" in p.read_text())


def main(args: list[str]) -> None:
    if subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"]).returncode:
        sys.exit("unit tests failed")
    for name in selftest_modules():
        print(f"selftest {name}: ", end="", flush=True)
        importlib.import_module(f"eval.{name}").selftest()
    if args:
        from eval.stages import report

        report(*args)


if __name__ == "__main__":
    main(sys.argv[1:])
