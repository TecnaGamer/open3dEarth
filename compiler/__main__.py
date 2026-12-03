"""Entry point for `python3 -I compiler ...` (run from the repository root).

`python3 -I -m compiler` cannot work: isolated mode never puts the working directory on sys.path. Running the
package directory puts the package dir itself at sys.path[0]; replace it with its parent so only the `compiler`
package (not its submodules as top-level names) is importable.
"""
import sys
from pathlib import Path

_pkg = Path(__file__).resolve().parent
if sys.path and Path(sys.path[0]).resolve() == _pkg:
    sys.path[0] = str(_pkg.parent)
elif str(_pkg.parent) not in sys.path:
    sys.path.insert(0, str(_pkg.parent))

from compiler.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
