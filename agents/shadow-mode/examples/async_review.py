from shadow_mode import Mirror, Store, assess


def reviewer(x):
    return "review" if x["total"] > 100 else "allow"


db = Store(":memory:")
with Mirror(db, "experiment", reviewer) as mirror:
    future = mirror.submit("T-1", {"total": 115})
    db.put("experiment", {"id": "T-1", "reference": "review"})
    if future:
        future.result()
print(assess(db.rows("experiment")))
