from __future__ import annotations

import uvicorn

from .app import create_app
from .config import loadSettings


def main() -> None:
    settings = loadSettings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, ws="none")


if __name__ == "__main__":
    main()
