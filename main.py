"""Main application entrypoint for Nextora Print Service.

Initializes the FastAPI application, loads settings, initializes SQLite tables,
configures logging, and starts the local Uvicorn HTTP server.
"""

import logging
import sys
from app import create_app
from app.config import ConfigurationLoader

app = create_app("config.json")


def main() -> None:
    """Launch the Nextora Print Service HTTP server."""
    config = ConfigurationLoader.load("config.json")
    logger = logging.getLogger("nextora_print_service.main")

    logger.info("Starting Nextora Print Service on %s:%d...", config.app.host, config.app.service_port)

    try:
        import uvicorn
        uvicorn.run(
            "main:app",
            host=config.app.host,
            port=config.app.service_port,
            log_level=config.logging.level.lower(),
        )
    except ImportError:
        logger.warning("Uvicorn not installed; running in lightweight standalone WSGI mode.")
        from wsgiref.simple_server import make_server

        def simple_wsgi_app(environ, start_response):
            path = environ.get("PATH_INFO", "")
            from app.utils.compat import TestClient
            client = TestClient(app)
            response = client.get(path)
            status_line = "200 OK" if response.status_code == 200 else f"{response.status_code} Error"
            headers = [("Content-type", "application/json")]
            start_response(status_line, headers)
            import json
            payload = json.dumps(response.json()).encode("utf-8")
            return [payload]

        with make_server(config.app.host, config.app.service_port, simple_wsgi_app) as httpd:
            logger.info("Serving HTTP on port %d...", config.app.service_port)
            httpd.serve_forever()


if __name__ == "__main__":
    main()
