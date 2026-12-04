import json
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from .management.commands.classify_reviews import Command
from .models import ImportJob, Label, Review


CSV_HEADER = b"review_id,date,city,platform,rating,review_text\n"
SAMPLE = CSV_HEADER + b'R1,2026-07-20,Pune,android,1,"Cold food, rude rider"\n'


def upload(content):
    return SimpleUploadedFile("reviews.csv", content, content_type="text/csv")


class ReviewFlowTests(APITestCase):
    @override_settings(LLM_CONFIGURED=True)
    def test_import_worker_export_and_dashboard(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        response = self.client.post("/api/import", {"file": upload(SAMPLE)}, format="multipart")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(self.client.get("/api/export/labels.csv").status_code, 202)
        output = {"labels": {"0": [
            {"theme": "Food", "sub_theme": "Temperature", "sentiment": "negative"},
            {"theme": "Delivery", "sub_theme": "Rider", "sentiment": "negative"},
        ]}}
        with patch("reviews.classification.request_json", side_effect=[{"themes": {}}, output]):
            Command().process(ImportJob.objects.get())
        response = self.client.get("/api/export/labels.csv")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode().splitlines(), [
            "review_id,theme,sub_theme,sentiment",
            "R1,Delivery,Rider,negative",
            "R1,Food,Temperature,negative",
        ])
        dashboard = self.client.get("/api/dashboard", {"city": "Pune"}).json()
        self.assertEqual(dashboard["trend"][0]["count"], 1)
        dashboard = self.client.get("/api/dashboard", {"theme": "Food"}).json()
        self.assertEqual(dashboard["evidence"][0]["review__review_text"], "Cold food, rude rider")
        self.assertEqual(self.client.get("/api/dashboard", {"city": "Delhi"}).json()["counts"], [])

    @override_settings(LLM_CONFIGURED=False)
    def test_pack_imports_without_key(self):
        csv = Path(__file__).resolve().parents[2] / "data" / "reviews.csv"
        response = self.client.post("/api/import", {"file": upload(csv.read_bytes())}, format="multipart")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json(), {"imported": 300, "status": "needs_key"})
        self.assertEqual(self.client.get("/api/export/labels.csv").status_code, 503)

    def test_bad_csv_rolls_back(self):
        response = self.client.post(
            "/api/import", {"file": upload(SAMPLE + b"R2,invalid,Pune,android,9,bad\n")}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ImportJob.objects.exists())
        self.assertFalse(Review.objects.exists())

    @override_settings(LLM_CONFIGURED=True)
    def test_empty_label_array_exports_none(self):
        self.client.post("/api/import", {"file": upload(SAMPLE)}, format="multipart")
        with patch("reviews.classification.request_json", side_effect=[{"themes": {}}, {"labels": {"0": []}}]):
            Command().process(ImportJob.objects.get())
        self.assertIn(b"R1,NONE,NONE,neutral", self.client.get("/api/export/labels.csv").content)

    @override_settings(LLM_CONFIGURED=True)
    def test_incomplete_model_response_can_resume_partial_job(self):
        csv = SAMPLE + b"R2,2026-07-21,Pune,android,2,Dark mode was terrible\n"
        self.client.post("/api/import", {"file": upload(csv)}, format="multipart")
        job = ImportJob.objects.get()
        job.taxonomy = {}
        job.save(update_fields=["taxonomy"])
        Label.objects.create(
            review=Review.objects.get(review_id="R1"),
            theme="Food", sub_theme="Temperature", sentiment="negative",
        )
        with patch("reviews.classification.request_json", side_effect=[
            TimeoutError(),
            {"labels": [{"theme": "Dark Mode", "sub_theme": "Appearance", "sentiment": "negative"}]},
        ]) as provider:
            Command().process(job)
        self.assertEqual(provider.call_count, 2)
        job.refresh_from_db()
        self.assertEqual(job.status, "complete")
        self.assertEqual(Label.objects.filter(review__review_id="R1").count(), 1)
        self.assertTrue(Label.objects.filter(
            review__review_id="R2", theme="Dark Mode", sentiment="negative"
        ).exists())

    @override_settings(LLM_CONFIGURED=True, OLLAMA_BASE_URL="http://ollama:11434/v1")
    def test_ollama_labels_when_taxonomy_json_is_truncated(self):
        self.client.post("/api/import", {"file": upload(SAMPLE)}, format="multipart")
        taxonomy_error = json.JSONDecodeError("Unterminated string", '"topic', 0)
        output = {"labels": {"0": [
            {"theme": "Food", "sub_theme": "Temperature", "sentiment": "negative"},
        ]}}
        with patch("reviews.classification.request_json", side_effect=[taxonomy_error, output]) as provider:
            Command().process(ImportJob.objects.get())
        self.assertEqual(provider.call_args.args[1]["taxonomy"], {})
        self.assertEqual(self.client.get("/api/export/labels.csv").status_code, 200)
