from flask import current_app as app
class OCRNormalizeError(Exception):
    pass

class OCRNormalize:
    RESULT_CODES={
        200:("OK","Xử  lý thành công"),
        401:("ID Blur or covered","vùng ID bị mờ hoặc che lấp"),
        402:("ID Blur or covered","vùng ID bị mờ hoặc che lấp"),
        201:("Wrong passport format","Sai định dạng hộ chiếu"),
        500:("OCR service error","Lỗi hệ thống"),
        501:("Not active server","License chưa được kích hoạt")
    }
    TYPE_DOCUMENT={
        "CCCD":"Căn cước công dân",
        "NEW ID":"CMND 12 số ",
        "OLD ID":"CMND 9 số ",
        "PASSPORT":"Hộ chiếu",
        "DRIVER LICENSE OLD":"GPLX thẻ cũ",
        "DRIVER LICENSE PET":"GPLX thẻ nhựa",
        "CHIP ID":"CCCD gắn chip",
        "POLICE ID": "Thẻ công an",
        "ARMY ID": "Thẻ quân đội",
    }
    ID_LOGICS={
        "0":"check not OK",
        "1":"check OK",
    }
    ID_LOGIC_MESSAGE={
        "OK":"Hợp lệ",
        "ID is expired":"ID đã hết hạn",
        "Not match province code":"Mã tỉnh không khớp",
        "Not match sex code":"Mã giới tính không khớp",
        "Not match year code":"Mã năm sinh không khớp",
        "Expiry subtract birthday not good":"CCCD gắn chip có ngày hết hạn sai logic"
    }
    ID_TYPES={
        "0":"Mặt trước",
        "1":"Mặt sau"
    }
    ID_CHECK={
        "REAL":"Thật",
        "FAKE":"Giả mạo",
        "CORNER":"Bị cắt góc",
        "CONER":"Bị cắt góc",
        "PUNCH":"Bị đục lỗ ",
        "BW":"Photocopy đen trắng"
    }
    PASSPORT_TYPES={
        "PK":"Công vụ",
        "P":"Thường"
    }
    ID_FULL={
        1:"Full",
        0:"Not full (chụp thiếu)"
    }

    def normalize_side(self, side):
        data=side.get("data")
        return {
            "document":self.TYPE_DOCUMENT.get(data.get("document")) or data.get("document"),
            "id":data.get("id"),
            "idconf":data.get("idconf"),
            "id_logic":self.ID_LOGICS.get(data.get("id_logic")) or data.get("id_logic"),
            "id_logic_message": self.ID_LOGIC_MESSAGE.get(data.get("id_logic_message")) or data.get("id_logic_message"),
            "id_check":self.ID_CHECK.get(data.get("id_check")) or data.get("id_check"),
            "name":data.get("name"),
            "nameconf":data.get("nameconf"),
            "birthday":data.get("birthday"),
            "birthdayconf":data.get("birthdayconf"),
            "sex":data.get("sex"),
            "sexconf":data.get("sexconf"),
            "hometown":data.get("hometown"),
            "hometownconf":data.get("hometownconf"),
            "address":data.get("address"),
            "addressconf":data.get("addressconf"),
            "province":data.get("province"),
            "district":data.get("district"),
            "precinct":data.get("precinct"),
            "expiry":data.get("expiry"),
            "expiryconf":data.get("expiryconf"),
            "id_type":self.ID_TYPES.get(data.get("id_type")) or data.get("id_type"),
            "ethnicity":data.get("ethnicity"),
            "religion":data.get("religion"),
            "religionconf":data.get("religionconf"),
            "issue_date":data.get("issue_date"),
            "issue_date_conf":data.get("issue_date_conf"),
            "issue_by":data.get("issue_by"),
            "issue_by_conf":data.get("issue_by_conf"),
            "country":data.get("country"),
            "national":data.get("national"),
            "class":data.get("class"),
            "optional_data":data.get("optional_data"),
            "passport_type":self.PASSPORT_TYPES.get(data.get("passport_type")) or data.get("passport_type"),
            "id_full":self.ID_FULL.get(data.get("id_full")) or data.get("id_full")
        }
    
    def normalize(self, response):
        if not isinstance(response, dict):
            raise OCRNormalizeError("Dữ liệu response OCR không hợp lệ")
        
        code_response=response.get("code")
        if code_response !=200:
            app.logger.error("ekyc_api_ocr_response_code_error | code=%s | result=%s", code_response, response.get("result"))
            raise OCRNormalizeError(f"Response OCR trả về lỗi với mã code: {code_response}. Vui lòng thử lại sau")
        
        result=response.get("result")
        codes=[]
        if not isinstance(result, dict):
            raise OCRNormalizeError("Dữ liệu result OCR không hợp lệ")

        for key in ("before","after"):
            side=result.get(key)
            if not isinstance(side, dict):
                raise OCRNormalizeError(f"Dữ liệu OCR cho {key} không hợp lệ")

            side_data=side.get("data")
            if not isinstance(side_data, dict):
                raise OCRNormalizeError(f"Dữ liệu OCR cho {key} không hợp lệ")

            side_code=side_data.get("result_code")
            if side_code is not None:
                codes.append(side_code)
        category=None
        error_message=None
        errors=[]
        for code in codes:
            if code != 200:
                category,error_message=self.RESULT_CODES.get(code) or (None,None)
                if error_message is not None and category is not None:
                    errors.append({
                        "code":code,
                        "category":category,
                        "message":error_message
                    })
                else:
                    errors.append({
                        "code":code,
                        "category":"Unknown",
                        "message":"Lỗi không xác định"
                    })
        
        if errors:
            return {
                "success":False,
                "errors":errors,
                "before":None,
                "after":None
            }
        before=self.normalize_side(result.get("before"))
        after=self.normalize_side(result.get("after"))
        return {
            "success":True,
            "errors":errors,
            "before":before,
            "after":after
        }
            
        


        
