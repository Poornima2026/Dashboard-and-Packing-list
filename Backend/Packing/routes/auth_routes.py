# packing_auth.py
# Authentication system for Packing Module

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from database import get_packinglist_connection
import bcrypt
import hashlib
import jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

router = APIRouter()
security = HTTPBearer()

# JWT Configuration
SECRET_KEY = "packing_module_secret_key_2024"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Role configuration
DEFAULT_ROLES = [
    {
        "id": 1,
        "code": "report_user",
        "name": "Reporting User",
        "description": "Access to reporting dashboards only",
        "packing_access": False,
        "reporting_access": True,
        "admin_access": False,
    },
    {
        "id": 2,
        "code": "packing_admin",
        "name": "Packing Admin",
        "description": "Full access to packing list with admin privileges",
        "packing_access": True,
        "reporting_access": False,
        "admin_access": True,
    },
    {
        "id": 3,
        "code": "packer",
        "name": "Packer",
        "description": "Standard packing list operations",
        "packing_access": True,
        "reporting_access": False,
        "admin_access": False,
    },
    {
        "id": 4,
        "code": "cs_report",
        "name": "CS Report User",
        "description": "Customer service reporting access",
        "packing_access": False,
        "reporting_access": True,
        "admin_access": False,
    },
]

ROLE_ALIAS_MAP = {
    "reporting_operator": "report_user",
    "reporting_manager": "report_user",
    "reporting_admin": "report_user",
    "report_user": "report_user",
    "packing_admin": "packing_admin",
    "admin": "packing_admin",
    "packing_manager": "packing_admin",
    "packing_operator": "packer",
    "packer": "packer",
    "csreport": "cs_report",
    "cs_report": "cs_report",
    "cs_report_user": "cs_report",
}


def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Verify password against bcrypt (with legacy fallback)"""
    if not hashed:
        return False

    try:
        if hashed.startswith("$2"):
            return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        pass

    # Legacy salted SHA-256 support
    try:
        salt, hash_value = hashed.split(":")
        return hashlib.sha256((password + salt).encode()).hexdigest() == hash_value
    except ValueError:
        return False


def bool_from_db(value) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, bytes):
        value = value.decode(errors="ignore")
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "t", "yes", "y")
    return bool(value)


def ensure_auth_tables():
    """Create roles/users tables if missing and seed default roles"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS roles (
                    id INT PRIMARY KEY,
                    code VARCHAR(50) UNIQUE NOT NULL,
                    name VARCHAR(100) NOT NULL,
                    description TEXT,
                    packing_access BOOLEAN DEFAULT FALSE,
                    reporting_access BOOLEAN DEFAULT FALSE,
                    admin_access BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(150) NOT NULL UNIQUE,
                    password VARCHAR(255) NOT NULL,
                    role_id INT NULL,
                    role VARCHAR(100),
                    department_id INT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    packing_access BOOLEAN DEFAULT FALSE,
                    reporting_access BOOLEAN DEFAULT FALSE,
                    admin_access BOOLEAN DEFAULT FALSE,
                    last_login TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (role_id) REFERENCES roles(id)
                )
                """
            )

            # Seed default roles
            for role in DEFAULT_ROLES:
                cursor.execute(
                    """
                    INSERT INTO roles (id, code, name, description, packing_access, reporting_access, admin_access)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        name = VALUES(name),
                        description = VALUES(description),
                        packing_access = VALUES(packing_access),
                        reporting_access = VALUES(reporting_access),
                        admin_access = VALUES(admin_access)
                    """,
                    (
                        role["id"],
                        role["code"],
                        role["name"],
                        role["description"],
                        role["packing_access"],
                        role["reporting_access"],
                        role["admin_access"],
                    ),
                )
        conn.commit()
    finally:
        conn.close()


def resolve_role(cursor, role_id: Optional[int] = None, role_code: Optional[str] = None):
    """Fetch role from DB using id or code"""
    if role_id:
        cursor.execute("SELECT * FROM roles WHERE id = %s", (role_id,))
        role = cursor.fetchone()
        if role:
            return role

    if role_code:
        normalized = ROLE_ALIAS_MAP.get(role_code, role_code)
        cursor.execute(
            "SELECT * FROM roles WHERE code = %s OR name = %s LIMIT 1",
            (normalized, normalized),
        )
        role = cursor.fetchone()
        if role:
            return role

    return None


def map_permissions(user_row: Dict[str, Any]) -> Dict[str, bool]:
    """Combine user stored permissions with role defaults"""
    packing_access = bool_from_db(
        user_row.get("packing_access")
        if user_row.get("packing_access") is not None
        else user_row.get("role_packing_access")
    )
    reporting_access = bool_from_db(
        user_row.get("reporting_access")
        if user_row.get("reporting_access") is not None
        else user_row.get("role_reporting_access")
    )
    admin_access = bool_from_db(
        user_row.get("admin_access")
        if user_row.get("admin_access") is not None
        else user_row.get("role_admin_access")
    )
    return {
        "packing_access": packing_access,
        "reporting_access": reporting_access,
        "admin_access": admin_access,
    }


def format_user_response(user_row: Dict[str, Any]) -> Dict[str, Any]:
    perms = map_permissions(user_row)
    return {
        "user_id": user_row["user_id"],
        "name": user_row["name"],
        "email": user_row["email"],
        "role_id": user_row.get("role_id"),
        "role_code": user_row.get("role_code") or user_row.get("role"),
        "role_name": user_row.get("role_name"),
        "role": user_row.get("role_code") or user_row.get("role") or user_row.get("role_name"),
        "department_id": user_row.get("department_id"),
        "department_name": user_row.get("department_name"),
        "is_active": bool_from_db(user_row.get("is_active")),
        "packing_access": perms["packing_access"],
        "reporting_access": perms["reporting_access"],
        "admin_access": perms["admin_access"],
    }


# Ensure tables on import
try:
    ensure_auth_tables()
except Exception as e:
    print(f"[WARN] Could not ensure packing auth tables: {e}")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token"""
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user_id
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

def verify_packing_access(current_user_id: int = Depends(verify_token)):
    """Verify user has packing module access"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT u.packing_access, u.admin_access, r.packing_access AS role_packing_access, r.admin_access AS role_admin_access
                FROM users u
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.user_id = %s
                """,
                (current_user_id,),
            )
            user = cursor.fetchone()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            perms = map_permissions({
                **user,
                "role_packing_access": user.get("role_packing_access"),
                "role_admin_access": user.get("role_admin_access"),
            })

            if not (perms["packing_access"] or perms["admin_access"]):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Packing module access required"
                )
            return current_user_id
    finally:
        conn.close()

def verify_reporting_access(current_user_id: int = Depends(verify_token)):
    """Verify user has reporting module access"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT u.reporting_access, u.admin_access,
                       r.reporting_access AS role_reporting_access,
                       r.admin_access AS role_admin_access
                FROM users u
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.user_id = %s
                """,
                (current_user_id,),
            )
            user = cursor.fetchone()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            perms = map_permissions({
                **user,
                "role_reporting_access": user.get("role_reporting_access"),
                "role_admin_access": user.get("role_admin_access"),
            })

            if not (perms["reporting_access"] or perms["admin_access"]):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Reporting module access required"
                )
            return current_user_id
    finally:
        conn.close()

def verify_admin_access(current_user_id: int = Depends(verify_token)):
    """Verify user has admin access"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT u.admin_access, r.admin_access AS role_admin_access
                FROM users u
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.user_id = %s
                """,
                (current_user_id,),
            )
            user = cursor.fetchone()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            perms = map_permissions({
                **user,
                "role_admin_access": user.get("role_admin_access"),
            })

            if not perms["admin_access"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admin access required"
                )
            return current_user_id
    finally:
        conn.close()

# Pydantic Models
class UserLogin(BaseModel):
    email: str
    password: str

class UserRegister(BaseModel):
    name: str
    email: str
    password: str
    department_id: int
    role_id: Optional[int] = None
    role: Optional[str] = None
    packing_access: Optional[bool] = None
    reporting_access: Optional[bool] = None
    admin_access: Optional[bool] = None


class UserResponse(BaseModel):
    user_id: int
    name: str
    email: str
    role_id: Optional[int]
    role_code: Optional[str]
    role_name: Optional[str]
    role: Optional[str]
    department_id: Optional[int]
    department_name: Optional[str]
    is_active: bool
    packing_access: bool
    reporting_access: bool
    admin_access: bool

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

# Authentication Endpoints
@router.post("/auth/login", response_model=Token)
def login(user_credentials: UserLogin):
    """Login user and return access token"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    u.*,
                    d.name AS department_name,
                    r.id AS role_id,
                    r.code AS role_code,
                    r.name AS role_name,
                    r.packing_access AS role_packing_access,
                    r.reporting_access AS role_reporting_access,
                    r.admin_access AS role_admin_access
                FROM users u
                LEFT JOIN departments d ON u.department_id = d.id
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.email = %s AND u.is_active = TRUE
                """,
                (user_credentials.email,),
            )

            user = cursor.fetchone()

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password",
                )

            if not verify_password(user_credentials.password, user["password"]):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password",
                )

            cursor.execute(
                "UPDATE users SET last_login = NOW() WHERE user_id = %s",
                (user["user_id"],),
            )
            conn.commit()

            access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
            access_token = create_access_token(
                data={"sub": str(user["user_id"])},
                expires_delta=access_token_expires,
            )

            user_response = UserResponse(**format_user_response(user))

            return Token(
                access_token=access_token,
                token_type="bearer",
                user=user_response,
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}",
        )
    finally:
        conn.close()

@router.post("/auth/register", response_model=UserResponse)
def register(user_data: UserRegister):
    """Register new user"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT user_id FROM users WHERE email = %s", (user_data.email,))
            if cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already registered",
                )

            cursor.execute("SELECT id FROM departments WHERE id = %s", (user_data.department_id,))
            if not cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid department ID",
                )

            role = resolve_role(cursor, role_id=user_data.role_id, role_code=user_data.role)
            if not role:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid role selection",
                )

            perms = {
                "packing_access": bool_from_db(role.get("packing_access")),
                "reporting_access": bool_from_db(role.get("reporting_access")),
                "admin_access": bool_from_db(role.get("admin_access")),
            }

            cursor.execute(
                """
                INSERT INTO users (
                    name, email, password, department_id, role_id, role,
                    is_active, packing_access, reporting_access, admin_access
                )
                VALUES (%s, %s, %s, %s, %s, %s, TRUE, %s, %s, %s)
                """,
                (
                    user_data.name,
                    user_data.email,
                    hash_password(user_data.password),
                    user_data.department_id,
                    role["id"],
                    role["code"],
                    perms["packing_access"],
                    perms["reporting_access"],
                    perms["admin_access"],
                ),
            )

            user_id = cursor.lastrowid
            conn.commit()

            cursor.execute(
                """
                SELECT 
                    u.*,
                    d.name AS department_name,
                    r.id AS role_id,
                    r.code AS role_code,
                    r.name AS role_name,
                    r.packing_access AS role_packing_access,
                    r.reporting_access AS role_reporting_access,
                    r.admin_access AS role_admin_access
                FROM users u
                LEFT JOIN departments d ON u.department_id = d.id
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.user_id = %s
                """,
                (user_id,),
            )

            user = cursor.fetchone()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to retrieve created user",
                )
            return UserResponse(**format_user_response(user))

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}",
        )
    finally:
        conn.close()

@router.get("/auth/me", response_model=UserResponse)
def get_current_user(current_user_id: int = Depends(verify_token)):
    """Get current user information"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    u.*,
                    d.name AS department_name,
                    r.id AS role_id,
                    r.code AS role_code,
                    r.name AS role_name,
                    r.packing_access AS role_packing_access,
                    r.reporting_access AS role_reporting_access,
                    r.admin_access AS role_admin_access
                FROM users u 
                LEFT JOIN departments d ON u.department_id = d.id 
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.user_id = %s AND u.is_active = TRUE
            """,
                (current_user_id,),
            )

            user = cursor.fetchone()

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found",
                )

            return UserResponse(**format_user_response(user))

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user info: {str(e)}",
        )
    finally:
        conn.close()

@router.post("/auth/logout")
def logout(current_user_id: int = Depends(verify_token)):
    """Logout user (client should discard token)"""
    return {"message": "Successfully logged out"}

@router.get("/auth/users")
def get_all_users(current_user_id: int = Depends(verify_admin_access)):
    """Get all users (admin only)"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    u.*,
                    d.name AS department_name,
                    d.code AS department_code,
                    r.id AS role_id,
                    r.code AS role_code,
                    r.name AS role_name,
                    r.packing_access AS role_packing_access,
                    r.reporting_access AS role_reporting_access,
                    r.admin_access AS role_admin_access
                FROM users u 
                LEFT JOIN departments d ON u.department_id = d.id 
                LEFT JOIN roles r ON u.role_id = r.id
                ORDER BY d.name, role_name, u.name
            """
            )

            users = cursor.fetchall()
            formatted = [format_user_response(user) for user in users]

            return {"status": "ok", "users": formatted}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get users: {str(e)}",
        )
    finally:
        conn.close()

@router.get("/auth/roles")
def get_available_roles():
    """Get available roles and their descriptions"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, code, name, description, packing_access, reporting_access, admin_access
                FROM roles
                ORDER BY id
                """
            )
            rows = cursor.fetchall()

            roles = {
                row["code"]: {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "packing_access": bool_from_db(row["packing_access"]),
                    "reporting_access": bool_from_db(row["reporting_access"]),
                    "admin_access": bool_from_db(row["admin_access"]),
                }
                for row in rows
            }

            return {"status": "ok", "roles": roles}
    finally:
        conn.close()

@router.get("/auth/modules")
def get_user_modules(current_user_id: int = Depends(verify_token)):
    """Get user's module access"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    u.packing_access,
                    u.reporting_access,
                    u.admin_access,
                    u.role AS user_role_code,
                    r.code AS role_code,
                    r.name AS role_name,
                    r.packing_access AS role_packing_access,
                    r.reporting_access AS role_reporting_access,
                    r.admin_access AS role_admin_access
                FROM users u
                LEFT JOIN roles r ON u.role_id = r.id
                WHERE u.user_id = %s
            """,
                (current_user_id,),
            )

            user = cursor.fetchone()

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found",
                )

            perms = map_permissions(
                {
                    **user,
                    "role_packing_access": user.get("role_packing_access"),
                    "role_reporting_access": user.get("role_reporting_access"),
                    "role_admin_access": user.get("role_admin_access"),
                }
            )

            modules = []
            if perms["packing_access"]:
                modules.append("packing")
            if perms["reporting_access"]:
                modules.append("reporting")
            if perms["admin_access"]:
                modules.append("admin")

            role_code = user.get("role_code") or user.get("user_role_code")

            return {
                "status": "ok",
                "modules": modules,
                "role": role_code,
                "role_name": user.get("role_name"),
                "packing_access": perms["packing_access"],
                "reporting_access": perms["reporting_access"],
                "admin_access": perms["admin_access"],
            }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user modules: {str(e)}",
        )
    finally:
        conn.close()
