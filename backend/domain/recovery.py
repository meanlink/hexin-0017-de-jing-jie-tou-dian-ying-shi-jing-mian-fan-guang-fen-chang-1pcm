from core.errors import DomainError
from domain.call_sheets import get_sheet
from domain.day_locks import location_schedule, meter_day
from domain.reflections import cutoff, record
from domain.shots import shot
from domain.surveys import get, regroup


def recover(conn, sheet_id, body):
    """Restore a paused call sheet, optionally recording supplementary takes.

    The resurvey and the recovery are submitted together: the grouping the
    crew planned with must still be current, the substitute takes must be
    valid readings for the original shot and ground, and every selected
    take must land in one reflection group at the sheet's original
    threshold. Any failure leaves the sheet paused.
    """
    location_schedule(conn)
    sheet = conn.execute("SELECT * FROM call_sheets WHERE id=%s", (sheet_id,)).fetchone()
    if sheet is None:
        raise DomainError(404, "Call sheet not found")
    if sheet["cancelled_at"] is not None:
        raise DomainError(409, "A revoked call sheet cannot be restored")
    if sheet["held_at"] is None:
        raise DomainError(409, "Only a paused call sheet can be restored")
    day = sheet["shoot_day"]
    meter_day(conn, day)
    survey = get(conn, body.survey_id)
    if survey["shoot_day"] != day:
        raise DomainError(409, "The survey covers a different shoot day")
    threshold = conn.execute(
        "SELECT distance FROM reflection_surveys WHERE id=%s", (sheet["survey_id"],)
    ).fetchone()["distance"]
    if survey["distance"] != threshold:
        raise DomainError(409, "Recovery must use the call sheet's original survey threshold")
    if cutoff(conn, day) != survey["cutoff"]:
        raise DomainError(409, "New meter takes require resurveying this shoot day")
    newer_void = conn.execute(
        "SELECT 1 FROM meter_voids WHERE shoot_day=%s AND created_at>%s LIMIT 1",
        (day, survey["created_at"]),
    ).fetchone()
    if newer_void:
        raise DomainError(409, "Meter readings were voided after this survey, resurvey the shoot day")
    for take in body.takes:
        if shot(conn, take.shot)["shoot_day"] != day:
            raise DomainError(409, "Supplementary takes must belong to the call sheet's shoot day")
        record(conn, take)
    calls = conn.execute(
        "SELECT * FROM surface_calls WHERE sheet_id=%s", (sheet_id,)
    ).fetchall()
    by_shot = {call["shot"]: call for call in calls}
    if len({cue.shot for cue in body.cues}) != len(body.cues) \
            or {cue.shot for cue in body.cues} != set(by_shot):
        raise DomainError(409, "Choose one take for every shot on the call sheet")
    selected = []
    for cue in body.cues:
        take = conn.execute(
            "SELECT * FROM reflection_takes WHERE id=%s", (cue.take_id,)
        ).fetchone()
        if take is None or take["voided_at"] is not None:
            raise DomainError(409, "Recovery takes must be valid meter readings")
        if take["shot"] != cue.shot or take["ground"] != by_shot[cue.shot]["ground"]:
            raise DomainError(409, "Recovery takes must keep the original shot and ground")
        selected.append(take)
    groups = regroup(conn, day, threshold)
    cluster_of = {row["id"]: key for key, group in enumerate(groups) for row in group}
    if any(take["id"] not in cluster_of for take in selected) \
            or len({cluster_of[take["id"]] for take in selected}) != 1:
        raise DomainError(409, "Selected takes do not share one reflection group")
    with conn.cursor() as cursor:
        cursor.executemany(
            "UPDATE surface_calls SET take_id=%s WHERE sheet_id=%s AND shot=%s",
            [(take["id"], sheet_id, take["shot"]) for take in selected],
        )
    conn.execute("UPDATE call_sheets SET held_at=NULL WHERE id=%s", (sheet_id,))
    return get_sheet(conn, sheet_id)
