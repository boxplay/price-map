from __future__ import annotations


def summarize_history(rows):
    overconfidence_flags = 0
    for row in rows:
        if not row.get("direction_correct") and row.get("predicted_up_probability", 0.0) >= 0.7:
            overconfidence_flags += 1
    return {"rows": len(rows), "overconfidence_flags": overconfidence_flags}
