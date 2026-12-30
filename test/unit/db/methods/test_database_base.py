import pytest
from mock import MagicMock

from svc.db.repositories.database_base import DatabaseBase


class TestDatabaseBaseExit:

    def setup_method(self):
        self.database = DatabaseBase.__new__(DatabaseBase)
        self.database.session = MagicMock()

    def test_exit__should_commit_when_no_exception(self):
        self.database.__exit__(None, None, None)

        self.database.session.commit.assert_called_once()
        self.database.session.rollback.assert_not_called()

    def test_exit__should_rollback_and_not_commit_when_exception(self):
        self.database.__exit__(ValueError, ValueError(), None)

        self.database.session.rollback.assert_called_once()
        self.database.session.commit.assert_not_called()

    def test_exit__should_remove_session_after_commit(self):
        self.database.__exit__(None, None, None)

        self.database.session.remove.assert_called_once()

    def test_exit__should_remove_session_after_rollback(self):
        self.database.__exit__(ValueError, ValueError(), None)

        self.database.session.remove.assert_called_once()

    def test_exit__should_remove_session_when_commit_fails(self):
        self.database.session.commit.side_effect = Exception('commit failed')

        with pytest.raises(Exception):
            self.database.__exit__(None, None, None)

        self.database.session.remove.assert_called_once()
