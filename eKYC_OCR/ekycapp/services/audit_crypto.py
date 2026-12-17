from cryptography.fernet import Fernet, InvalidToken
import os,json
from flask import current_app as app

class AuditCrypto:
    def __init__(self):
        key=os.environ.get('FERNET_KEY')

        if not key:
            raise ValueError("FERNET_KEY is not set in the environment variables.")
        self.fernet = Fernet(key.encode('utf-8'))

    def encrypt_json(self, data):
        try:
            json_data = json.dumps(data, ensure_ascii=False)
            encrypted_data = self.fernet.encrypt(json_data.encode('utf-8'))
            return encrypted_data
        except Exception as e:
            raise ValueError(f"Encryption failed: {str(e)}")

    def decrypt_json(self, encrypted_data):
        try:
            decrypted_data = self.fernet.decrypt(encrypted_data)
            json_data = decrypted_data.decode('utf-8')
            return json.loads(json_data)
        except InvalidToken as e:
            raise ValueError(f"Decryption failed: Invalid token. {str(e)}")
        except Exception as e:
            raise ValueError(f"Decryption failed: {str(e)}")
    
        