# Import every model here so that Base.metadata discovers all tables
from app.models.tender              import Tender, TenderStatus, TenderCategory          # noqa: F401
from app.models.vendor              import Vendor                                         # noqa: F401
from app.models.vendor_relationship import VendorRelationship, RelationshipType          # noqa: F401
from app.models.bid                 import Bid                                            # noqa: F401
from app.models.boq_item            import BoqItem                                        # noqa: F401
from app.models.risk_assessment     import RiskAssessment, RiskCategory                  # noqa: F401
from app.models.quarantine          import QuarantineRecord, QuarantineReason, QuarantineStatus  # noqa: F401
from app.models.activity_log        import ActivityLog                                   # noqa: F401
from app.models.audit_log           import AuditLog                                      # noqa: F401
from app.models.user                import User                                          # noqa: F401
from app.models.user_session        import UserSession                                   # noqa: F401
from app.models.ingest_job          import IngestJob                                     # noqa: F401
