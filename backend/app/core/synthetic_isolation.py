"""
Synthetic Data Isolation Utilities

SECURITY: Prevents demo/synthetic data from polluting production queries.
All production API endpoints should filter synthetic data using these utilities.
"""
from typing import TypeVar, Type
from sqlalchemy.orm import Query
from sqlalchemy import inspect

from app.core.config import settings

T = TypeVar('T')


def has_synthetic_flag(model_class: Type[T]) -> bool:
    """
    Check if a model has the is_synthetic column.
    
    Args:
        model_class: SQLAlchemy model class
        
    Returns:
        True if model has is_synthetic column, False otherwise
    """
    mapper = inspect(model_class)
    return 'is_synthetic' in [c.key for c in mapper.columns]


def filter_production_data(query: Query, model_class: Type[T]) -> Query:
    """
    Filter out synthetic/demo data from production queries.
    
    SECURITY BEHAVIOR:
    - In production (ENVIRONMENT=production): Always filters WHERE is_synthetic = False
    - In demo mode (DEMO_MODE=true): Returns all data (includes synthetic)
    - If model lacks is_synthetic column: Returns query unchanged
    
    Args:
        query: SQLAlchemy query to filter
        model_class: Model class being queried
        
    Returns:
        Filtered query excluding synthetic data in production
        
    Example:
        query = db.query(Tender)
        query = filter_production_data(query, Tender)
        results = query.all()  # Only operational tenders in production
    """
    # Skip filtering if model doesn't support synthetic isolation
    if not has_synthetic_flag(model_class):
        return query
    
    # In DEMO_MODE, include synthetic data for testing/demonstration
    if settings.DEMO_MODE:
        return query
    
    # In production, ALWAYS exclude synthetic data
    if settings.ENVIRONMENT.lower() == "production":
        return query.filter(model_class.is_synthetic == False)  # noqa: E712
    
    # In development (non-demo), filter out synthetic data by default
    return query.filter(model_class.is_synthetic == False)  # noqa: E712


def mark_as_synthetic(instance: T) -> T:
    """
    Mark a model instance as synthetic/demo data.
    
    Args:
        instance: SQLAlchemy model instance
        
    Returns:
        The same instance with is_synthetic=True if supported
        
    Example:
        tender = Tender(title="Demo Tender")
        tender = mark_as_synthetic(tender)
        db.add(tender)
    """
    if hasattr(instance, 'is_synthetic'):
        instance.is_synthetic = True
    return instance


def mark_as_operational(instance: T) -> T:
    """
    Explicitly mark a model instance as operational (non-synthetic).
    
    Args:
        instance: SQLAlchemy model instance
        
    Returns:
        The same instance with is_synthetic=False if supported
        
    Example:
        tender = Tender(title="Real Procurement")
        tender = mark_as_operational(tender)
        db.add(tender)
    """
    if hasattr(instance, 'is_synthetic'):
        instance.is_synthetic = False
    return instance


def count_synthetic_records(db, model_class: Type[T]) -> dict:
    """
    Count synthetic vs operational records in a table.
    
    Args:
        db: Database session
        model_class: Model class to count
        
    Returns:
        Dictionary with 'operational', 'synthetic', and 'total' counts
        
    Example:
        stats = count_synthetic_records(db, Tender)
        print(f"Operational: {stats['operational']}, Synthetic: {stats['synthetic']}")
    """
    if not has_synthetic_flag(model_class):
        total = db.query(model_class).count()
        return {'operational': total, 'synthetic': 0, 'total': total, 'has_isolation': False}
    
    total = db.query(model_class).count()
    synthetic = db.query(model_class).filter(model_class.is_synthetic == True).count()  # noqa: E712
    operational = total - synthetic
    
    return {
        'operational': operational,
        'synthetic': synthetic,
        'total': total,
        'has_isolation': True,
        'synthetic_percentage': (synthetic / total * 100) if total > 0 else 0.0
    }


def purge_synthetic_data(db, model_class: Type[T]) -> int:
    """
    Delete all synthetic records from a table.
    
    SECURITY: Only available in DEMO_MODE environments.
    
    Args:
        db: Database session
        model_class: Model class to purge
        
    Returns:
        Number of records deleted
        
    Raises:
        RuntimeError: If called in production or without DEMO_MODE
    """
    if settings.ENVIRONMENT.lower() == "production" or not settings.DEMO_MODE:
        raise RuntimeError(
            "purge_synthetic_data() is only available in DEMO_MODE. "
            f"Current: ENVIRONMENT={settings.ENVIRONMENT}, DEMO_MODE={settings.DEMO_MODE}"
        )
    
    if not has_synthetic_flag(model_class):
        return 0
    
    deleted_count = db.query(model_class).filter(model_class.is_synthetic == True).delete()  # noqa: E712
    db.commit()
    
    return deleted_count


# Convenience function for API endpoints
def apply_production_filters(query: Query, *model_classes: Type[T]) -> Query:
    """
    Apply production data filters to a query involving multiple models.
    
    Args:
        query: SQLAlchemy query
        *model_classes: Model classes involved in the query
        
    Returns:
        Query with production filters applied
        
    Example:
        query = db.query(Tender).join(Bid)
        query = apply_production_filters(query, Tender, Bid)
    """
    for model_class in model_classes:
        query = filter_production_data(query, model_class)
    return query
