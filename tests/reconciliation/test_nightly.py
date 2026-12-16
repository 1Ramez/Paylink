from datetime import date

from paylink.modules.reconciliation.application.jobs import run_nightly


def test_nightly_job_resolves_each_biller_file_and_runs_reconciliation():
    day = date(2026, 12, 15)

    class FakeReconciler:
        def __init__(self) -> None:
            self.runs: list[tuple[str, date, str]] = []

        def run(self, biller_code: str, business_date: date, file_path: str) -> str:
            self.runs.append((biller_code, business_date, file_path))
            return file_path

    reconciler = FakeReconciler()

    results = run_nightly(
        ["ELECTROCO", "AQUACO"],
        day,
        reconciler,
        lambda code, run_date: f"settlements/{code}_{run_date.isoformat()}.csv",
    )

    assert results == [
        "settlements/ELECTROCO_2026-12-15.csv",
        "settlements/AQUACO_2026-12-15.csv",
    ]
    assert len(reconciler.runs) == 2
