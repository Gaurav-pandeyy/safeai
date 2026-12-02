from copy import deepcopy
from functools import lru_cache

from a2wsgi import ASGIMiddleware
from flask import Request, Response

from app import app
from wallet import configuration
from wallet.database import initialize_database

FUNCTION_PREFIX = "/server/wallet_api"
SESSION_HEADER = "X-Wallet-Session"
original_openapi = app.openapi


@lru_cache(maxsize=1)
def catalyst_openapi():
    schema = deepcopy(original_openapi())
    schema["components"]["securitySchemes"]["SessionToken"] = {
        "type": "apiKey",
        "in": "header",
        "name": SESSION_HEADER,
        "description": "Enter the raw session_token returned by sign-in.",
    }
    return schema


@lru_cache(maxsize=1)
def function_app():
    settings = configuration.settings
    settings.validate()
    if not settings.hosted_database:
        raise RuntimeError("The Catalyst wallet function requires DATABASE_URL")
    if not settings.session_store_url:
        raise RuntimeError("The Catalyst wallet function requires SESSION_STORE_URL")
    initialize_database()
    app.openapi = catalyst_openapi
    return ASGIMiddleware(app)


def handler(request: Request) -> Response:
    environ = request.environ.copy()
    # Catalyst may strip the function prefix before calling the handler.
    path = environ["PATH_INFO"]
    if path == FUNCTION_PREFIX or path.startswith(FUNCTION_PREFIX + "/"):
        environ["PATH_INFO"] = path[len(FUNCTION_PREFIX):] or "/"
    environ["SCRIPT_NAME"] = FUNCTION_PREFIX
    session_token = request.headers.get(SESSION_HEADER)
    environ.pop("HTTP_AUTHORIZATION", None)
    if session_token:
        environ["HTTP_AUTHORIZATION"] = "Bearer " + session_token
    return Response.from_app(function_app(), environ, buffered=True)
