from fastapi import APIRouter, Request

router = APIRouter()

# Legacy login endpoint - now redirects to unified auth
# This is kept for backward compatibility but should use /api/auth/login instead
@router.post("/login")
def login(data: dict, request: Request):
    """
    Legacy login endpoint - DEPRECATED
    Please use /api/auth/login instead which uses visitorpass.users table
    """
    return {
        "status": "error", 
        "msg": "This endpoint is deprecated. Please use /api/auth/login with your visitorpass database credentials."
    }
