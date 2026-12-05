import os
import sqlite3
import tempfile
import unittest

_tmp = tempfile.TemporaryDirectory()
os.environ["POLLS_DB"] = os.path.join(_tmp.name, "test.db")

from app import app, init_db  # noqa: E402


class PollApiTests(unittest.TestCase):
    def setUp(self):
        app.testing = True
        self.client = app.test_client()
        init_db()
        with sqlite3.connect(os.environ["POLLS_DB"]) as connection:
            connection.execute("DELETE FROM votes")
            connection.execute("DELETE FROM options")
            connection.execute("DELETE FROM polls")

    def create(self, question="Best language?", options=None):
        return self.client.post(
            "/api/polls",
            json={"question": question, "options": options or ["Python", "JavaScript"]},
        )

    def test_create_and_list(self):
        response = self.create()
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["question"], "Best language?")
        self.assertEqual([item["text"] for item in body["options"]], ["Python", "JavaScript"])

        listing = self.client.get("/api/polls").get_json()
        self.assertEqual(len(listing), 1)

    def test_vote_and_results(self):
        poll = self.create().get_json()
        option = poll["options"][0]["id"]

        response = self.client.post(f"/api/polls/{poll['id']}/vote", json={"option_id": option})
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["options"][0]["percent"], 100)
        self.assertEqual(body["voted_option"], option)

    def test_double_vote_is_rejected(self):
        poll = self.create().get_json()
        option = poll["options"][0]["id"]
        self.client.post(f"/api/polls/{poll['id']}/vote", json={"option_id": option})
        second = self.client.post(f"/api/polls/{poll['id']}/vote", json={"option_id": option})
        self.assertEqual(second.status_code, 409)

    def test_rejects_foreign_option(self):
        first = self.create().get_json()
        second = self.create(question="Second poll").get_json()
        response = self.client.post(
            f"/api/polls/{first['id']}/vote", json={"option_id": second["options"][0]["id"]}
        )
        self.assertEqual(response.status_code, 400)

    def test_requires_two_options(self):
        self.assertEqual(self.create(options=["Only one"]).status_code, 400)

    def test_rejects_short_question(self):
        self.assertEqual(self.create(question="Hi").status_code, 400)


if __name__ == "__main__":
    unittest.main()