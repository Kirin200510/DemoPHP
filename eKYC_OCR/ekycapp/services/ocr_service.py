import os,requests,time
from abc import ABC, abstractmethod
from ekycapp.decorators import measure_time
from flask import current_app as app
class OCRServiceError(Exception):
    pass
class OCRProvider(ABC):
    @abstractmethod
    def recognize(self, front_image, back_image):
        pass

class VNNICOCRProvider(OCRProvider):
    def __init__(self, api_url, api_key):
        self.api_url = api_url
        self.api_key = api_key
    @measure_time
    def recognize(self, front_image, back_image):
        if self.api_url is None or self.api_key is None:
            raise OCRServiceError("Thông tin cấu hình dịch vụ OCR chưa được thiết lập.")
        headers={
            "X-API-Key": self.api_key
        }
        front_image={
            "filename": front_image.filename,
            "content":  front_image.read(),
            "content_type": front_image.content_type
        }
        back_image={
            "filename": back_image.filename,
            "content": back_image.read(),
            "content_type": back_image.content_type
        }
        files={
            "data_image[1]": (
                front_image["filename"],
                front_image["content"],
                front_image["content_type"]
            ),
            "data_image[2]": (
                back_image["filename"],
                back_image["content"],
                back_image["content_type"]
            )
        }
        MAX_API_TIME=10
        timeout_time=MAX_API_TIME+ time.perf_counter()

        for attempt in range(2):  # Cơ chế  retry 
            remaining=timeout_time - time.perf_counter()
            if remaining <= 0:
                raise OCRServiceError("Dịch vụ OCR xử lý quá thời gian cho phép.")
            try:
                response = requests.post(self.api_url, headers=headers, files=files, timeout=remaining)
                response.encoding='utf-8'
                if 500 <= response.status_code < 600 and attempt == 0:
                    app.logger.warning("ekyc_api_ocr_response_code_error_retry, attempt=%s, retry=%s", attempt+1, 2)
                    continue
                response.raise_for_status()  # Kiểm tra lỗi HTTP
                try:
                    codes=[]
                    data=response.json()
                    result=data.get("result")
                    if isinstance(result, dict):
                        for key in ("before","after"): 
                            side=result.get(key)
                            side_data=side.get("data") if isinstance(side, dict) else None
                            side_code=side_data.get("result_code") if isinstance(side_data, dict) and "result_code" in side_data else None
                                
                            if side_code is not None:
                                codes.append(side_code)
                    if 501 in codes:
                        return data
                    if 500 in codes and attempt==0:
                        app.logger.warning("ekyc_api_ocr_response_result_code_error_retry, attempt=%s, retry=%s", attempt+1, 2)
                        continue
                    return data
                    
                except ValueError: 
                    app.logger.error("ekyc_api_invalid_json_response, status_code=%s", response.status_code)
                    raise OCRServiceError("Dữ liệu JSON trả về từ dịch vụ OCR không hợp lệ.")
            except requests.Timeout:
                if attempt==0:
                    app.logger.warning("ekyc_api_timeout_retry, attempt=%s, retry=%s", attempt+1, 2)
                    continue
                app.logger.error("ekyc_api_timeout_failed, attempt=%s, retry=%s", attempt+1, 2)
                raise OCRServiceError("Dịch vụ OCR không phản hồi sau 2 lần thử.")
            except requests.RequestException as e:
                app.logger.error("ekyc_api_request_exception, error=%s", str(e))
                raise OCRServiceError(f"Lỗi khi gọi dịch vụ OCR: {e}")
            
