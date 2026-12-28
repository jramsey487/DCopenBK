"""
Emails each captain/chairperson the crew feedback written about them.

Safety rules:
- Someone with fewer than MIN_FEEDBACK_FOR_EMAIL pieces of feedback is held
  back (with very few raters, a comment is easy to trace to its author).
- A rater's name only appears if that rating opted in (share_name).
- Dates are left out and the order of comments is shuffled, so neither
  timing nor submission order can help identify anyone.
- A CaptainFeedbackEmail row is created *before* sending and removed if the
  send fails, so nobody is emailed twice, even across overlapping runs.
"""

import logging
import random
import threading

from django.db import close_old_connections, transaction
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from api.models.ballkid import Ballkid
from api.models.captain_rating import CaptainFeedbackDelivery, CaptainFeedbackEmail, CaptainRating
from api.utils.ticket_emails import (
    _deliver_html_email,
    ticket_login_url,
    ticket_logo_url_for_send,
)

logger = logging.getLogger("api.utils.captain_feedback")

MIN_FEEDBACK_FOR_EMAIL = 3  # pieces of feedback needed before anything is emailed
MIN_STARS_FOR_AVERAGE = 3  # star ratings needed before an average is shown

_send_lock = threading.Lock()


def feedback_send_in_progress():
    return _send_lock.locked()


def _fmt_rating(value):
    if value is None:
        return ""
    value = float(value)
    return str(int(value)) if value.is_integer() else f"{value:.1f}"


def _email_for(captain):
    if captain.user_id and captain.user and captain.user.email:
        return captain.user.email.strip()
    return ""


def collect_feedback(year):
    """One row per captain/chairperson who received feedback this year."""
    grouped = {}
    for rating in CaptainRating.objects.filter(year=year).select_related("rater"):
        grouped.setdefault(rating.captain_id, []).append(rating)

    captains = (
        Ballkid.objects.filter(id__in=list(grouped.keys()))
        .select_related("user")
        .order_by("last_name", "first_name")
    )
    sent = {s.captain_id: s for s in CaptainFeedbackEmail.objects.filter(year=year)}

    rows = []
    for captain in captains:
        ratings = grouped[captain.id]
        email = _email_for(captain)
        if captain.id in sent:
            status_value = "sent"
        elif len(ratings) < MIN_FEEDBACK_FOR_EMAIL:
            status_value = "held_back"
        elif not email:
            status_value = "no_email"
        else:
            status_value = "ready"
        rows.append(
            {
                "captain": captain,
                "ratings": ratings,
                "email": email,
                "status": status_value,
                "sent_at": sent[captain.id].sent_at if captain.id in sent else None,
            }
        )
    return rows


def feedback_email_status(year):
    """Payload for the chairperson table."""
    counts = {"ready": 0, "sent": 0, "held_back": 0, "no_email": 0}
    payload = []
    for row in collect_feedback(year):
        counts[row["status"]] += 1
        payload.append(
            {
                "captain": row["captain"].id,
                "name": row["captain"].get_name(),
                "feedback_count": len(row["ratings"]),
                "status": row["status"],
                "sent_at": row["sent_at"].isoformat() if row["sent_at"] else None,
            }
        )
    return {
        "year": year,
        "min_required": MIN_FEEDBACK_FOR_EMAIL,
        "sending": feedback_send_in_progress(),
        **counts,
        "rows": payload,
    }


def queue_feedback_emails_if_ready(year):
    """
    Queue a background email run once at least one recipient has reached the
    three-submission privacy threshold. Called after each feedback save so a
    failed attempt can be retried by a later edit/submission.

    The send routine rechecks eligibility and uses the unique
    CaptainFeedbackEmail row to prevent duplicate emails.
    """
    ready = feedback_email_status(year)["ready"]
    if ready:
        transaction.on_commit(lambda: send_feedback_emails_async(year))
    return ready


def build_context(captain, ratings, year, subject):
    context_labels = dict(CaptainRating.Context.choices)
    stars = [r.rating for r in ratings if r.rating is not None]

    average_display = None
    if len(stars) >= MIN_STARS_FOR_AVERAGE:
        average_display = f"{sum(stars) / len(stars):.2f}"

    entries = [
        {
            "rating_display": _fmt_rating(r.rating),
            "context": context_labels.get(r.context, "") if r.context else "",
            "rater_name": r.rater.get_name() if r.share_name else "",
            "comments": r.comments,
        }
        for r in ratings
    ]
    random.shuffle(entries)

    return {
        "recipient_name": captain.first_name,
        "year": year,
        "email_title": subject,
        "logo_url": ticket_logo_url_for_send(),
        "login_url": ticket_login_url(),
        "feedback_count": len(ratings),
        "star_count": len(stars),
        "min_stars": MIN_STARS_FOR_AVERAGE,
        "average_display": average_display,
        "entries": entries,
    }


def _send_one(row, year):
    """Returns "sent", "skipped" (someone else already claimed it) or "failed"."""
    captain = row["captain"]
    claim, created = CaptainFeedbackEmail.objects.get_or_create(
        year=year, captain=captain, defaults={"rating_count": len(row["ratings"]), "rating_ids": [rating.id for rating in row["ratings"]]}
    )
    if not created:
        return "skipped"

    try:
        subject = f"Your crew feedback — Mubadala DC Open Ballcrew {year}"
        html = render_to_string(
            "email/tickets/captain_feedback.html",
            build_context(captain, row["ratings"], year, subject),
        )
        _deliver_html_email(row["email"], subject, html, strip_tags(html))
        return "sent"
    except Exception:
        claim.delete()  # undo the claim so a later run can retry
        logger.exception("Could not email crew feedback to captain %s", captain.id)
        return "failed"


def send_feedback_emails(year):
    """
    Emails everyone who is ready. Returns {"sent": n, "failed": n}, or None if
    another run is already in progress on this machine.
    """
    if not _send_lock.acquire(blocking=False):
        return None
    try:
        sent = failed = 0
        for row in collect_feedback(year):
            if row["status"] != "ready":
                continue
            outcome = _send_one(row, year)
            if outcome == "sent":
                sent += 1
            elif outcome == "failed":
                failed += 1
        logger.info("Crew feedback emails for %s: %s sent, %s failed", year, sent, failed)
        return {"sent": sent, "failed": failed}
    finally:
        _send_lock.release()


def _run_in_thread(year):
    try:
        send_feedback_emails(year)
    except Exception:
        logger.exception("Crew feedback email run failed")
    finally:
        close_old_connections()


def send_feedback_emails_async(year):
    threading.Thread(target=_run_in_thread, args=(year,), daemon=True).start()


def post_tourney_feedback_status(year):
    """Preview final feedback rounds, including only entries not previously delivered."""
    initial = {
        row.captain_id: set(row.rating_ids or [])
        for row in CaptainFeedbackEmail.objects.filter(year=year)
    }
    delivered = {}
    for row in CaptainFeedbackDelivery.objects.filter(year=year):
        delivered.setdefault(row.captain_id, set()).update(row.rating_ids or [])
    grouped = {}
    for rating in CaptainRating.objects.filter(year=year).select_related("rater", "captain"):
        grouped.setdefault(rating.captain_id, []).append(rating)

    captains = Ballkid.objects.filter(id__in=list(grouped)).select_related("user").order_by("last_name", "first_name")
    rows = []
    counts = {"ready": 0, "no_new_feedback": 0, "no_email": 0}
    for captain in captains:
        ratings = grouped[captain.id]
        already = initial.get(captain.id, set()) | delivered.get(captain.id, set())
        new_ratings = [rating for rating in ratings if rating.id not in already]
        email = _email_for(captain)
        status_value = "no_new_feedback" if not new_ratings else ("ready" if email else "no_email")
        counts[status_value] += 1
        entries = [
            {
                "rating_display": _fmt_rating(r.rating),
                "context": dict(CaptainRating.Context.choices).get(r.context, "") if r.context else "",
                "rater_name": r.rater.get_name() if r.share_name else "",
                "comments": r.comments,
            }
            for r in new_ratings
        ]
        rows.append({
            "captain": captain.id,
            "name": captain.get_name(),
            "email": email,
            "total_feedback_count": len(ratings),
            "new_feedback_count": len(new_ratings),
            "status": status_value,
            "has_initial_notification": captain.id in initial,
            "preview_entries": entries,
        })
    return {"year": year, **counts, "rows": rows}


def send_post_tourney_feedback(year, captain_ids=None):
    """Send final/additional rounds, recording exact rating IDs to prevent repeats."""
    if not _send_lock.acquire(blocking=False):
        return None
    try:
        status_data = post_tourney_feedback_status(year)
        allowed = set(captain_ids or [row["captain"] for row in status_data["rows"]])
        sent = failed = skipped = 0
        for row in status_data["rows"]:
            if row["captain"] not in allowed or row["status"] != "ready":
                continue
            captain = Ballkid.objects.select_related("user").get(pk=row["captain"])
            ratings = list(
                CaptainRating.objects.filter(
                    year=year, captain=captain, id__in=[
                        rating_id for rating_id in (
                            set(r.id for r in CaptainRating.objects.filter(year=year, captain=captain))
                            - set(
                                list(CaptainFeedbackEmail.objects.filter(year=year, captain=captain).values_list("rating_ids", flat=True)[0] or [])
                                if CaptainFeedbackEmail.objects.filter(year=year, captain=captain).exists() else []
                            )
                        )
                    ]
                ).select_related("rater")
            )
            delivered_ids = set()
            initial = CaptainFeedbackEmail.objects.filter(year=year, captain=captain).first()
            if initial:
                delivered_ids.update(initial.rating_ids or [])
            for delivery in CaptainFeedbackDelivery.objects.filter(year=year, captain=captain):
                delivered_ids.update(delivery.rating_ids or [])
            ratings = list(CaptainRating.objects.filter(year=year, captain=captain).exclude(id__in=delivered_ids).select_related("rater"))
            if not ratings:
                skipped += 1
                continue
            rating_ids = sorted(r.id for r in ratings)
            import hashlib
            delivery_key = hashlib.sha256(f"{year}:{captain.id}:{','.join(map(str, rating_ids))}".encode()).hexdigest()
            claim, created = CaptainFeedbackDelivery.objects.get_or_create(
                delivery_key=delivery_key,
                defaults={
                    "year": year, "captain": captain,
                    "rating_ids": rating_ids, "rating_count": len(rating_ids),
                },
            )
            if not created:
                skipped += 1
                continue
            try:
                subject = f"Your final crew feedback — Mubadala DC Open Ballcrew {year}"
                html = render_to_string(
                    "email/tickets/captain_feedback.html",
                    build_context(captain, ratings, year, subject),
                )
                _deliver_html_email(_email_for(captain), subject, html, strip_tags(html))
                sent += 1
            except Exception:
                claim.delete()
                failed += 1
                logger.exception("Could not send Post-Tourney feedback to captain %s", captain.id)
        return {"sent": sent, "failed": failed, "skipped": skipped}
    finally:
        _send_lock.release()


def send_post_tourney_feedback_async(year, captain_ids=None):
    threading.Thread(
        target=_run_post_tourney_thread, args=(year, captain_ids), daemon=True
    ).start()


def _run_post_tourney_thread(year, captain_ids):
    try:
        send_post_tourney_feedback(year, captain_ids)
    except Exception:
        logger.exception("Post-Tourney captain feedback send failed for %s", year)
    finally:
        close_old_connections()
