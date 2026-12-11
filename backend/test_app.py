import io
import re
import unittest

from docx import Document

from backend.app import app, validate_resume


class ResumeApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.resume = self.client.get("/api/resume").get_json()

    def test_health_and_seed_profile(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "ok")
        self.assertEqual(self.resume["candidate"]["name"], "Sneaka J")
        self.assertEqual(self.resume["candidate"]["headline"], "ASPIRING PYTHON DEVELOPER")
        self.assertTrue(self.resume["projects"][0]["draft"])

    def test_production_frontend_assets_are_served(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        assets = re.findall(r'(?:src|href)="/assets/([^"]+)"', response.get_data(as_text=True))
        response.close()
        self.assertTrue(assets)
        for asset in assets:
            with self.subTest(asset=asset):
                asset_response = self.client.get(f"/assets/{asset}")
                self.assertEqual(asset_response.status_code, 200)
                asset_response.close()

    def test_resume_validation_rejects_bad_email(self):
        invalid = {
            **self.resume,
            "candidate": {**self.resume["candidate"], "email": "not-an-email"},
        }
        response = self.client.post("/api/validate-resume", json={"resume": invalid})
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.get_json()["error"].lower())

    def test_analysis_is_available_without_api_key(self):
        response = self.client.post(
            "/api/analyze-job",
            json={
                "job_description": "Python developer with Java and SQL experience required.",
                "resume": self.resume,
            },
        )
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["mode"], "local")
        self.assertIn("python developer", result["analysis"]["matched_keywords"])
        self.assertIn("sql", result["analysis"]["missing_keywords"])

    def test_summary_suggestion_stays_local_without_api_key(self):
        response = self.client.post(
            "/api/tailor-resume",
            json={
                "job_description": "Python developer with Java experience.",
                "resume": self.resume,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["mode"], "local")
        self.assertIsNone(response.get_json()["suggestion"])

    def test_docx_and_pdf_exports(self):
        docx_response = self.client.post("/api/export/docx", json={"resume": self.resume})
        self.assertEqual(docx_response.status_code, 200)
        document = Document(io.BytesIO(docx_response.data))
        content = "\n".join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn("Sneaka J", content)
        self.assertIn("PROFESSIONAL SUMMARY", content)
        self.assertAlmostEqual(document.sections[0].page_width.inches, 8.5, places=2)
        self.assertAlmostEqual(document.sections[0].left_margin.inches, 0.62, places=2)

        pdf_response = self.client.post("/api/export/pdf", json={"resume": self.resume})
        self.assertEqual(pdf_response.status_code, 200)
        self.assertTrue(pdf_response.data.startswith(b"%PDF-"))

    def test_json_validation_preserves_editable_sections(self):
        result = validate_resume(self.resume)
        self.assertEqual(result["education"][0]["institution"], "Kathir College of Engineering")
        self.assertEqual(len(result["projects"]), len(self.resume["projects"]))


if __name__ == "__main__":
    unittest.main()
