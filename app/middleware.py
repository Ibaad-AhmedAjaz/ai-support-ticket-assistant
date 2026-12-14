
import os

from dotenv import load_dotenv
from starlette.responses import JSONResponse


load_dotenv()


MAX_REQUEST_SIZE = int(
    os.getenv("MAX_REQUEST_SIZE", "65536")
)

if MAX_REQUEST_SIZE < 1:
    raise ValueError(
        "MAX_REQUEST_SIZE must be positive."
    )


class SecurityMiddleware:
    """Enforce request size limits and HTTP security headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        # Apply security protections only to HTTP requests
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secure_send(message):

            if message["type"] == "http.response.start":

                headers = list(
                    message.get("headers", [])
                )

                security_headers = [
                    (
                        b"x-content-type-options",
                        b"nosniff"
                    ),
                    (
                        b"x-frame-options",
                        b"DENY"
                    ),
                    (
                        b"referrer-policy",
                        b"no-referrer"
                    ),
                    (
                        b"permissions-policy",
                        b"camera=(), microphone=(), geolocation=()"
                    ),
                    (
                        b"cache-control",
                        b"no-store"
                    )
                ]

                existing_names = {
                    name.lower()
                    for name, value in headers
                }

                for name, value in security_headers:

                    if name not in existing_names:
                        headers.append((name, value))

                message["headers"] = headers

            await send(message)

        async def reject_request(status_code, detail):

            response = JSONResponse(
                status_code=status_code,
                content={"detail": detail}
            )

            await response(
                scope,
                receive,
                secure_send
            )

        # Check the declared request size
        request_headers = dict(
            scope.get("headers", [])
        )

        content_length = request_headers.get(
            b"content-length"
        )

        if content_length is not None:

            try:
                declared_size = int(content_length)

                if declared_size < 0:
                    raise ValueError

            except ValueError:

                await reject_request(
                    400,
                    "Invalid Content-Length header."
                )

                return

            if declared_size > MAX_REQUEST_SIZE:

                await reject_request(
                    413,
                    "Request body is too large."
                )

                return

        # Read and validate the actual request body
        body = bytearray()

        while True:

            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":
                continue

            chunk = message.get("body", b"")

            if len(body) + len(chunk) > MAX_REQUEST_SIZE:

                await reject_request(
                    413,
                    "Request body is too large."
                )

                return

            body.extend(chunk)

            if not message.get("more_body", False):
                break

        body_delivered = False

        async def replay_receive():

            nonlocal body_delivered

            if not body_delivered:

                body_delivered = True

                return {
                    "type": "http.request",
                    "body": bytes(body),
                    "more_body": False
                }

            return await receive()

        # Forward the validated request to FastAPI
        await self.app(
            scope,
            replay_receive,
            secure_send
        )
