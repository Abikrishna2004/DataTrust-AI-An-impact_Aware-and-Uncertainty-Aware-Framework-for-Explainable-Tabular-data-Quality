import logging
import time
import uuid
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

# ContextVar for coroutine-safe request ID propagation
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def get_request_id() -> str:
    """Retrieve current request ID from context."""
    return request_id_ctx.get()


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware attaching a unique request ID to context, headers, and logs."""

    def __init__(self, app: Callable[..., Any]) -> None:
        super().__init__(app)
        self.logger = logging.getLogger("datatrust.access")

    async def dispatch(self, request: Request, call_next: Callable[[Request], Any]) -> Response:
        # Honor client-supplied X-Request-ID or generate new UUID4
        req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        token = request_id_ctx.set(req_id)

        start_time = time.perf_counter()

        try:
            response: Response = await call_next(request)
            process_time = time.perf_counter() - start_time
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Process-Time"] = f"{process_time:.4f}"

            self.logger.info(
                f"{request.method} {request.url.path} status={response.status_code} "
                f"duration={process_time:.4f}s"
            )
            return response
        finally:
            request_id_ctx.reset(token)
