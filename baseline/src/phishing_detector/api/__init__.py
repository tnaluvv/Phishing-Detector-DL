"""Local HTTP interface for the offline URL checker."""
from contextlib import asynccontextmanager
import logging
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ..artifacts import load_prediction_run
from ..evaluation import predict_normalized
from ..settings import configured_model_path
from ..urls import normalize_url
from .research import router as research_router
from .schemas import CheckRequest, CheckResponse, ErrorResponse

logger = logging.getLogger(__name__)
INVALID = 'Enter a valid HTTP or HTTPS address with a hostname.'


def create_app(model_path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.model_path = model_path if model_path is not None else configured_model_path()
        try:
            application.state.run = load_prediction_run(application.state.model_path)
        except Exception:
            # A broken local artifact should leave the API and its readiness check available.
            logger.warning('Could not load the configured model at startup.', exc_info=True)
            application.state.run = None
        try:
            yield
        finally:
            application.state.run = None

    service = FastAPI(title='Phishing Website Detector', lifespan=lifespan)

    service.include_router(research_router)

    @service.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={'detail': INVALID})

    @service.get('/api/v1/health')
    def health(request: Request) -> dict[str, bool]:
        return {'model_ready': request.app.state.run is not None}

    @service.post(
        '/api/v1/check',
        response_model=CheckResponse,
        responses={422: {'model': ErrorResponse}, 503: {'model': ErrorResponse}},
    )
    def check(body: CheckRequest, request: Request, response: Response) -> CheckResponse:
        try:
            # JSON can encode an isolated surrogate that cannot appear in a URL.
            body.url.encode('utf-8')
            normalized = normalize_url(body.url)
        except ValueError:
            raise HTTPException(status_code=422, detail=INVALID) from None
        run = request.app.state.run
        if run is None:
            raise HTTPException(status_code=503, detail='The trained model is unavailable.')
        result = predict_normalized(normalized, *run)
        response.headers['Cache-Control'] = 'no-store'
        return CheckResponse(
            normalized_url=normalized,
            hostname=urlsplit(normalized).hostname,
            verdict=result['prediction'],
            model_name=result['model_name'],
            synthetic=result['synthetic'],
            limitation=result['limitation'],
            reason=result.get('reason'),
        )

    return service


app = create_app()
