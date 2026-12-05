from ekycapp.models import User, UserRole, OCRAuditlog, OCRLookup
from ekycapp import db,app
from ekycapp.services.audit_crypto import AuditCrypto
from sqlalchemy.orm import selectinload
from PIL import Image, UnidentifiedImageError

def get_user_by_id(user_id):
    return db.session.get(User, int(user_id))

def validate_login(username,password):
    username=username.strip()
    password=password.strip()
    if username=='' or password=='':
        return "Username or password cannot be empty"
    else: 
        user=db.session.query(User).filter_by(username=username).first()
        if user is None:
            return "Tên tài khoản không tồn tại"
        elif not user.check_password(password):
            return "Mật khẩu không đúng"
        elif not user.is_active:
            return "Tài khoản đã bị vô hiệu hóa"
        else:
            return user
        
# lấy danh sách nhân viên
def get_all_staff():
    return db.session.query(User).filter_by(role=UserRole.STAFF.value).all()

#tạo tài khoản nhân viên mới
def create_staff_account(username, password, full_name, can_use_ocr=False):
    username=username.strip()
    password=password.strip()
    full_name=full_name.strip()
    if password=='':
        return "Mật khẩu không được điền ký tự khoảng trắng"
    if username=='' or full_name=='':
        return "Thiếu thông tin để tạo tài khoản"
    
    existing_user = db.session.query(User).filter_by(username=username).first()
    if existing_user:
        return "Tên tài khoản đã tồn tại"
    elif len(password) < 6:
        return "Mật khẩu phải có ít nhất 6 ký tự"


    new_user = User(
        username=username,
        full_name=full_name,
        can_use_ocr=can_use_ocr,
        role=UserRole.STAFF.value
    )
    new_user.set_password(password)
    
    db.session.add(new_user)
    db.session.commit()
    
    return new_user

def update_ocr_permission(user_id, can_use_ocr):
    user = db.session.get(User, int(user_id))
    if user is None:
        return "Không tìm thấy người dùng"
    if user.role != UserRole.STAFF.value:
        return "Chỉ có thể cập nhật quyền OCR cho nhân viên"
    
    if can_use_ocr=='True':
        user.can_use_ocr = True
    else:
        user.can_use_ocr = False
    db.session.commit()

    return user

def update_active_status(user_id, is_active):
    user = db.session.get(User, int(user_id))
    if user is None:
        return "Không tìm thấy người dùng"
    if user.role != UserRole.STAFF.value:
        return "Chỉ có thể cập nhật trạng thái hoạt động cho nhân viên"
    
    if is_active=='True':
        user.is_active = True
    else:
        user.is_active = False
    db.session.commit()

    return user

def validate_image_inputs(front_image, back_image):
    max_file_size = app.config['MAX_FILE_SIZE']
    if front_image is None or back_image is None:
        return "Cần tải lên cả ảnh mặt trước và mặt sau"
    elif front_image.filename == '' or back_image.filename == '':
        return "Tên tệp ảnh không hợp lệ"
    elif not (front_image.content_type in ['image/jpeg', 'image/png'] and back_image.content_type in ['image/jpeg', 'image/png']):
        return "Chỉ chấp nhận định dạng ảnh JPEG, JPG hoặc PNG"
    else:
        len_front=len(front_image.read())
        len_back=len(back_image.read())
        front_image.seek(0) 
        back_image.seek(0)  # Reset con trỏ tệp về đầu 
        if len_front == 0 or len_back == 0:
            return "Ảnh tải lên không hợp lệ hoặc bị rỗng"
        elif len_front > int(max_file_size) or len_back > int(max_file_size):
            return "Kích thước 1 trong 2 ảnh vượt quá giới hạn 3MB"
        try:
            for image in (front_image, back_image):
                with Image.open(image) as img:
                    if img.format not in ['JPEG', 'PNG']:
                        return "Nội dung file không phải là ảnh PNG/JPG hợp lệ"
                    img.verify()
        except (UnidentifiedImageError,OSError, ValueError):
            return "Ảnh tải lên không hợp lệ hoặc bị hỏng"
        finally:
            front_image.seek(0)
            back_image.seek(0)
    return "valid image"

# tạo lịch sử tra cứu
def create_ocr_lookup(user_id,duration_ms=None):
    try:
        new_lookup = OCRLookup(
            user_id=user_id,
            status="pending",
            duration_ms=duration_ms
        )
        db.session.add(new_lookup)
        db.session.commit()
        
        return new_lookup
    except Exception as e:
        db.session.rollback()
        app.logger.error("event=ocr_lookup_creation_failed | error=%s", str(e))
        raise ValueError("Lỗi khi tạo lịch sử tra cứu") 

def save_ocr_audit(lookup_id, response, ekyc_duration_ms=None):
    try:
        audit_crypto = AuditCrypto()
        result = response.get("result") if isinstance(response, dict) else {}
        result = result if isinstance(result, dict) else {}
        before =(result.get("before") or {}).get("data") or {}
        after= (result.get("after") or {}).get("data") or {}
        new_audit = OCRAuditlog(
            lookup_id=lookup_id,
            before_request_id=before.get("request_id"),
            after_request_id=after.get("request_id"),
            before_result_code=before.get("result_code"),
            after_result_code=after.get("result_code"),
            response_encrypted=audit_crypto.encrypt_json(response),
            ekyc_duration=ekyc_duration_ms,
            response_code=response.get("code") if isinstance(response, dict) else None
        )
        db.session.add(new_audit)
        db.session.commit()
        
        return new_audit
    except Exception as e:
        db.session.rollback()
        app.logger.error("event=ocr_audit_save_failed | lookup_id=%s | error=%s", lookup_id, str(e))
        raise ValueError("Lỗi khi lưu kết quả trả về API ekyc")

def update_ocr_lookup(lookup_id, status, analysis, duration_ms=None):
    try:
        lookup = db.session.get(OCRLookup, int(lookup_id))
        if lookup is None:
            raise ValueError("Không tìm thấy lịch sử tra cứu")
        lookup.status = status
        if duration_ms is not None:
            lookup.duration_ms = duration_ms
        if analysis is not None:
            audit_crypto = AuditCrypto()
            lookup.analysis_encrypted = audit_crypto.encrypt_json(analysis)
        
        db.session.commit()
        return lookup
    except Exception as e:
        db.session.rollback() 
        app.logger.error("event=ocr_lookup_update_failed | lookup_id=%s | error=%s", lookup_id, str(e))
        raise ValueError("Lỗi khi cập nhật kết quả phân tích OCR")
        

def get_ocr_lookups_by_user(user_id):
    audit_crypto = AuditCrypto()
    lookups=db.session.query(OCRLookup).options(selectinload(OCRLookup.audit)).filter_by(user_id=int(user_id)).order_by(OCRLookup.created_at.desc()).all()
    for lookup in lookups:
        lookup.analysis_decrypted = None
        if lookup.analysis_encrypted:
            try:
                lookup.analysis_decrypted = audit_crypto.decrypt_json(lookup.analysis_encrypted)
            except ValueError as e:
                lookup.analysis_decrypted = None
                app.logger.error("event=ocr_lookup_decrypt_failed | lookup_id=%s | error=%s", lookup.id, str(e))
        
        if lookup.audit:
            lookup.audit.response_decrypted = None
            if lookup.audit.response_encrypted:
                try:
                    lookup.audit.response_decrypted = audit_crypto.decrypt_json(lookup.audit.response_encrypted)
                except ValueError as e:
                    lookup.audit.response_decrypted = None
                    app.logger.error("event=ocr_audit_decrypt_failed | audit_id=%s | error=%s", lookup.audit.id, str(e))
    return lookups


def get_statistic_lookup():
    total_lookups=db.session.query(OCRLookup).count()
    total_success=db.session.query(OCRLookup).filter_by(status="success").count()
    total_failed=db.session.query(OCRLookup).filter_by(status="failed").count()
    total_average_duration_success=db.session.query(db.func.avg(OCRLookup.duration_ms)).filter(OCRLookup.status == "success").scalar() or 0
    total_average_duration_failed=db.session.query(db.func.avg(OCRLookup.duration_ms)).filter(OCRLookup.status == "failed").scalar() or 0
    total_average_duration= {
        "success": round(total_average_duration_success, 2),
        "failed": round(total_average_duration_failed, 2)
    }
    total_average_ekyc_duration=db.session.query(db.func.avg(OCRAuditlog.ekyc_duration)).scalar() or 0
    total_average_ekyc_duration=round(total_average_ekyc_duration, 2)
    return {
        "total_lookups":total_lookups,
        "total_foreach_status":[
            total_success,
            total_failed,
            total_lookups - total_success - total_failed
        ],
        "total_average_duration":total_average_duration,
        "total_average_ekyc_duration":total_average_ekyc_duration
    }
