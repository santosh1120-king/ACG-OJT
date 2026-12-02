"""Requirements CRUD and document upload."""
import io
import zipfile
from tests.base import ApiTestCase


def make_docx(text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        paragraphs = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in text.split("\n"))
        archive.writestr("word/document.xml", f"<w:document><w:body>{paragraphs}</w:body></w:document>")
    return buffer.getvalue()


class TestRequirementRoutes(ApiTestCase):

    def setUp(self):
        super().setUp()
        self.project = self.make_project(self.alice)
        self.base = f"/api/projects/{self.project['id']}/requirements"

    def test_create_list_update_delete(self):
        headers = self.as_user(self.alice)
        created = self.client.post(self.base, json={"title": "Login", "content": "Users can sign in with Google."}, headers=headers)
        self.assertEqual(created.status_code, 201)
        requirement_id = created.json()["id"]
        self.assertEqual(created.json()["source"], "manual")

        listed = self.client.get(self.base, headers=headers).json()
        self.assertEqual([item["title"] for item in listed], ["Login"])

        updated = self.client.put(f"{self.base}/{requirement_id}", json={"content": "Users can sign in with Google or email."}, headers=headers)
        self.assertEqual(updated.status_code, 200)
        self.assertIn("or email", updated.json()["content"])
        self.assertEqual(updated.json()["title"], "Login")

        self.assertEqual(self.client.delete(f"{self.base}/{requirement_id}", headers=headers).status_code, 204)
        self.assertEqual(self.client.get(self.base, headers=headers).json(), [])

    def test_validation_rejects_short_content(self):
        response = self.client.post(self.base, json={"title": "x", "content": "short"}, headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 422)

    def test_other_user_cannot_read_or_write(self):
        headers_bob = self.as_user(self.bob)
        self.assertEqual(self.client.get(self.base, headers=headers_bob).status_code, 404)
        self.assertEqual(self.client.post(self.base, json={"title": "t", "content": "long enough text"}, headers=headers_bob).status_code, 404)
        created = self.client.post(self.base, json={"title": "t", "content": "long enough text"}, headers=self.as_user(self.alice)).json()
        self.assertEqual(self.client.delete(f"{self.base}/{created['id']}", headers=headers_bob).status_code, 404)
        self.assertEqual(len(self.db.tables["requirements"]), 1)

    def test_requirement_of_another_project_is_not_reachable_through_my_project(self):
        other = self.make_project(self.alice, "Other")
        created = self.client.post(f"/api/projects/{other['id']}/requirements",
                                   json={"title": "t", "content": "long enough text"}, headers=self.as_user(self.alice)).json()
        response = self.client.delete(f"{self.base}/{created['id']}", headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 404)

    def test_upload_text_file_is_parsed_and_stored(self):
        response = self.client.post(f"{self.base}/upload", files={"file": ("prd.md", b"# Checkout\nCustomers can pay by card.", "text/markdown")},
                                    headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertEqual(body["source"], "upload")
        self.assertEqual(body["filename"], "prd.md")
        self.assertIn("Customers can pay by card.", body["content"])
        self.assertEqual(len(self.db.tables["requirements"]), 1)

    def test_upload_docx_text_is_extracted(self):
        data = make_docx("Product requirements\nThe system must export reports as CSV.")
        response = self.client.post(f"{self.base}/upload", files={"file": ("spec.docx", data, "application/octet-stream")},
                                    headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 201, response.text)
        self.assertIn("export reports as CSV", response.json()["content"])

    def test_upload_rejects_unsupported_type(self):
        response = self.client.post(f"{self.base}/upload", files={"file": ("virus.exe", b"MZ" + b"\x00" * 20, "application/octet-stream")},
                                    headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 422)
        self.assertIn("Unsupported", response.json()["detail"])
        self.assertEqual(self.db.tables["requirements"], [])

    def test_upload_rejects_binary_disguised_as_text(self):
        response = self.client.post(f"{self.base}/upload", files={"file": ("notes.txt", b"abc\x00\x01\x02def" * 10, "text/plain")},
                                    headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 422)

    def test_upload_rejects_fake_pdf_and_oversize(self):
        fake_pdf = self.client.post(f"{self.base}/upload", files={"file": ("a.pdf", b"not really a pdf at all", "application/pdf")},
                                    headers=self.as_user(self.alice))
        self.assertEqual(fake_pdf.status_code, 422)
        huge = self.client.post(f"{self.base}/upload", files={"file": ("big.txt", b"a" * (2 * 1024 * 1024 + 10), "text/plain")},
                                headers=self.as_user(self.alice))
        self.assertEqual(huge.status_code, 422)
        self.assertIn("larger", huge.json()["detail"])

    def test_upload_into_other_users_project_is_404(self):
        response = self.client.post(f"{self.base}/upload", files={"file": ("prd.md", b"# Title\nSome requirement text", "text/markdown")},
                                    headers=self.as_user(self.bob))
        self.assertEqual(response.status_code, 404)

    def test_stale_schema_returns_actionable_message(self):
        self.db.schema["requirements"] = ["id", "project_id", "content", "created_at"]
        response = self.client.post(self.base, json={"title": "t", "content": "long enough text"}, headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 503)
        self.assertIn("Re-run", response.json()["detail"])
