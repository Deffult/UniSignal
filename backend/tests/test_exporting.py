from app.exporting import safe_cell, to_csv


def test_formula_injection_is_neutralised():
    for bad in ("=HYPERLINK(\"http://x\")", "+1+1", "-2", "@SUM(A1)", "\tx"):
        assert safe_cell(bad).startswith("'")
    assert safe_cell("Room 104") == "Room 104" and safe_cell(None) == "" and safe_cell(5) == "5"


def test_csv_has_bom_header_and_quotes_commas():
    out = to_csv(["a", "b"], [["x,y", "=1"], ["المكتبة", None]])
    assert out.startswith("\ufeffa,b\r\n") and '"x,y"' in out and "'=1" in out and "المكتبة" in out
