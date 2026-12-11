from ekycapp.models import User, UserRole
from flask_login import current_user, login_required
from flask import abort
from functools import wraps

def is_admin(user):
    return user.role == UserRole.ADMIN.value

def is_staff(user):
    return user.role == UserRole.STAFF.value

def has_ocr_permission(user):
    return user.can_use_ocr and (is_staff(user) or is_admin(user))

def admin_permission_required(func):
    @wraps(func)
    @login_required
    def wrapper(*args, **kwargs):
        if not is_admin(current_user):
            abort(403, description="Bạn không có quyền truy cập vào trang quản trị này.")  
        return func(*args, **kwargs) 
    return wrapper

def ocr_permission_required(func):
    @wraps(func)
    @login_required
    def wrapper(*args, **kwargs):
        if not has_ocr_permission(current_user):
            abort(403, description="Bạn không có quyền truy cập vào trang này.")  
        return func(*args, **kwargs)
    return wrapper
