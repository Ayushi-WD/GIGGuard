"""Background operations: policy expiry and periodic weather polling."""

from datetime import date
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Policy, PolicyStatus, Worker
from app.services.claims import trigger_event
from app.services.weather import detect_disruptions, fetch_observation


def expire_stale_policies(db: Session, today: date | None = None) -> int:
    """Mark all ACTIVE policies whose week_end < today as EXPIRED."""
    today = today or date.today()
    stmt = (
        update(Policy)
        .where(Policy.status == PolicyStatus.ACTIVE, Policy.week_end < today)
        .values(status=PolicyStatus.EXPIRED)
    )
    result = db.execute(stmt)
    db.commit()
    return result.rowcount or 0


def poll_weather_for_active_cities(db: Session) -> dict:
    """Poll weather/AQI for every city with active policies and trigger parametric claims."""
    today = date.today()
    cities = db.scalars(
        select(Worker.city)
        .join(Policy, Policy.worker_id == Worker.id)
        .where(Policy.status == PolicyStatus.ACTIVE, Policy.week_end >= today)
        .distinct()
    ).all()

    triggered_events = []
    for city in cities:
        obs = fetch_observation(city)
        disruptions = detect_disruptions(obs)
        for dtype, val in disruptions:
            event, claims = trigger_event(
                db,
                city=city,
                disruption_type=dtype,
                value=val,
                duration_hours=1.0,  # free-tier weather API reports last 1 hour
                source=obs.source,
            )
            if event:
                triggered_events.append({
                    "city": city,
                    "type": dtype.value,
                    "value": val,
                    "claims_created": len(claims),
                })

    db.commit()
    return {
        "cities_checked": len(cities),
        "events_triggered": triggered_events,
    }
