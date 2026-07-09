
import builtins
import logging
import io
import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import from Reporting module
from Reporting import reports
from Reporting import auth
from Reporting import order_tracking
from Reporting import outstanding_report
from Reporting import daily_summary
from Reporting import callout_report
from Reporting import csleadtime_report
from Reporting import ptodt_tracker
from Reporting import current_workorder_status
from Reporting import dispatch
from Reporting import fsc_report

# Get routers from Reporting modules
reports_router = reports.router
auth_router = auth.router
tracking_router = order_tracking.router
outstanding_router = outstanding_report.router
daily_summary_router = daily_summary.router
callout_router = callout_report.router
csleadtime_router = csleadtime_report.router
ptodt_router = ptodt_tracker.router
current_workorder_router = current_workorder_status.router
dispatch_router = dispatch.router
fsc_router = fsc_report.router

# Import from Packing - New organized structure
from Packing.routes.database_routes import router as packinglist_db_router
from Packing.routes.packing_list_routes import router as packing_list_router
from Packing.routes.auth_routes import router as packing_auth_router
from Packing.routes.settings_routes import router as settings_router

# Import unified authentication (uses visitorpass.users table)
from unified_auth import router as unified_auth_router



_orig_print = builtins.print


def _safe_print(*args, **kwargs) -> None:
    try:
        _orig_print(*args, **kwargs)
    except UnicodeEncodeError:
        safe_args = [
            str(arg).encode("ascii", "backslashreplace").decode("ascii")
            for arg in args
        ]
        _orig_print(*safe_args, **kwargs)


builtins.print = _safe_print

_orig_emit = logging.StreamHandler.emit


def _safe_emit(self, record):
    try:
        return _orig_emit(self, record)
    except UnicodeEncodeError:
        try:
            safe_msg = record.getMessage().encode("ascii", "backslashreplace").decode("ascii")
            record.msg = safe_msg
            record.args = ()
        except Exception:
            record.msg = "Logging message contained non-encodable characters."
            record.args = ()
        return _orig_emit(self, record)


logging.StreamHandler.emit = _safe_emit

try:
    stdout_reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(stdout_reconfigure):
        stdout_reconfigure(encoding="utf-8", errors="backslashreplace")
    stderr_reconfigure = getattr(sys.stderr, "reconfigure", None)
    if callable(stderr_reconfigure):
        stderr_reconfigure(encoding="utf-8", errors="backslashreplace")
except Exception:
    # Fallback for environments where reconfigure is unavailable or fails.
    try:
        if getattr(sys.stdout, "buffer", None) is not None:
            sys.stdout = io.TextIOWrapper(
                sys.stdout.buffer, encoding="utf-8", errors="backslashreplace", line_buffering=True
            )
        if getattr(sys.stderr, "buffer", None) is not None:
            sys.stderr = io.TextIOWrapper(
                sys.stderr.buffer, encoding="utf-8", errors="backslashreplace", line_buffering=True
            )
    except Exception:
        pass

app = FastAPI(title="Reporting Dashboard API", version="1.0.0")

# Prevent Swagger/OpenAPI caching - ensures production shows same endpoints as localhost
@app.middleware("http")
async def no_cache_openapi(request, call_next):
    response = await call_next(request)
    if request.url.path in ("/openapi.json", "/docs", "/redoc"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response

# CORS Configuration - Allow all origins (no IP restrictions)
# This allows access from any IP address or domain
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://.*",  # Match all HTTP/HTTPS origins (any IP, any domain, any port)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Unified authentication (uses visitorpass.users table) - Add first for priority
app.include_router(unified_auth_router, prefix="/api")

app.include_router(reports_router, prefix="/api/reports")
app.include_router(auth_router, prefix="/api")  # Legacy Reporting auth (deprecated)
app.include_router(tracking_router, prefix="/api")
app.include_router(outstanding_router, prefix="/api")
app.include_router(daily_summary_router, prefix="/api")
app.include_router(callout_router, prefix="/api")
app.include_router(csleadtime_router, prefix="/api")
app.include_router(ptodt_router, prefix="/api")
app.include_router(current_workorder_router, prefix="/api")
app.include_router(dispatch_router, prefix="/api")
app.include_router(fsc_router, prefix="/api")
app.include_router(packing_list_router, prefix="/api")
app.include_router(packinglist_db_router, prefix="/api")
app.include_router(packing_auth_router, prefix="/api")
app.include_router(settings_router, prefix="/api")


# Deploy verification: list all API routes (helps verify production matches localhost)
@app.get("/api/deploy-check")
def deploy_check():
    """Verify all routes are registered - compare localhost vs production"""
    routes = []
    for route in app.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if path is not None and methods is not None:
            for method in methods - {"HEAD", "OPTIONS"}:
                routes.append(f"{method} {path}")
    return {"success": True, "total_routes": len(routes), "routes": sorted(routes)}