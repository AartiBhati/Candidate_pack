from django.db import models


class ImportJob(models.Model):
    status = models.CharField(max_length=16, default="pending")
    taxonomy = models.JSONField(null=True, blank=True)


class Review(models.Model):
    job = models.ForeignKey(ImportJob, on_delete=models.CASCADE)
    review_id = models.CharField(max_length=100, unique=True)
    date = models.DateField()
    city = models.CharField(max_length=100)
    platform = models.CharField(max_length=40)
    rating = models.PositiveSmallIntegerField()
    review_text = models.TextField()


class Label(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="labels")
    theme = models.CharField(max_length=100)
    sub_theme = models.CharField(max_length=100)
    sentiment = models.CharField(max_length=8)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["review", "theme"], name="one_label_per_review_theme")
        ]
