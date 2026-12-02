import logging
from flask import current_app as app

def log_ekyc_result(lookup_id,response,ekyc_duration_ms=None,api_error=False):
    if api_error and not isinstance(response, dict):
        level=logging.ERROR
        status="failed"
        code=None
        app.logger.log(level,"ekyc_api_ocr_response | lookup_id=%s | status=%s | code=%s | duration_ekyc_ms=%s", lookup_id, status, code, ekyc_duration_ms)
    elif response.get("code") != 200:
        level=logging.ERROR
        status="failed"
        code=response.get("code")
        app.logger.log(level,"ekyc_api_ocr_response | lookup_id=%s | status=%s | code=%s | duration_ekyc_ms=%s", lookup_id, status, code, ekyc_duration_ms)
    else:
        result=response.get("result")
        if not isinstance(result, dict):
            level=logging.ERROR
            status="failed"
            code=None
            app.logger.log(level,"ekyc_api_ocr_response | lookup_id=%s | status=%s | code=%s | duration_ekyc_ms=%s", lookup_id, status, code, ekyc_duration_ms)
        else:
            for key in ("before","after"):
                side=result.get(key)
                side_data=side.get("data") if isinstance(side, dict) else None

                side_code=side_data.get("result_code") if isinstance(side_data, dict) and "result_code" in side_data else None
                if side_code is None:
                    level=logging.ERROR
                    status="failed"

                elif 501 == side_code:
                    level=logging.CRITICAL
                    status="failed"
                elif 500 == side_code:
                    level=logging.ERROR
                    status="failed"
                elif 401 == side_code or 201 == side_code:
                    level=logging.WARNING
                    status="failed"
                elif 402 == side_code or 200 == side_code:
                    level=logging.INFO
                    status="success"
                else:
                    level=logging.ERROR
                    status="failed"
                app.logger.log(level,"ekyc_api_ocr_response | lookup_id=%s | side=%s | result_code=%s | status=%s | duration_ekyc_ms=%s", lookup_id, key, side_code, status, ekyc_duration_ms)
