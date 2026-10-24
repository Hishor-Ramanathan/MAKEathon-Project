from tools.common import lambda_handler_for


def test_unexpected_exception_becomes_error_without_traceback():
    def broken(payload: dict) -> dict:
        raise KeyError("geheim")

    assert lambda_handler_for(broken)({}, None) == {"error": "interner Fehler: KeyError"}
