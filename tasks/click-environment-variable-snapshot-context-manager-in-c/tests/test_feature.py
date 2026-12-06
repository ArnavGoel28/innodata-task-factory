import os
import pytest
from click.testing import CliRunner


def test_isolated_environ_basic():
    runner = CliRunner()
    os.environ["CLICK_TEST_VAR"] = "original"
    
    with runner.isolated_environ({"CLICK_TEST_VAR": "modified", "NEW_VAR": "added"}):
        assert os.environ.get("CLICK_TEST_VAR") == "modified"
        assert os.environ.get("NEW_VAR") == "added"
    
    assert os.environ.get("CLICK_TEST_VAR") == "original"
    assert "NEW_VAR" not in os.environ
    os.environ.pop("CLICK_TEST_VAR", None)


def test_isolated_environ_removal():
    runner = CliRunner()
    os.environ["CLICK_REMOVE_VAR"] = "present"
    
    with runner.isolated_environ({"CLICK_REMOVE_VAR": None}):
        assert "CLICK_REMOVE_VAR" not in os.environ
    
    assert os.environ.get("CLICK_REMOVE_VAR") == "present"
    os.environ.pop("CLICK_REMOVE_VAR", None)


def test_isolated_environ_restores_on_exception():
    runner = CliRunner()
    os.environ["CLICK_EXC_VAR"] = "keep"
    
    with pytest.raises(RuntimeError):
        with runner.isolated_environ({"CLICK_EXC_VAR": "changed"}):
            assert os.environ.get("CLICK_EXC_VAR") == "changed"
            raise RuntimeError("fail")
            
    assert os.environ.get("CLICK_EXC_VAR") == "keep"
    os.environ.pop("CLICK_EXC_VAR", None)
