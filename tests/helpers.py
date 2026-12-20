from core.patient import Patient


def P(pid, arrival, burst, priority=1, deadline=20):
    return Patient(pid, arrival, burst, priority, deadline)


def pad(seq, length):
    """Expected timeline: given prefix, then idle (None) up to wave length."""
    return list(seq) + [None] * (length - len(seq))


def by_id(result):
    return {p.id: p for p in result.patients}
