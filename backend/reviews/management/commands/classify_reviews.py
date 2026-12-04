import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections, transaction

from reviews.classification import classify
from reviews.models import ImportJob, Label, Review


class Command(BaseCommand):
    help = "Process uploaded review batches with one dedicated worker."

    def handle(self, *args, **options):
        # A restarted worker can safely repeat work that did not commit.
        ImportJob.objects.filter(status="processing").update(status="pending")
        ImportJob.objects.filter(status="needs_key").update(status="pending")
        while True:
            close_old_connections()
            job = ImportJob.objects.filter(status="pending").order_by("pk").first()
            if job is None:
                time.sleep(2)
                continue
            self.process(job)

    def process(self, job):
        if not settings.LLM_CONFIGURED:
            ImportJob.objects.filter(pk=job.pk).update(status="needs_key")
            return
        ImportJob.objects.filter(pk=job.pk).update(status="processing")
        try:
            reviews = list(Review.objects.filter(job=job).order_by("pk"))
            labels = classify(reviews)
            with transaction.atomic():
                Label.objects.bulk_create([
                    Label(review=review, theme=theme, sub_theme=sub_theme, sentiment=sentiment)
                    for review, theme, sub_theme, sentiment in labels
                ])
                ImportJob.objects.filter(pk=job.pk).update(status="complete")
        except Exception as exc:
            self.stderr.write(f"Job {job.pk} failed ({type(exc).__name__}).")
            ImportJob.objects.filter(pk=job.pk).update(status="failed")
