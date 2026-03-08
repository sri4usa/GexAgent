"""
Unit tests for SessionManager (freeze time, verify session transitions).
"""
import pytest
from STATE.session_manager import SessionManager, Session
from unittest.mock import patch
from datetime import datetime, time

def test_get_current_session():
    mgr = SessionManager()
    with patch('STATE.session_manager.datetime') as mock_dt:
        mock_dt.now.return_value = datetime(2025, 1, 15, 10, 0)
        assert mgr.get_current_session() == Session.MORNING
