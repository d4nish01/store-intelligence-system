# PROMPT:
# The CONVERSION_DROP check in app/anomalies.py claimed to need two weeks of daily
# baseline data, but it counted POS transaction rows against a magic 5 instead of
# counting distinct days, so the declared constant was never used. I asked for tests
# that pin the baseline rule: a busy single day is not a baseline, and a store with
# fourteen days of POS history clears the guard.
#
# CHANGES MADE:
# I wrote the two boundary tests myself and ran them against the old and new code to
# confirm the first one fails before the fix.

import uuid
from datetime import datetime, timedelta

from app.database import PosTransaction


def _add_pos(db, store_id: str, timestamp: datetime) -> None:
    db.add(PosTransaction(
        transaction_id=str(uuid.uuid4()),
        store_id=store_id,
        timestamp=timestamp,
        basket_value_inr=499.0,
    ))


class TestConversionBaseline:
    def test_busy_single_day_is_not_a_baseline(self, client, db):
        store = "STORE_AN_BASE_ONEDAY"
        now = datetime.utcnow()
        for minutes in range(6):
            _add_pos(db, store, now - timedelta(minutes=10 * minutes))
        db.commit()

        resp = client.get(f"/stores/{store}/anomalies")
        conv = [a for a in resp.json()["anomalies"] if a["type"] == "CONVERSION_DROP"]
        assert len(conv) == 1
        assert conv[0]["severity"] == "INFO"

    def test_fourteen_distinct_days_clear_the_baseline(self, client, db):
        store = "STORE_AN_BASE_14DAYS"
        now = datetime.utcnow()
        for days in range(1, 15):
            _add_pos(db, store, now - timedelta(days=days))
        db.commit()

        resp = client.get(f"/stores/{store}/anomalies")
        baseline = [
            a for a in resp.json()["anomalies"]
            if a["type"] == "CONVERSION_DROP" and a["severity"] == "INFO"
        ]
        assert baseline == []
