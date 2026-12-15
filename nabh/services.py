from django.db.models import Count, Q
from django.utils import timezone

from .models import CAPA, Chapter, ControlledDocument, Requirement


def chapter_readiness(chapter):
    reqs = list(chapter.requirements.all())
    total = len(reqs)
    counts = {k: 0 for k, _ in Requirement.STATUS}
    score = 0.0
    for r in reqs:
        counts[r.status] += 1
        score += Requirement.WEIGHT[r.status]
    pct = round(score * 100 / total, 1) if total else 0
    return {"chapter": chapter, "total": total, "counts": counts, "pct": pct,
            "pcts": {k: round(v * 100 / total, 1) if total else 0 for k, v in counts.items()}}


def overall_readiness():
    reqs = Requirement.objects.all()
    total = reqs.count()
    if not total:
        return 0
    score = sum(Requirement.WEIGHT[s] for s in reqs.values_list("status", flat=True))
    return round(score * 100 / total, 1)


def documents_due():
    from config import demo_config as C
    limit = timezone.localdate() + timezone.timedelta(days=C.DOC_REVIEW_ALERT_DAYS)
    return ControlledDocument.objects.filter(is_current=True, next_review_date__lte=limit)


def overdue_capas():
    return CAPA.objects.exclude(status="closed").filter(due_date__lt=timezone.localdate())
