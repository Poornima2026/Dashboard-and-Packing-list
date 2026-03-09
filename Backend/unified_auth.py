# unified_auth.py
# Unified Authentication System using packinglist.users table
# Works for both Reporting and Packing modules

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from database import get_packinglist_connection
import jwt
from datetime import datetime, timedelta
from typing import Optional
import os
import bcrypt

router = APIRouter()
security = HTTPBearer()

# JWT Configuration - Use environment variable
SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'change_this_to_strong_random_key_in_production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 480  # 8 hours

def to_bool(value) -> bool:
    """Convert DB values to bool safely even if column missing"""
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

def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    # Generate salt and hash password
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    """
    Verify password against bcrypt hash
    Supports both $2b$ (Python bcrypt) and $2y$ (Laravel bcrypt) formats
    Also supports legacy SHA-256 format for migration
    """
    try:
        # Convert Laravel $2y$ to $2b$ for bcrypt compatibility
        if hashed.startswith('$2y$'):
            hashed = '$2b$' + hashed[4:]

        # Verify using bcrypt
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        # Fallback for old SHA-256 hashes during migration
        try:
            import hashlib
            if ':' in hashed:
                salt, hash_value = hashed.split(':')
                return hashlib.sha256((password + salt).encode()).hexdigest() == hash_value
        except:
            pass
        return False

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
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
        return int(user_id)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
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
                "SELECT * FROM users WHERE user_id = %s LIMIT 1",
                (current_user_id,),
            )

            result = cursor.fetchone()
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            packing_access = to_bool(result.get('packing_access'))
            admin_access = to_bool(result.get('admin_access'))

            if not (packing_access or admin_access):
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
                "SELECT * FROM users WHERE user_id = %s LIMIT 1",
                (current_user_id,),
            )

            result = cursor.fetchone()
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            reporting_access = to_bool(result.get('reporting_access'))
            admin_access = to_bool(result.get('admin_access'))

            if not (reporting_access or admin_access):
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
                "SELECT * FROM users WHERE user_id = %s LIMIT 1",
                (current_user_id,),
            )

            result = cursor.fetchone()
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            if not to_bool(result.get('admin_access')):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admin access required"
                )
            return current_user_id
    finally:
        conn.close()

# Pydantic Models
class UserLogin(BaseModel):
    email: str  # Email is used as username in visitorpass.users table
    password: str

class UserRegister(BaseModel):
    name: str
    email: str
    password: str
    department_id: int
    role_id: int

class UserResponse(BaseModel):
    id: int
    username: str
    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    packing_access: bool = False
    reporting_access: bool = False
    admin_access: bool = False

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

# Authentication Endpoints
@router.post("/auth/login", response_model=Token)
def login(user_credentials: UserLogin):
    """Unified login for both Reporting and Packing modules using packinglist.users table"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Find user by email (email is used as username)
            cursor.execute(
                "SELECT * FROM users WHERE email = %s LIMIT 1",
                (user_credentials.email,),
            )

            user = cursor.fetchone()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password"
                )
            
            # Verify password (already bcrypt encrypted in Laravel format)
            password_field = user.get('password')
            if not password_field:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password"
                )
            
            if not verify_password(user_credentials.password, password_field):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password"
                )
            
            # Update last_login if column exists (optional)
            try:
                cursor.execute("""
                    UPDATE users
                    SET last_login = NOW()
                    WHERE user_id = %s
                """, (user['user_id'],))
                conn.commit()
            except Exception as e:
                # If last_login column doesn't exist, continue anyway
                print(f"[INFO] last_login column not available: {e}")

            # Create access token
            access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
            access_token = create_access_token(
                data={"sub": str(user['user_id'])},
                expires_delta=access_token_expires
            )

            # Prepare user response (access columns are integers: 1 or 0)
            user_response = UserResponse(
                id=user['user_id'],
                username=user.get('email') or user.get('username') or user_credentials.email,
                name=user.get('name'),
                email=user.get('email'),
                role=user.get('role'),
                packing_access=to_bool(user.get('packing_access')),
                reporting_access=to_bool(user.get('reporting_access')),
                admin_access=to_bool(user.get('admin_access')),
            )
            
            return Token(
                access_token=access_token,
                token_type="bearer",
                user=user_response
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}"
        )
    finally:
        conn.close()

@router.post("/auth/register", response_model=UserResponse)
def register(user_data: UserRegister):
    """Register new user in packinglist.users table"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Check if email already exists
            cursor.execute("SELECT user_id FROM users WHERE email = %s", (user_data.email,))
            if cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already registered"
                )

            # Hash the password
            hashed_password = hash_password(user_data.password)

            # Get role information to set access permissions
            role_name = None
            packing_access = 1  # Default to 1 (has access)
            reporting_access = 1  # Default to 1 (has access)
            admin_access = 0  # Default to 0 (no admin access)

            # Try to get role name from packinglist database (if role_id is provided)
            if user_data.role_id:
                try:
                    # Use the same connection since we're already connected to packinglist
                    cursor.execute(
                        "SELECT name, code, packing_access, reporting_access, admin_access FROM roles WHERE id = %s",
                        (user_data.role_id,)
                    )
                    role = cursor.fetchone()
                    if role:
                        role_name = role.get('name') or role.get('code')
                        # Use role permissions if available
                        packing_access = to_bool(role.get('packing_access', 1))
                        reporting_access = to_bool(role.get('reporting_access', 1))
                        admin_access = to_bool(role.get('admin_access', 0))
                except Exception as e:
                    print(f"[INFO] Could not fetch role from packinglist database: {e}")
                    role_name = "packing_admin"  # Default role

            # Insert new user into packinglist.users table
            cursor.execute("""
                INSERT INTO users (
                    name, email, password, role,
                    packing_access, reporting_access, admin_access,
                    is_active, department_id, role_id
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                user_data.name,
                user_data.email,
                hashed_password,
                role_name,
                1 if packing_access else 0,
                1 if reporting_access else 0,
                1 if admin_access else 0,
                1,  # is_active = 1
                user_data.department_id,
                user_data.role_id
            ))
            conn.commit()

            # Get the newly created user
            cursor.execute("SELECT * FROM users WHERE email = %s", (user_data.email,))
            new_user = cursor.fetchone()

            if not new_user:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to create user"
                )

            return UserResponse(
                id=new_user['user_id'],
                username=new_user.get('email'),
                name=new_user.get('name'),
                email=new_user.get('email'),
                role=new_user.get('role'),
                packing_access=to_bool(new_user.get('packing_access')),
                reporting_access=to_bool(new_user.get('reporting_access')),
                admin_access=to_bool(new_user.get('admin_access'))
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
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
                "SELECT * FROM users WHERE user_id = %s LIMIT 1",
                (current_user_id,),
            )

            user = cursor.fetchone()

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            return UserResponse(
                id=user['user_id'],
                username=user.get('email') or user.get('username'),
                name=user.get('name'),
                email=user.get('email'),
                role=user.get('role'),
                packing_access=to_bool(user.get('packing_access')),
                reporting_access=to_bool(user.get('reporting_access')),
                admin_access=to_bool(user.get('admin_access')),
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user info: {str(e)}"
        )
    finally:
        conn.close()

@router.post("/auth/logout")
def logout(current_user_id: int = Depends(verify_token)):
    """Logout user (client should discard token)"""
    return {"message": "Successfully logged out"}

@router.get("/auth/modules")
def get_user_modules(current_user_id: int = Depends(verify_token)):
    """Get user's module access"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM users WHERE user_id = %s LIMIT 1",
                (current_user_id,),
            )

            user = cursor.fetchone()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )
            
            # Access columns are integers: 1 = has access, 0 = no access
            packing_access = to_bool(user.get('packing_access')) or to_bool(user.get('packing_module'))
            reporting_access = to_bool(user.get('reporting_access')) or to_bool(user.get('reporting_module'))
            admin_access = to_bool(user.get('admin_access')) or to_bool(user.get('is_admin'))
            
            modules = []
            if packing_access or admin_access:
                modules.append('packing')
            if reporting_access or admin_access:
                modules.append('reporting')
            if admin_access:
                modules.append('admin')
            
            return {
                "status": "ok",
                "modules": modules,
                "role": user.get('role'),
                "packing_access": packing_access,
                "reporting_access": reporting_access,
                "admin_access": admin_access
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user modules: {str(e)}"
        )
    finally:
        conn.close()

