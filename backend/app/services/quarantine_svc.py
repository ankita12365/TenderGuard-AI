"""
Quarantine service — writes rejected ingestion rows to the quarantine table.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.quarantine import QuarantineRecord, QuarantineReason, QuarantineStatus


def quarantine_row(
    db:           Session,
    entity_type:  str,
    raw_data:     dict[str, Any],
    reason:       QuarantineReason,
    reason_detail: Optional[str] = None,
    source_file:  Optional[str]  = None,
    source_row:   Optional[int]  = None,
) -> QuarantineRecord:
    """
    Persist a rejected row into quarantine_records.
    Flushes (does not commit) so it participates in the caller's transaction.
    """
    record = QuarantineRecord(
        source_file  = source_file,
        source_row   = source_row,
        entity_type  = entity_type,
        raw_data     = json.dumps(raw_data, default=str),
        reason       = reason,
        reason_detail = reason_detail,
        status       = QuarantineStatus.PENDING,
    )
    db.add(record)
    db.flush()
    return record
