import unicodedata
import json

def normalize_value_text(value):
    if value is None or value=="N/A":
        return None

    text=value.lower()
    text=text.replace('đ','d')
    text=unicodedata.normalize('NFD', text)
    text=''.join(c for c in text if not unicodedata.category(c).startswith('Mn'))
    return text

def get_conf(conf):
    if conf is None or conf=="N/A":
        return None
    elif isinstance(conf, str):
        try:
            results=json.loads(conf)
            confs=[float(value) for value in results]
            if any(value < 0 or value > 1 for value in confs):
                return None
            return min(confs)
               
        except json.JSONDecodeError:
            return None
        except (ValueError, TypeError):
            return None
    elif isinstance(conf,(list,tuple)):
        try:
            confs=[float(value) for value in conf]
            if any(value < 0 or value > 1 for value in confs):
                return None
            return min(confs)
        except (ValueError, TypeError):
            return None
    else:
        return None

def cross_check(before,after):
    fields=['id','name','birthday','sex','expiry']
    matched=[]
    # không khớp
    unmatched=[]
    # thiếu thông tin
    not_compared=[]
    # nội dung cảnh báo cuối
    warnings=[]
    for field in fields:
        before_value=normalize_value_text(before.get(field))
        after_value=normalize_value_text(after.get(field))
        if before_value is None or after_value is None:
            not_compared.append(field)
            continue
        if before_value==after_value:
            matched.append(field)
        else:
            unmatched.append(field)
    
    warnings.append(f"Dữ liệu không khớp ở các trường: {', '.join(unmatched)}") if unmatched else None
    warnings.append(f"Thiếu thông tin để đối chiếu ở các trường: {', '.join(not_compared)}") if not_compared else None
    return {
        "matched":matched,
        "unmatched":unmatched,
        "not_compared":not_compared,
        "warnings":warnings if warnings!=[] else ["Không có cảnh báo về đối chiếu dữ liệu OCR của hai mặt giấy tờ"],
    }

def choose_value_by_conf(before,after,field):
    before_value=before.get(field)
    after_value=after.get(field)
    normalize_value_before=normalize_value_text(before_value)
    normalize_value_after=normalize_value_text(after_value)
    if normalize_value_before is None and normalize_value_after is None:
        return None
    if normalize_value_before is None:
        return after_value
    elif normalize_value_after is None:
        return before_value
    elif normalize_value_before==normalize_value_after and normalize_value_before!="N/A":
        return before_value
    elif normalize_value_before!=normalize_value_after:
        conf_before=get_conf(before.get(f"{field}conf"))
        conf_after=get_conf(after.get(f"{field}conf"))
        if conf_before is None or conf_after is None:
            return None
        if conf_before > conf_after:
            return before_value
        else:
            return after_value

def merge_ocr_data(normalize_data):
    before=normalize_data.get("before")
    after=normalize_data.get("after")
    if before is None or after is None:
        raise ValueError("Không có dữ liệu OCR hợp lệ để gộp")
    merge_data={}
    cross_check_result=cross_check(before,after)
    merge_data={
        "document":before.get("document") if before.get("document")!="N/A" else after.get("document"),
        "id":choose_value_by_conf(before,after,"id"),
        "before_idconf":before.get("idconf"),
        "after_idconf":after.get("idconf"),
        "before_id_logic":before.get("id_logic"),
        "after_id_logic":after.get("id_logic"),
        "before_id_logic_message": before.get("id_logic_message"),
        "after_id_logic_message": after.get("id_logic_message"),
        "before_id_check":before.get("id_check"),
        "after_id_check":after.get("id_check"),
        "name":choose_value_by_conf(before,after,"name"),
        "before_nameconf":before.get("nameconf"),
        "after_nameconf":after.get("nameconf"),
        "birthday":choose_value_by_conf(before,after,"birthday"),
        "before_birthdayconf":before.get("birthdayconf"),
        "after_birthdayconf":after.get("birthdayconf"),
        "sex":choose_value_by_conf(before,after,"sex"),
        "before_sexconf":before.get("sexconf"),
        "after_sexconf":after.get("sexconf"),
        "hometown":before.get("hometown") if before.get("hometown")!="N/A" else after.get("hometown"),
        "before_hometownconf":before.get("hometownconf"),
        "after_hometownconf":after.get("hometownconf"),
        "address":before.get("address") if before.get("address")!="N/A" else after.get("address"),
        "before_addressconf":before.get("addressconf"),
        "after_addressconf":after.get("addressconf"),
        "province":before.get("province") if before.get("province")!="N/A" else after.get("province"),
        "district":before.get("district") if before.get("district")!="N/A" else after.get("district"),
        "precinct":before.get("precinct") if before.get("precinct")!="N/A" else after.get("precinct"),
        "expiry":choose_value_by_conf(before,after,"expiry"),
        "before_expiryconf":before.get("expiryconf"),
        "after_expiryconf":after.get("expiryconf"),
        "ethnicity":before.get("ethnicity") if before.get("ethnicity")!="N/A" else after.get("ethnicity"),
        "religion":before.get("religion") if before.get("religion")!="N/A" else after.get("religion"),
        "before_religionconf":before.get("religionconf"),
        "after_religionconf":after.get("religionconf"),
        "issue_date":before.get("issue_date") if before.get("issue_date")!="N/A" else after.get("issue_date"),
        "before_issue_date_conf":before.get("issue_date_conf"),
        "after_issue_date_conf":after.get("issue_date_conf"),
        "issue_by":before.get("issue_by") if before.get("issue_by")!="N/A" else after.get("issue_by"),
        "before_issue_by_conf":before.get("issue_by_conf"),
        "after_issue_by_conf":after.get("issue_by_conf"),
        "country":before.get("country") if before.get("country")!="N/A" else after.get("country"),
        "national":before.get("national") if before.get("national")!="N/A" else after.get("national"),
        "class":before.get("class") if before.get("class")!="N/A" else after.get("class"),
        "optional_data":before.get("optional_data") if before.get("optional_data")!="N/A" else after.get("optional_data"),
        "passport_type":before.get("passport_type") if before.get("passport_type")!="N/A" else after.get("passport_type"),
        "id_full":before.get("id_full") if before.get("id_full")!="N/A" else after.get("id_full"),
        "cross_check_result":cross_check_result
    }
    return merge_data
    
    
    
    