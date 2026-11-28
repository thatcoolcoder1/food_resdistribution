from datetime import datetime

def compute_urgency_score(expiry_time, storage_type: str) -> str:
    """Calculates expiry urgency and returns category label."""
    if isinstance(expiry_time, str):
        expiry_time = datetime.fromisoformat(expiry_time)
    delta = (expiry_time - datetime.now()).total_seconds() / 3600

    if delta < 2: return "CRITICAL"
    if delta < 6: return "HIGH"
    if delta < 12: return "MEDIUM"
    return "LOW"
