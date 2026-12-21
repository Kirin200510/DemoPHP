import os,requests,time
from abc import ABC, abstractmethod
from ekycapp.decorators import measure_time
from flask import current_app as app
import asyncio
import httpx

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

    async def call_ekyc_api(self,headers,files,lookup_id=None):
        loop=asyncio.get_running_loop()
        MAX_API_TIME=8.5
        timeout_time=loop.time() + MAX_API_TIME
        async with httpx.AsyncClient() as client:
            for attempt in range(2):  # Cơ chế retry
                remaining=timeout_time - loop.time()
                if remaining <= 0:
                    raise OCRServiceError("Dịch vụ OCR xử lý quá thời gian cho phép.")
                try:
                    start=loop.time()
                    response = await client.post(self.api_url, headers=headers, files=files, timeout=remaining)
                    app.logger.info("event=ekyc_api_duration_ms | lookup_id=%s | attempt=%s | duration_ms=%.2f", lookup_id, attempt+1, (loop.time()-start)*1000)
                    response.encoding='utf-8'
                    if 500 <= response.status_code < 600 and attempt == 0:
                        app.logger.warning("event=ekyc_api_ocr_response_code_error_retry | lookup_id=%s | attempt=%s | retry=%s", lookup_id, attempt+1, 2)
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
                            app.logger.warning("event=ekyc_api_ocr_response_result_code_error_retry | lookup_id=%s | attempt=%s | retry=%s", lookup_id, attempt+1, 2)
                            continue
                        return data
                        
                    except ValueError: 
                        app.logger.error("event=ekyc_api_invalid_json_response | lookup_id=%s | status_code=%s", lookup_id, response.status_code)
                        raise OCRServiceError("Dữ liệu JSON trả về từ dịch vụ OCR không hợp lệ.")
                except httpx.TimeoutException:
                    if attempt==0:
                        app.logger.warning("event=ekyc_api_timeout_retry | lookup_id=%s | attempt=%s | retry=%s", lookup_id, attempt+1, 2)
                        continue
                    app.logger.error("event=ekyc_api_timeout_failed | lookup_id=%s | attempt=%s | retry=%s", lookup_id, attempt+1, 2)
                    raise OCRServiceError("Dịch vụ OCR không phản hồi sau 2 lần thử.")
                except httpx.RequestError as e:
                    app.logger.error("event=ekyc_api_request_exception | lookup_id=%s | error=%s", lookup_id, str(e))
                    raise OCRServiceError("Lỗi khi gọi dịch vụ eKYC OCR")
                
                    
    @measure_time
    def recognize(self, front_image, back_image, lookup_id=None):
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
        try:
            return asyncio.run(asyncio.wait_for(self.call_ekyc_api(headers, files, lookup_id), timeout=8.5))
        except asyncio.TimeoutError:
            app.logger.error("event=ekyc_api_timeout_error | lookup_id=%s | timeout=%.2f", lookup_id, 8.5 )
            raise OCRServiceError("Dịch vụ OCR xử lý quá thời gian cho phép.")
        except httpx.HTTPError as e:
            app.logger.error("event=ekyc_api_http_error | lookup_id=%s | error=%s", lookup_id, str(e))
            raise OCRServiceError("Lỗi HTTP khi gọi dịch vụ eKYC OCR")
        