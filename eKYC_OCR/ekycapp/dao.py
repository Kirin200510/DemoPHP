from ekycapp.models import User, UserRole, OCRAuditlog, OCRLookup
from ekycapp import db,app
from ekycapp.services.audit_crypto import AuditCrypto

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

def delete_user(user_id):
    user = db.session.get(User, int(user_id))
    if user is None:
        return "Không tìm thấy người dùng"
    if user.role != UserRole.STAFF.value:
        return "Chỉ có thể xóa tài khoản nhân viên"
    
    db.session.delete(user)
    db.session.commit()
    return "Tài khoản nhân viên đã được xóa thành công"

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
        print("Kiểu ảnh:", front_image.content_type, back_image.content_type)
        if len_front == 0 or len_back == 0:
            return "Ảnh tải lên không hợp lệ hoặc bị rỗng"
        elif len_front > int(max_file_size) or len_back > int(max_file_size):
            return "Kích thước 1 trong 2 ảnh vượt quá giới hạn 3MB"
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
        raise ValueError(f"Lỗi khi tạo lịch sử tra cứu: {str(e)}")

def save_ocr_audit(lookup_id, response, ekyc_duration_ms=None):
    audit_crypto = AuditCrypto()
    result = response.get("result") if isinstance(response, dict) else {}
    before = result.get("before", {}).get("data", {})
    after= result.get("after", {}).get("data", {})
    try:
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
        raise ValueError(f"Lỗi khi lưu kết quả trả về API ekyc: {str(e)}")

def update_ocr_lookup(lookup_id, status, analysis, duration_ms=None):
    lookup = db.session.get(OCRLookup, int(lookup_id))
    if lookup is None:
        return "Không tìm thấy lịch sử tra cứu"
    try:
        lookup.status = status
        if duration_ms is not None:
            lookup.duration_ms = duration_ms
        if analysis is not None:
            audit_crypto = AuditCrypto()
            lookup.analysis_encrypted = audit_crypto.encrypt_json(analysis)
        
        db.session.commit()
        return lookup
    except ValueError as e:
        db.session.rollback() 
        app.logger.error("event=ocr_lookup_update_failed | lookup_id=%s | error=%s", lookup.id, str(e))
        raise e
        

def get_ocr_lookups_by_user(user_id):
    audit_crypto = AuditCrypto()
    lookups=db.session.query(OCRLookup).filter_by(user_id=int(user_id)).order_by(OCRLookup.created_at.desc()).all()
    for lookup in lookups:
        lookup.analysis_decrypted = None
        if lookup.analysis_encrypted:
            try:
                lookup.analysis_decrypted = audit_crypto.decrypt_json(lookup.analysis_encrypted)
            except ValueError as e:
                lookup.analysis_decrypted = None
                app.logger.error("event=ocr_lookup_decrypt_failed | lookup_id=%s | error=%s", lookup.id, str(e))
                raise e
    return lookups

def get_ocr_audits_by_lookups(lookups):
    audit_crypto = AuditCrypto()
    audits=db.session.query(OCRAuditlog).filter(OCRAuditlog.lookup_id.in_([lookup.id for lookup in lookups])).all()
    for audit in audits:
        audit.response_decrypted = None
        if audit and audit.response_encrypted:
            try:
                audit.response_decrypted = audit_crypto.decrypt_json(audit.response_encrypted)
            except ValueError as e:
                audit.response_decrypted = None
                app.logger.error("event=ocr_audit_decrypt_failed | audit_id=%s | error=%s", audit.id, str(e))
                raise e
    return audits
