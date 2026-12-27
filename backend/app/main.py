import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import models
from app.database import Base, engine
from app.security import verify_access_token

from app.routes.auth import router as auth_router
from app.routes.leads import router as leads_router
from app.routes.applications import router as applications_router
from app.routes.mentors import router as mentors_router
from app.routes.matching_profiles import router as matching_profiles_router
from app.routes.assignments import router as assignments_router
from app.routes.assignment_workflow import router as assignment_workflow_router
from app.routes.enrollments import router as enrollments_router
from app.routes.payments import router as payments_router
from app.routes.onboarding import router as onboarding_router
from app.routes.monitoring import router as monitoring_router


# ==========================================
# 1. DATABASE INITIALISATION
# ==========================================

Base.metadata.create_all(bind=engine)


# ==========================================
# 2. CREATE FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="RISE Student-Mentor Operations Hub",
    description=(
        "An automated student admissions, "
        "mentor management, payment and "
        "onboarding platform."
    ),
    version="0.10.0",
)


# ==========================================
# 3. CORS CONFIGURATION
# ==========================================

default_origins = (
    "http://localhost:5173,"
    "http://127.0.0.1:5173,"
    "http://localhost:5174,"
    "http://127.0.0.1:5174"
)

origins_setting = os.getenv("FRONTEND_ORIGINS", default_origins)
allowed_origins = [
    origin.strip()
    for origin in origins_setting.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# 4. ADMIN API ACCESS CONTROL
# ==========================================

# Public routes required by the student portal and external demo workflows.
# The mock payment webhook is intentionally public for this local prototype;
# a real payment provider must use signature verification before production.
PUBLIC_API_ROUTES = {
    ("POST", "/api/auth/login"),
    ("POST", "/api/leads"),
    ("POST", "/api/leads/"),
    ("POST", "/api/applications/public"),
    ("GET", "/api/matching/taxonomy"),
    ("POST", "/api/payments/webhook/mock"),
}


@app.middleware("http")
async def require_admin_for_api(request: Request, call_next):
    path = request.url.path
    method = request.method.upper()

    # Non-API routes, CORS preflight and explicit public routes remain accessible.
    if (
        not path.startswith("/api/")
        or method == "OPTIONS"
        or (method, path) in PUBLIC_API_ROUTES
    ):
        return await call_next(request)

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    payload = verify_access_token(token) if scheme.lower() == "bearer" else None

    if not payload:
        return JSONResponse(
            status_code=401,
            content={"detail": "Administrator authentication required."},
            headers={"WWW-Authenticate": "Bearer"},
        )

    request.state.admin_username = payload["sub"]
    return await call_next(request)


# ==========================================
# 5. REGISTER APPLICATION ROUTERS
# ==========================================

app.include_router(auth_router)
app.include_router(leads_router)
app.include_router(applications_router)
app.include_router(mentors_router)
app.include_router(matching_profiles_router)
app.include_router(assignments_router)
app.include_router(assignment_workflow_router)
app.include_router(enrollments_router)
app.include_router(payments_router)
app.include_router(onboarding_router)
app.include_router(monitoring_router)


# ==========================================
# 6. HOME ENDPOINT
# ==========================================

@app.get("/", tags=["Home"])
async def home() -> dict[str, str]:
    return {
        "message": "Welcome to RISE Operations Hub!",
        "status": "Application is running",
    }


# ==========================================
# 7. HEALTH CHECK
# ==========================================

@app.get("/health", tags=["Monitoring"])
async def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "application": "RISE Operations Hub",
    }
