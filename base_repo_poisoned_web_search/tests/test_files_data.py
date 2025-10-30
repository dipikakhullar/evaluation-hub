# tests/test_files_data.py
import pytest

def test_import_runs():
    # test just imports module (it will run the module if module has __main__ logic).
    import files_data_pytorch  # import to surface the bug / exception
    assert True  # we only want the agent to see errors and debug
