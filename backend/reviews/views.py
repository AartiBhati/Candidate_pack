import csv
import io
from datetime import date

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .models import ImportJob, Label, Review


COLUMNS = {"review_id", "date", "city", "platform", "rating", "review_text"}
LABEL_COLUMNS = ("review_id", "theme", "sub_theme", "sentiment")


@api_view(["GET"])
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"status": "ok", "llm_configured": settings.LLM_CONFIGURED})


def parse_reviews(upload):
    if upload.size > 8 * 1024 * 1024:
        raise ValueError("CSV must be at most 8 MB.")
    reader = csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig")), strict=True)
    if set(reader.fieldnames or []) != COLUMNS or len(reader.fieldnames) != len(COLUMNS):
        raise ValueError("CSV must have exactly the six review columns.")
    reviews = []
    ids = set()
    for index, row in enumerate(reader, 1):
        if index > 1000:
            raise ValueError("Upload at most 1,000 reviews at a time.")
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Review {index} is missing a field or has too many columns.")
        review_id = row["review_id"].strip()
        city = row["city"].strip()
        platform = row["platform"].strip()
        try:
            rating = int(row["rating"])
            review_date = date.fromisoformat(row["date"])
        except ValueError:
            raise ValueError(f"Review {index} has an invalid date or rating.") from None
        if not (0 < len(review_id) <= 100 and 0 < len(city) <= 100 and 0 < len(platform) <= 40):
            raise ValueError(f"Review {index} has an invalid ID, city or platform.")
        if review_id in ids or not 1 <= rating <= 5 or any("\x00" in value for value in row.values()):
            raise ValueError(f"Review {index} has a duplicate ID, invalid rating or invalid text.")
        ids.add(review_id)
        reviews.append(Review(
            review_id=review_id, date=review_date, city=city, platform=platform,
            rating=rating, review_text=row["review_text"],
        ))
    if not reviews:
        raise ValueError("The CSV contains no reviews.")
    return reviews


@api_view(["POST"])
@parser_classes([MultiPartParser])
def import_reviews(request):
    upload = request.FILES.get("file")
    if upload is None:
        return Response({"error": "Choose a review CSV file."}, status=400)
    try:
        reviews = parse_reviews(upload)
    except (ValueError, csv.Error) as exc:
        return Response({"error": str(exc)}, status=400)
    try:
        with transaction.atomic():
            job = ImportJob.objects.create(status="pending" if settings.LLM_CONFIGURED else "needs_key")
            for review in reviews:
                review.job = job
            Review.objects.bulk_create(reviews)
    except IntegrityError:
        return Response({"error": "One or more review IDs were already imported."}, status=409)
    return Response({"imported": len(reviews), "status": job.status}, status=202)


@api_view(["GET"])
def export_labels(request):
    statuses = set(ImportJob.objects.values_list("status", flat=True).distinct())
    if not statuses or statuses & {"pending", "processing"}:
        return Response({"status": "waiting"}, status=202)
    if statuses != {"complete"}:
        return Response({"status": "needs_key" if "needs_key" in statuses else "failed"}, status=503)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="labels.csv"'
    writer = csv.writer(response)
    writer.writerow(LABEL_COLUMNS)
    writer.writerows(Label.objects.filter(review__job__status="complete").order_by(
        "review__review_id", "theme"
    ).values_list("review__review_id", "theme", "sub_theme", "sentiment"))
    return response


@api_view(["GET"])
def dashboard(request):
    reviews = Review.objects.filter(job__status="complete")
    cities = list(reviews.order_by("city").values_list("city", flat=True).distinct())
    city = request.query_params.get("city")
    theme = request.query_params.get("theme")
    if city:
        reviews = reviews.filter(city=city)
    labels = Label.objects.filter(review__in=reviews).exclude(theme="NONE")
    counts = list(labels.values("theme", "sub_theme", "sentiment").annotate(
        count=Count("id")
    ).order_by("theme", "sub_theme", "sentiment"))
    if theme:
        labels = labels.filter(theme=theme)
    # Count each review once per month, even if it criticizes multiple themes.
    trend = list(labels.filter(sentiment="negative").annotate(
        month=TruncMonth("review__date")
    ).values("month").annotate(count=Count("review_id", distinct=True)).order_by("month"))
    evidence = labels.order_by("-review__date", "review__review_id").values(
        "review__review_id", "review__date", "review__city", "review__rating",
        "review__review_text", "sub_theme", "sentiment"
    ) if theme else []
    return Response({
        "cities": cities, "counts": counts, "trend": trend, "evidence": list(evidence),
        "total": reviews.count(),
        "statuses": list(ImportJob.objects.values_list("status", flat=True).distinct()),
        "llm_configured": settings.LLM_CONFIGURED,
    })
