import os
import tempfile
import unittest

os.environ.pop("DATABASE_URL", None)
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from app import create_app
from database import connection


class NotesTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()
        with connection() as db:
            db.execute("DELETE FROM notes")

    def create_note(self, **overrides):
        payload = {"title": "A useful thought", "content": "Remember to follow up.", "rank": 4, "color": "sage"}
        payload.update(overrides)
        return self.client.post("/api/notes", json=payload)

    def test_create_rank_edit_and_delete_note(self):
        response = self.create_note()
        self.assertEqual(response.status_code, 201)
        note = response.get_json()["note"]
        self.assertEqual(note["rank"], 4)
        self.assertEqual(note["color"], "sage")

        response = self.client.patch(f"/api/notes/{note['id']}", json={**note, "rank": 5})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["note"]["rank"], 5)

        response = self.client.get("/api/notes")
        self.assertEqual(response.get_json()["notes"][0]["title"], "A useful thought")
        self.assertEqual(self.client.delete(f"/api/notes/{note['id']}").status_code, 204)
        self.assertEqual(self.client.get("/api/notes").get_json()["notes"], [])

    def test_rank_filter_search_and_sorting(self):
        self.create_note(title="Plan the launch", rank=2)
        self.create_note(title="Book flights", content="Window seat please", rank=5)
        self.assertEqual(len(self.client.get("/api/notes?rank=5").get_json()["notes"]), 1)
        response = self.client.get("/api/notes?q=window")
        self.assertEqual(response.get_json()["notes"][0]["title"], "Book flights")
        notes = self.client.get("/api/notes?sort=rank").get_json()["notes"]
        self.assertEqual([note["rank"] for note in notes], [5, 2])

    def test_validates_input_and_missing_notes(self):
        self.assertEqual(self.create_note(title=" ").status_code, 400)
        self.assertEqual(self.create_note(rank=0).status_code, 400)
        self.assertEqual(self.create_note(rank="5").status_code, 400)
        self.assertEqual(self.create_note(color="invalid").status_code, 400)
        self.assertEqual(self.client.get("/api/notes?rank=6").status_code, 400)
        self.assertEqual(self.client.delete("/api/notes/99999").status_code, 404)

    def test_home_and_health(self):
        self.assertIn(b"Make room for good ideas.", self.client.get("/").data)
        self.assertEqual(self.client.get("/health").get_json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
