from run_eval import is_correct


def test_single_expected_tool():
    assert is_correct(["get_weather"], ["get_weather"])


def test_extra_tools_are_allowed():
    assert is_correct(["get_weather"], ["get_weather", "convert_currency"])


def test_missing_tool_fails():
    assert not is_correct(["get_weather", "convert_currency"], ["get_weather"])


def test_no_tool_expected():
    assert is_correct([], [])
    assert not is_correct([], ["get_weather"])