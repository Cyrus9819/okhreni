from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.security import decode_token
from app.models.user import User
bearer = HTTPBearer(auto_error=False)
def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    if not credentials: raise HTTPException(401, "Authentication required")
    subject = decode_token(credentials.credentials)
    if not subject: raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, int(subject))
    if not user or not user.is_active: raise HTTPException(401, "User unavailable")
    return user
def admin_user(user: User = Depends(current_user)):
    if user.role != "admin": raise HTTPException(403, "Administrator access required")
    return user
