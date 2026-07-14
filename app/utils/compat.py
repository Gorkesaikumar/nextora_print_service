"""Compatibility layer for FastAPI, Pydantic, and SQLAlchemy.

Provides drop-in support when external packages are installed, while offering
robust Python standard-library fallbacks for offline environments and unit testing.
"""

import json
from typing import Any, Callable, Dict, List, Optional


# --- Pydantic Compatibility ---
try:
    from pydantic import BaseModel, Field
except ImportError:
    class Field:  # type: ignore
        def __init__(self, default: Any = None, *, default_factory: Optional[Callable] = None, **kwargs: Any):
            self.default = default
            self.default_factory = default_factory

    class BaseModel:  # type: ignore
        """Standard-library fallback for Pydantic BaseModel."""

        def __init__(self, **kwargs: Any):
            for cls in reversed(self.__class__.__mro__):
                for k, v in cls.__dict__.items():
                    if not k.startswith("_"):
                        if isinstance(v, Field):
                            val = v.default_factory() if v.default_factory is not None else v.default
                            setattr(self, k, val)
                        elif not callable(v) and not isinstance(v, (classmethod, staticmethod, property)):
                            setattr(self, k, v)

            for k, v in kwargs.items():
                setattr(self, k, v)

        def dict(self) -> Dict[str, Any]:
            result = {}
            for k, v in self.__dict__.items():
                if not k.startswith("_") and not isinstance(v, Field):
                    if hasattr(v, "dict") and callable(v.dict):
                        result[k] = v.dict()
                    elif isinstance(v, list):
                        result[k] = [
                            item.dict() if hasattr(item, "dict") and callable(item.dict) else item
                            for item in v
                        ]
                    elif isinstance(v, dict):
                        result[k] = {
                            key: val.dict() if hasattr(val, "dict") and callable(val.dict) else val
                            for key, val in v.items()
                        }
                    else:
                        result[k] = v
            return result

        def model_dump(self) -> Dict[str, Any]:
            return self.dict()


# --- SQLAlchemy Compatibility ---
try:
    from sqlalchemy import (
        Column,
        Integer,
        String,
        Text,
        Boolean,
        DateTime,
        create_engine,
    )
    from sqlalchemy.orm import declarative_base, sessionmaker, Session
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False

    class Column:  # type: ignore
        def __init__(self, *args: Any, **kwargs: Any):
            self.args = args
            self.kwargs = kwargs

    def Integer() -> str:
        return "INTEGER"

    def String(*args: Any) -> str:
        return "TEXT"

    def Text() -> str:
        return "TEXT"

    def Boolean() -> str:
        return "INTEGER"

    def DateTime() -> str:
        return "TEXT"

    def declarative_base() -> Any:
        class Base:
            metadata: Any = None
        return Base

    class Session:  # type: ignore
        pass


# --- FastAPI Compatibility ---
class TestResponse:
    """HTTP TestResponse wrapper."""

    def __init__(self, status_code: int, data: Any):
        self.status_code = status_code
        self._data = data

    def json(self) -> Any:
        if isinstance(self._data, dict):
            return self._data
        if isinstance(self._data, str):
            try:
                return json.loads(self._data)
            except Exception:
                return self._data
        return self._data


try:
    from fastapi import FastAPI, APIRouter, Request, Response, status
    from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
    from fastapi.testclient import TestClient
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

    class PlainTextResponse:  # type: ignore
        def __init__(self, content: str = "", status_code: int = 200, media_type: str = "text/plain"):
            self.content = content
            self.status_code = status_code
            self.media_type = media_type

    class StreamingResponse:  # type: ignore
        def __init__(self, content: Any = None, status_code: int = 200, media_type: str = "application/octet-stream", headers: Optional[Dict[str, str]] = None):
            self.content = content
            self.status_code = status_code
            self.media_type = media_type
            self.headers = headers or {}

    class Request:  # type: ignore
        def __init__(self, client_host: str = "127.0.0.1", headers: Optional[Dict[str, str]] = None):
            self.client = type("Client", (), {"host": client_host})()
            self.headers = headers or {}

    class Response:  # type: ignore
        def __init__(self, content: Any = None, status_code: int = 200):
            self.content = content
            self.status_code = status_code

    class JSONResponse(Response):  # type: ignore
        def __init__(self, content: Any, status_code: int = 200):
            super().__init__(content=content, status_code=status_code)

    class APIRouter:  # type: ignore
        def __init__(self, prefix: str = "", tags: Optional[List[str]] = None):
            self.prefix = prefix
            self.routes: List[Dict[str, Any]] = []

        def get(self, path: str, **kwargs: Any) -> Callable:
            def decorator(func: Callable) -> Callable:
                self.routes.append({"method": "GET", "path": path, "handler": func})
                return func
            return decorator

        def post(self, path: str, **kwargs: Any) -> Callable:
            def decorator(func: Callable) -> Callable:
                self.routes.append({"method": "POST", "path": path, "handler": func})
                return func
            return decorator

        def put(self, path: str, **kwargs: Any) -> Callable:
            def decorator(func: Callable) -> Callable:
                self.routes.append({"method": "PUT", "path": path, "handler": func})
                return func
            return decorator

        def delete(self, path: str, **kwargs: Any) -> Callable:
            def decorator(func: Callable) -> Callable:
                self.routes.append({"method": "DELETE", "path": path, "handler": func})
                return func
            return decorator

    class AppState:  # type: ignore
        pass

    class FastAPI:  # type: ignore
        def __init__(self, title: str = "App", version: str = "1.0.0", description: str = ""):
            self.title = title
            self.version = version
            self.description = description
            self.routers: List[APIRouter] = []
            self.middlewares: List[Callable] = []
            self.state = AppState()

        def include_router(self, router: APIRouter) -> None:
            self.routers.append(router)

        def middleware(self, middleware_type: str) -> Callable:
            def decorator(func: Callable) -> Callable:
                self.middlewares.append(func)
                return func
            return decorator

    class TestClient:  # type: ignore
        """Lightweight HTTP TestClient for unit testing endpoints without external dependencies."""

        __test__ = False

        def __init__(self, app: FastAPI):
            self.app = app

        def _dispatch(self, method: str, url: str, headers: Optional[Dict[str, str]] = None, json_data: Any = None, client_host: str = "127.0.0.1") -> TestResponse:
            req = Request(client_host=client_host, headers=headers)
            for mw in self.app.middlewares:
                resp = mw(req, lambda r: None)
                if resp is not None:
                    return TestResponse(resp.status_code, resp.content)

            import inspect
            from urllib.parse import parse_qs
            url_path, _, query_str = url.partition("?")
            query_params = {k: v[0] for k, v in parse_qs(query_str).items()} if query_str else {}

            for router in self.app.routers:
                for route in router.routes:
                    if route["method"].upper() != method.upper():
                        continue
                    full_path = (router.prefix + route["path"]).replace("//", "/")
                    path_matched = False
                    path_kwargs = {}
                    if url_path == full_path or url_path == route["path"]:
                        path_matched = True
                    elif "{" in route["path"]:
                        route_parts = route["path"].strip("/").split("/")
                        url_parts = url_path.strip("/").split("/")
                        if len(route_parts) == len(url_parts):
                            match = True
                            for r_part, u_part in zip(route_parts, url_parts):
                                if r_part.startswith("{") and r_part.endswith("}"):
                                    path_kwargs[r_part[1:-1]] = u_part
                                elif r_part != u_part:
                                    match = False
                                    break
                            if match:
                                path_matched = True

                    if path_matched:
                        handler = route["handler"]
                        sig = inspect.signature(handler)
                        kwargs = dict(path_kwargs)
                        for param_name in sig.parameters:
                            if param_name in query_params:
                                kwargs[param_name] = query_params[param_name]
                        if "payload" in sig.parameters and json_data is not None:
                            kwargs["payload"] = json_data
                        elif "body" in sig.parameters and json_data is not None:
                            kwargs["body"] = json_data
                        elif len(sig.parameters) == 1 and json_data is not None and not kwargs:
                            param_name = next(iter(sig.parameters))
                            kwargs[param_name] = json_data

                        try:
                            result = handler(**kwargs)
                            return TestResponse(200, result)

                        except Exception as e:
                            return TestResponse(400, {"error": str(e)})

            return TestResponse(404, {"error": "Not found"})


        def get(self, url: str, headers: Optional[Dict[str, str]] = None, client_host: str = "127.0.0.1") -> TestResponse:
            return self._dispatch("GET", url, headers=headers, client_host=client_host)

        def post(self, url: str, json: Any = None, headers: Optional[Dict[str, str]] = None, client_host: str = "127.0.0.1") -> TestResponse:
            return self._dispatch("POST", url, headers=headers, json_data=json, client_host=client_host)

        def put(self, url: str, json: Any = None, headers: Optional[Dict[str, str]] = None, client_host: str = "127.0.0.1") -> TestResponse:
            return self._dispatch("PUT", url, headers=headers, json_data=json, client_host=client_host)

        def delete(self, url: str, headers: Optional[Dict[str, str]] = None, client_host: str = "127.0.0.1") -> TestResponse:
            return self._dispatch("DELETE", url, headers=headers, client_host=client_host)
