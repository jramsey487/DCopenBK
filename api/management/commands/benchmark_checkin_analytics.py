"""Measure check-in analytics recomputation without persisting benchmark results."""

import time
import tracemalloc

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from api.models.ballkid import Ballkid, CheckinAnalytics, CheckinHistory
from api.views.ballkid import recalc_checkin_analytics


class _RollbackBenchmark(Exception):
    """Force the benchmark transaction to roll back after measuring the work."""


class Command(BaseCommand):
    help = (
        "Benchmark check-in analytics recomputation and roll back its database "
        "writes. This still performs the full query/compute workload."
    )

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=timezone.localdate().year)
        parser.add_argument(
            "--ballkid-id",
            type=int,
            help="Benchmark one ballkid instead of the full active roster.",
        )
        parser.add_argument(
            "--confirm-rollback",
            action="store_true",
            help=(
                "Required acknowledgement: the command runs the real "
                "recalculation inside a transaction and rolls back its writes."
            ),
        )

    def handle(self, *args, **options):
        if not options["confirm_rollback"]:
            raise CommandError(
                "This benchmark performs the real recalculation workload. "
                "Re-run with --confirm-rollback to acknowledge that writes "
                "will be rolled back."
            )

        year = options["year"]
        ballkid_id = options["ballkid_id"]
        ballkid = None
        if ballkid_id is not None:
            try:
                ballkid = Ballkid.objects.get(pk=ballkid_id)
            except Ballkid.DoesNotExist as exc:
                raise CommandError(f"Ballkid {ballkid_id} does not exist.") from exc

        histories = CheckinHistory.objects.filter(start__year=year)
        if ballkid is not None:
            histories = histories.filter(ballkid_id=ballkid.pk)
            roster_count = 1
        else:
            roster_count = Ballkid.objects.filter(is_active=True).count()

        history_count = histories.count()
        scope = f"ballkid {ballkid.pk}" if ballkid is not None else "all active ballkids"

        self.stdout.write(
            f"Benchmark scope: {scope}; year: {year}; "
            f"matching histories: {history_count}; roster rows: {roster_count}"
        )
        self.stdout.write(
            "Running the production calculation inside a transaction that will "
            "be rolled back. This still consumes database and CPU resources."
        )

        elapsed = 0.0
        peak_bytes = 0
        query_count = 0
        query_types = {}

        try:
            with CaptureQueriesContext(connection) as captured:
                with transaction.atomic():
                    tracemalloc.start()
                    started = time.perf_counter()
                    try:
                        recalc_checkin_analytics(
                            ballkid=ballkid,
                            now=timezone.now(),
                            year=year,
                        )
                    finally:
                        elapsed = time.perf_counter() - started
                        _current_bytes, peak_bytes = tracemalloc.get_traced_memory()
                        tracemalloc.stop()

                    query_count = len(captured)
                    for query in captured:
                        statement = query["sql"].lstrip().split(None, 1)
                        operation = statement[0].upper() if statement else "OTHER"
                        query_types[operation] = query_types.get(operation, 0) + 1

                    raise _RollbackBenchmark
        except _RollbackBenchmark:
            pass

        self.stdout.write(self.style.SUCCESS("Benchmark completed; database writes rolled back."))
        self.stdout.write(f"Elapsed: {elapsed:.3f} seconds")
        self.stdout.write(f"SQL queries: {query_count}")
        self.stdout.write(f"Peak traced Python memory: {peak_bytes / (1024 * 1024):.2f} MiB")
        self.stdout.write(
            "SQL by operation: "
            + ", ".join(f"{kind}={count}" for kind, count in sorted(query_types.items()))
        )

        if CheckinAnalytics.objects.filter(year=year, **(
            {"ballkid_id": ballkid.pk} if ballkid is not None else {}
        )).exists():
            self.stdout.write(
                self.style.WARNING(
                    "An analytics row exists after rollback; it may have existed "
                    "before the benchmark."
                )
            )
