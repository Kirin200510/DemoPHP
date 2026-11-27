from datetime import datetime
from flask import Flask, render_template, request, url_for
from werkzeug.utils import redirect
from ekycapp import dao, app, login, db
from flask_login import login_user,current_user, logout_user, login_required
from ekycapp.perms import admin_permission_required, ocr_permission_required
from ekycapp.services.ocr_service import VNNICOCRProvider, OCRServiceError
from ekycapp.services.ocr_normalize import OCRNormalize
from ekycapp.services.ocr_merge import merge_ocr_data
from ekycapp.services.ai_analysis import AIAnalysisError,AIAnalysisService
from ekycapp.models import User, UserRole, OCRAuditlog
from ekycapp import limiter
from flask_limiter.util import get_remote_address
from ekycapp.services.ocr_logging import log_ekyc_result


@login.user_loader
def get_user(user_id):
    return dao.get_user_by_id(user_id)

@app.route('/login',methods=['GET','POST'])
def login_my_user():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    error=None

    if request.method=='POST':
        username=request.form.get('username') or ''
        password=request.form.get('password') or ''
        result = dao.validate_login(username, password)
        if isinstance(result, User):
            login_user(result)
            return redirect("/")
        else:
            error=result

    return render_template("login.html",error=error)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login_my_user'))

@app.route('/')
@login_required
def index():
    return render_template("index.html", user=current_user)

@app.route('/ocr', methods=['GET', 'POST'])
@ocr_permission_required
@limiter.limit("10 per minute", key_func=lambda: current_user.get_id(),methods=["POST"])
@limiter.limit("10 per minute", key_func=lambda: get_remote_address(),methods=["POST"])
def ocr_page():
    error=None
    result=None
    status="failed"
    normalize_result=None
    merge_result=None
    analysis_result=None
    audit_saved=False
    duration_ms=None
    ekyc_duration_ms=None
    api_attempt=None
    #tính thời gian thực hiện OCR và tra cứu
    if request.method == 'POST':
        start_time = datetime.now()
        # Tạo lịch sử OCRLookup
        lookup=dao.create_ocr_lookup(current_user.id, duration_ms=round((datetime.now() - start_time).total_seconds() * 1000,2))
        try:
            front_image = request.files.get('front_image') or None
            back_image = request.files.get('back_image') or None
            result_validate=dao.validate_image_inputs(front_image, back_image)
            if result_validate != "valid image":
                # ghi log
                app.logger.warning("event=ocr_image_validation_failed | lookup_id=%s | error=%s", lookup.id, result_validate)   
                error=result_validate
            else:
                ocr_provider=VNNICOCRProvider(api_url=app.config.get('EKYC_API_URL'), api_key=app.config.get('EKYC_API_KEY'))
                api_attempt=True # biến tạm để ghi log số lần gọi API ở finally nếu có lỗi bị ngắt
                result,ekyc_duration_ms=ocr_provider.recognize(front_image, back_image)
                dao.save_ocr_audit(lookup.id,result,ekyc_duration_ms)
                audit_saved=True
                normalizer=OCRNormalize()
                normalize_result=normalizer.normalize(result)
                if normalize_result["success"]==True:
                    merge_result=merge_ocr_data(normalize_result)
                    if isinstance(merge_result,dict) and merge_result != {}:
                        ai_service=AIAnalysisService()
                        analysis_result=ai_service.analyze(merge_result)
                        status="success"
                        app.logger.info("event=ocr_analysis_success | lookup_id=%s", lookup.id)
                else:
                    #lỗi fr5
                    for error_item in normalize_result["errors"]:
                        error=f"Mã lỗi: {error_item['code']}, loại: {error_item['category']}, ý nghĩa: {error_item['message']}"

        except OCRServiceError as e:
            error=str(e)
        except ValueError as e:
            app.logger.error("event=ocr_normalization_error | lookup_id=%s | error=%s", lookup.id, str(e))
        except AIAnalysisError as e:
            app.logger.error("event=ocr_analysis_error | lookup_id=%s | error=%s", lookup.id, str(e))
            error=str(e)
            
        finally:
            if lookup:
                if api_attempt:
                    log_ekyc_result(lookup.id,result,ekyc_duration_ms=ekyc_duration_ms,api_error=(result is None))
                try:
                    # lưu response khi bị lỗi
                    if  not audit_saved: 
                        dao.save_ocr_audit(lookup.id,result)

                    dao.update_ocr_lookup(
                        lookup_id=lookup.id, 
                        status=status, 
                        analysis=analysis_result,
                        duration_ms = round((datetime.now() - start_time).total_seconds() * 1000,2)
                    )
                except Exception as e:
                    error=str(e)
        

    return render_template("ocr.html", error=error,result=result, normalize_result=normalize_result, merge_result=merge_result, analysis_result=analysis_result, duration_ms=duration_ms)

@app.route('/ocr/history')
@login_required
def ocr_history():
    lookups=None
    audits=None
    try:
        lookups=dao.get_ocr_lookups_by_user(current_user.id)
        if lookups:
            audits=dao.get_ocr_audits_by_lookups(lookups)
    except Exception as e:
        return render_template("ocr_history.html", lookups=lookups, audits=audits, error=str(e))
    return render_template("ocr_history.html", lookups=lookups, audits=audits, error=None)

# Bắt lỗi 429 khi vượt quá giới hạn
@app.errorhandler(429)
def ratelimit_handler(e):
    return render_template('ocr.html', error="Bạn đã vượt quá giới hạn số lần gửi yêu cầu. Vui lòng thử lại sau.",result=None), 429

# Phần chức năng của admin
@app.route('/admin/users',methods=['GET'])
@admin_permission_required
def admin_users():
    users = dao.get_all_staff()
    return render_template("admin/admin_users.html", users=users)

@app.route('/admin/users/create', methods=['POST'])
@admin_permission_required
def create_user():
    error=None
    username = request.form.get('username') or ''
    password = request.form.get('password') or ''
    full_name = request.form.get('full_name') or ''
    can_use_ocr = request.form.get('can_use_ocr')
    if can_use_ocr == 'on':
        can_use_ocr = True
    else:
        can_use_ocr = False
    
    result = dao.create_staff_account(username, password, full_name, can_use_ocr)
    if isinstance(result, User):
        return redirect(url_for('admin_users'))
    else:
        error=result
        users = dao.get_all_staff()
        return render_template("admin/admin_users.html", users=users, error=error)

@app.route('/admin/users/<int:user_id>/update_ocr_permission', methods=['POST'])
@admin_permission_required
def update_user_ocr_permission(user_id):
    can_use_ocr = request.form.get('can_use_ocr')
    result = dao.update_ocr_permission(user_id, can_use_ocr)
    if isinstance(result, User):
        error=None
    else:
        error=result
        
    users = dao.get_all_staff()
    return render_template("admin/admin_users.html", users=users, error=error)





