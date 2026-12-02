"""Run the existing account/privacy/persistence suite against a disposable DB."""
import os
import tempfile
import unittest
from urllib.parse import urlsplit

import test_app as account_tests
from advising.app import Application

TEST_URL = os.environ.get('TEST_DATABASE_URL', '')


@unittest.skipUnless(TEST_URL, 'Set TEST_DATABASE_URL for PostgreSQL integration tests')
class PostgresAccountFlowTests(account_tests.AccountFlowTests):
    def setUp(self):
        # Never truncate an arbitrary configured database, especially production.
        if urlsplit(TEST_URL).path != '/advising_test':
            raise ValueError('Integration tests require a disposable advising_test database')
        self.tmp = tempfile.TemporaryDirectory()
        self.application = Application(TEST_URL)
        with self.application.store.connect() as db:
            db.execute('TRUNCATE users, sessions, student_state, plans, conversations, feedback, rate_limits RESTART IDENTITY CASCADE')
        self.client = account_tests.Client(self.application)
