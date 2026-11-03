def validate(value):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("expected integer")
    return {"accepted": value == 43, "value": value}
