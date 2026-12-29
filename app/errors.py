"""Lỗi có cấu trúc trả về cho model, không bao giờ chứa stack trace."""
from pydantic import ValidationError


class ToolError(Exception):
    def __init__(self, code: str, message: str, hint: str, **details):
        super().__init__(message)
        self.payload = {"code": code, "message": message, **details, "hint": hint}


def _describe(err: dict, fields: dict) -> dict:
    """Đổi một lỗi Pydantic thành mô tả mà model sửa được."""
    name = ".".join(str(part) for part in err["loc"]) or "(arguments)"
    kind, ctx = err["type"], err.get("ctx", {})
    spec = fields.get(name, {})
    # Trường tùy chọn có dạng anyOf [schema thật, null].
    spec = next((s for s in spec.get("anyOf", []) if s.get("type") != "null"), spec)

    out = {"field": name}
    if kind == "missing":
        out["message"] = f"Thiếu trường bắt buộc '{name}'."
    elif kind == "extra_forbidden":
        out["message"] = f"Trường '{name}' không tồn tại."
        out["allowed"] = list(fields)
    else:
        out["received"] = repr(err["input"])[:80]
        if kind == "literal_error":
            out["message"] = f"Giá trị của '{name}' không nằm trong danh sách cho phép."
            out["allowed"] = spec.get("enum")
        elif kind == "string_pattern_mismatch":
            out["message"] = f"'{name}' sai định dạng, phải khớp regex {ctx['pattern']} (ví dụ ISS-0001)."
        elif kind == "string_too_short":
            out["message"] = f"'{name}' phải dài ít nhất {ctx['min_length']} ký tự."
        elif kind == "string_too_long":
            out["message"] = f"'{name}' dài tối đa {ctx['max_length']} ký tự."
        elif kind in ("greater_than_equal", "less_than_equal"):
            out["message"] = f"'{name}' phải nằm trong khoảng {spec.get('minimum')} đến {spec.get('maximum')}."
        elif kind == "int_type":
            out["message"] = f"'{name}' phải là số nguyên, không đặt trong dấu nháy."
        elif kind == "string_type":
            out["message"] = f"'{name}' phải là chuỗi."
        else:
            out["message"] = f"'{name}' không hợp lệ."
    return out


def invalid_argument(exc: ValidationError, schema: dict) -> ToolError:
    fields = schema.get("properties", {})
    errors = [_describe(e, fields) for e in exc.errors()]
    return ToolError(
        "INVALID_ARGUMENT",
        "Tham số không hợp lệ, chưa có thao tác nào được thực hiện.",
        "Sửa các trường trong 'errors' rồi gọi lại tool.",
        errors=errors,
    )
