import os,logging
from logging.handlers import RotatingFileHandler
from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


app = Flask(__name__)
log_dir='/home/user/eKYC_OCR/instance/logs'

if not os.path.exists(log_dir):
    os.makedirs(log_dir)

file_handler=RotatingFileHandler(
    os.path.join(log_dir,'ekyc.log'),
    maxBytes=5*1024*1024,
    backupCount=5,
    encoding='utf-8'
)
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter(
    "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
))
# Nếu trong app logger đã có handler là RotatingFileHandler thì không thêm nữa để tránh trùng lặp còn chưa có thì thêm file RotatingFileHandler
if not any(isinstance(handler, RotatingFileHandler) for handler in app.logger.handlers):
    app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)


load_dotenv()
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('SQLALCHEMY_DATABASE_URI')
app.config['EKYC_API_URL'] = os.getenv('EKYC_API_URL')
app.config['EKYC_API_KEY'] = os.getenv('EKYC_API_KEY')
# Cấu hình JSON trả về không chứa ký tự ASCII
app.json.ensure_ascii = False
app.json.sort_keys = False
app.config['MAX_FILE_SIZE'] = 3 * 1024 * 1024

limiter= Limiter(
    app=app,
    key_func=get_remote_address,
    storage_uri="memory://",
    headers_enabled=True #đính kèm thông tin giới hạn cho phản hồi client
)
db = SQLAlchemy(app)
login= LoginManager(app)

from ekycapp import models,index
from flask_wtf.csrf import CSRFProtect
csrf = CSRFProtect(app)

login.login_view = 'login_my_user'

if __name__ == '__main__':
    app.run(debug=True,port=5000,ssl_context=('127.0.0.1.crt', '127.0.0.1.key'))  # Chạy ứng dụng Flask với SSL

   
