#!/usr/bin/env python3
"""
Scheduled Audit Checkpoint Job

Creates daily external audit checkpoints for tamper-evident record keeping.

SECURITY: Run via cron to create immutable audit snapshots outside database.

Cron Example (daily at midnight):
    0 0 * * * cd /app/backend && python scripts/scheduled_audit_checkpoint.py

Docker Compose Example:
    Add to docker-compose.yml:
    ```yaml
    tenderguard-checkpoint:
      image: tenderguard-backend
      command: python scripts/scheduled_audit_checkpoint.py
      volumes:
        - audit_checkpoints:/var/tenderguard/audit_checkpoints
      environment:
        - DATABASE_URL=postgresql://...
      deploy:
        restart_policy:
          condition: none  # Run once per invocation
    ```
"""
import sys
import logging
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.services.audit_checkpoint import export_audit_checkpoint

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/tenderguard/checkpoint.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def main():
    """
    Main checkpoint job execution.
    """
    logger.info("Starting scheduled audit checkpoint job")
    
    db = SessionLocal()
    
    try:
        # Export checkpoint
        result = export_audit_checkpoint(db, reason="scheduled", actor="cron_job")
        
        logger.info(
            f"Checkpoint created successfully: {result['checkpoint_id']} "
            f"({result['total_blocks']} blocks, {result['file_size_bytes']} bytes)"
        )
        
        logger.info(f"Checkpoint saved to: {result['checkpoint_file']}")
        logger.info(f"Chain head hash: {result['chain_head_hash']}")
        
        return 0
    
    except Exception as e:
        logger.error(f"Failed to create checkpoint: {str(e)}", exc_info=True)
        return 1
    
    finally:
        db.close()


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
