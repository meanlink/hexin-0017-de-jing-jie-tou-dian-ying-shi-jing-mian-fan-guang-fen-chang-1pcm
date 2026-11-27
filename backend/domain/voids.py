from core.errors import DomainError
from domain.day_locks import location_schedule, meter_day
from domain.surveys import regroup


def review_day(conn, day):
    """Hold the day's active call sheets and restore those still intact.

    Every active sheet is paused while its takes are regrouped at the
    threshold of the survey it was signed from. A sheet recovers on its
    own when its original takes are all still valid and still cluster
    together. Sheets stay held when the day cannot be regrouped at all.
    """
    conn.execute(
        """UPDATE call_sheets SET held_at=now()
           WHERE shoot_day=%s AND cancelled_at IS NULL AND held_at IS NULL""", (day,),
    )
    sheets = conn.execute(
        """SELECT c.id, s.distance FROM call_sheets c
           JOIN reflection_surveys s ON s.id=c.survey_id
           WHERE c.shoot_day=%s AND c.cancelled_at IS NULL ORDER BY c.id""", (day,),
    ).fetchall()
    groups_by_threshold = {}
    held, restored = [], []
    for sheet in sheets:
        threshold = sheet["distance"]
        if threshold not in groups_by_threshold:
            try:
                groups_by_threshold[threshold] = regroup(conn, day, threshold)
            except DomainError:
                groups_by_threshold[threshold] = None
        groups = groups_by_threshold[threshold]
        takes = {
            row["take_id"] for row in conn.execute(
                "SELECT take_id FROM surface_calls WHERE sheet_id=%s", (sheet["id"],)
            ).fetchall()
        }
        cluster_of = (
            {row["id"]: key for key, group in enumerate(groups) for row in group}
            if groups is not None else {}
        )
        if takes and all(take in cluster_of for take in takes) \
                and len({cluster_of[take] for take in takes}) == 1:
            conn.execute("UPDATE call_sheets SET held_at=NULL WHERE id=%s", (sheet["id"],))
            restored.append(sheet["id"])
        else:
            held.append(sheet["id"])
    return {"sheets_held": held, "sheets_restored": restored}


def void_meter(conn, day, meter_tag, user_id):
    location_schedule(conn)
    meter_day(conn, day)
    existing = conn.execute(
        "SELECT * FROM meter_voids WHERE shoot_day=%s AND meter_tag=%s", (day, meter_tag)
    ).fetchone()
    if existing is not None:
        return {"void": existing, "takes_voided": [], "reviewed": False,
                "sheets_held": [], "sheets_restored": []}
    void = conn.execute(
        """INSERT INTO meter_voids(shoot_day,meter_tag,created_by)
           VALUES (%s,%s,%s) RETURNING *""", (day, meter_tag, user_id),
    ).fetchone()
    marked = conn.execute(
        """UPDATE reflection_takes t SET voided_at=now() FROM exterior_shots s
           WHERE t.shot=s.code AND s.shoot_day=%s AND t.meter_tag=%s AND t.voided_at IS NULL
           RETURNING t.id""", (day, meter_tag),
    ).fetchall()
    review = review_day(conn, day)
    return {"void": void, "takes_voided": [row["id"] for row in marked],
            "reviewed": True, **review}


def day_voids(conn, day):
    return conn.execute(
        "SELECT * FROM meter_voids WHERE shoot_day=%s ORDER BY id", (day,)
    ).fetchall()
