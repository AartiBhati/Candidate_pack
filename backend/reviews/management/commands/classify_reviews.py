import logging
import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections, transaction

from reviews.classification import classify_batches, discover_taxonomy
from reviews.models import ImportJob, Label, Review


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Process uploaded review batches with one dedicated worker."

    def handle(self, *args, **options):
        if settings.LLM_CONFIGURED:
            ImportJob.objects.filter(status__in=["processing", "needs_key", "failed"]).update(status="pending")
        while True:
            close_old_connections()
            job = ImportJob.objects.filter(status="pending").order_by("pk").first()
            if job is None:
                time.sleep(2)
                continue
            self.process(job)

    def process(self, job):
        if not settings.LLM_CONFIGURED:
            ImportJob.objects.filter(pk=job.pk, status="pending").update(status="needs_key")
            return
        if not ImportJob.objects.filter(pk=job.pk, status="pending").update(status="processing"):
            return
        try:
            reviews = Review.objects.filter(job=job).order_by("pk")
            pending = list(reviews.filter(labels__isnull=True))
            if pending:
                self.stdout.write(f"Job {job.pk}: {len(pending)} reviews left.")
                self.process_pending(job, reviews, pending)
            ImportJob.objects.filter(pk=job.pk).update(status="complete")
        except Exception:
            logger.exception("Job %s failed.", job.pk)
            ImportJob.objects.filter(pk=job.pk).update(status="failed")

    def process_pending(self, job, reviews, pending):
        taxonomy = job.taxonomy
        if settings.LLM_CONFIGURED and taxonomy is None:
            taxonomy = discover_taxonomy(list(reviews))
            ImportJob.objects.filter(pk=job.pk).update(taxonomy=taxonomy)

        completed = 0
        for labels in classify_batches(pending, taxonomy):
            with transaction.atomic():
                Label.objects.bulk_create([
                    Label(review=review, theme=theme, sub_theme=sub_theme, sentiment=sentiment)
                    for review, theme, sub_theme, sentiment in labels
                ])
            completed += len({review.pk for review, _, _, _ in labels})
            self.stdout.write(f"Job {job.pk}: saved {completed}/{len(pending)} remaining reviews.")
