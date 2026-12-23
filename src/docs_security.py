import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from src.config import get_settings

basic = HTTPBasic(realm="API documentation")


def verify_docs_credentials(
    credentials: HTTPBasicCredentials = Depends(basic),
) -> None:
    """Allow access only with the documentation login and password from settings.

    Raises:
        HTTPException: 401 if the credentials are wrong.
    """
    settings = get_settings()
    username_ok = secrets.compare_digest(
        credentials.username.encode(), settings.DOCS_USERNAME.encode()
    )
    password_ok = secrets.compare_digest(
        credentials.password.encode(), settings.DOCS_PASSWORD.encode()
    )
    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect login or password.",
            headers={"WWW-Authenticate": 'Basic realm="API documentation"'},
        )


router = APIRouter(
    dependencies=[Depends(verify_docs_credentials)], include_in_schema=False
)


@router.get("/openapi.json")
async def openapi_schema(request: Request) -> JSONResponse:
    return JSONResponse(request.app.openapi())


@router.get("/docs")
async def swagger_ui(request: Request) -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{request.app.title} - Swagger UI",
        swagger_ui_parameters={"persistAuthorization": True},
    )


@router.get("/redoc")
async def redoc(request: Request) -> HTMLResponse:
    return get_redoc_html(
        openapi_url="/openapi.json", title=f"{request.app.title} - ReDoc"
    )
