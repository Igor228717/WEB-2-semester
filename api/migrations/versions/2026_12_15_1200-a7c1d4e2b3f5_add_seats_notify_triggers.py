"""add seats notify triggers

Revision ID: a7c1d4e2b3f5
Revises: 7222c5e25ea9
Create Date: 2026-12-15 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7c1d4e2b3f5"
down_revision: Union[str, Sequence[str], None] = "7222c5e25ea9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


FUNCTION = """
CREATE OR REPLACE FUNCTION notify_seats() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    eid bigint;
    free integer;
    st text;
BEGIN
    IF TG_TABLE_NAME = 'registrations' THEN
        IF TG_OP = 'DELETE' THEN
            eid := OLD.event_id;
        ELSE
            eid := NEW.event_id;
        END IF;
    ELSE
        eid := NEW.id;
    END IF;

    SELECT e.capacity - count(r.id) FILTER (WHERE r.status = 'active'), e.status
      INTO free, st
      FROM events e
      LEFT JOIN registrations r ON r.event_id = e.id
     WHERE e.id = eid
     GROUP BY e.id;

    -- Событие уже удалено (каскад от registrations) — уведомлять некого.
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF st <> 'published' THEN
        free := 0;
    END IF;

    PERFORM pg_notify(
        'seats',
        json_build_object('event_id', eid, 'free_seats', free, 'status', st)::text
    );
    RETURN NULL;
END;
$$;
"""

EVENTS_TRIGGER = """
CREATE TRIGGER events_notify_seats
AFTER UPDATE OF capacity, status ON events
FOR EACH ROW EXECUTE FUNCTION notify_seats();
"""

REGISTRATIONS_TRIGGER = """
CREATE TRIGGER registrations_notify_seats
AFTER INSERT OR DELETE OR UPDATE OF status ON registrations
FOR EACH ROW EXECUTE FUNCTION notify_seats();
"""


def upgrade() -> None:
    op.execute(FUNCTION)
    op.execute(EVENTS_TRIGGER)
    op.execute(REGISTRATIONS_TRIGGER)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS registrations_notify_seats ON registrations;")
    op.execute("DROP TRIGGER IF EXISTS events_notify_seats ON events;")
    op.execute("DROP FUNCTION IF EXISTS notify_seats();")
