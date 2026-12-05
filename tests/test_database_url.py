import unittest

from sqlalchemy import create_engine

from app.database.urls import sqlalchemy_database_url


class DatabaseURLTests(unittest.TestCase):
    def test_postgresql_urls_use_psycopg3(self):
        for driver in ("postgresql", "postgresql+psycopg2", "postgresql+psycopg"):
            with self.subTest(driver=driver):
                url = sqlalchemy_database_url(f"{driver}://user:p%40ss@localhost/db?sslmode=require")
                self.assertEqual(url.drivername, "postgresql+psycopg")
                self.assertEqual(url.password, "p@ss")
                self.assertEqual(url.query["sslmode"], "require")
                self.assertEqual(create_engine(url).dialect.dbapi.__name__, "psycopg")

    def test_non_postgresql_url_is_unchanged(self):
        url = sqlalchemy_database_url("sqlite://")
        self.assertEqual(url.drivername, "sqlite")


if __name__ == "__main__":
    unittest.main()
