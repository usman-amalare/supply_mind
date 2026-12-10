"""``python -m supplymind`` starts the API; use ``python -m supplymind.worker`` for jobs."""

from __future__ import annotations

import sys


def main() -> int:
    print(
        "Use `uvicorn supplymind.main:create_app --factory` for the API "
        "or `python -m supplymind.worker` for the job worker.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
