ALTER TABLE reflection_takes ADD COLUMN voided_at timestamptz;
ALTER TABLE reflection_takes DROP CONSTRAINT reflection_takes_shot_ground_meter_tag_key;
CREATE UNIQUE INDEX reflection_take_slot
    ON reflection_takes(shot, ground, meter_tag) WHERE voided_at IS NULL;
CREATE TABLE meter_voids (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shoot_day date NOT NULL,
    meter_tag text NOT NULL,
    created_by bigint NOT NULL REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(shoot_day, meter_tag)
);
ALTER TABLE call_sheets ADD COLUMN held_at timestamptz;
ALTER TABLE reflection_surveys ADD COLUMN created_at timestamptz NOT NULL DEFAULT now();
