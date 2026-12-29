"""Synthetic timezone fixture; not a claim about any broker clock."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
EPOCH_WALL = datetime(1970, 1, 1)
LONDON = ZoneInfo("Europe/London")
NEW_YORK = ZoneInfo("America/New_York")
HYPOTHESES = {
    "london_civil": (LONDON, 0),
    "london_plus_2": (LONDON, 2),
    "new_york_plus_7": (NEW_YORK, 7),
}


def is_utc(value):
    if not isinstance(value,datetime) or value.tzinfo is None:
        return False
    try:
        return value.utcoffset() == timedelta(0)
    except (ValueError,TypeError,OverflowError):
        return False


def offset_valid(value):
    # E003 OnInit rejects 9999 sentinel, sub-hour and outside +/-14h.
    return type(value) is int and -840 <= value <= 840 and value % 60 == 0


def wall_and_offset(instant, hypothesis):
    if not is_utc(instant) or type(hypothesis) is not str or hypothesis not in HYPOTHESES:
        raise ValueError("UTC anchor and declared hypothetical clock required")
    zone, shift = HYPOTHESES[hypothesis]
    try:
        local = instant.astimezone(zone)
        wall = local.replace(tzinfo=None) + timedelta(hours=shift)
        offset = int(local.utcoffset().total_seconds() // 60) + shift*60
    except (ValueError,TypeError,OverflowError,OSError) as exc:
        raise ValueError("unrepresentable clock mapping") from exc
    return wall, offset


def wall_seconds(wall):
    if not isinstance(wall,datetime) or wall.tzinfo is not None or wall.microsecond:
        raise ValueError("server display requires naive integer-second datetime")
    return int((wall-EPOCH_WALL).total_seconds())


def utc_from_server(server, offset_mins):
    """Mirrors public Session.mqh UtcFromServer arithmetic, with input guard."""
    if type(server) is not int or not offset_valid(offset_mins):
        raise ValueError("invalid UTC/server seconds or unknown offset")
    return server-offset_mins*60


def within_entry_window(utc_seconds):
    """Mirrors public Session.mqh WithinEntryWindow [14:00,15:00) UTC."""
    if type(utc_seconds) is not int:
        raise ValueError("UTC seconds must be integer, not boolean")
    return 14*3600 <= utc_seconds % 86400 < 15*3600


@dataclass(frozen=True)
class ClockObservation:
    server_wall: datetime
    trusted_utc: datetime | None
    configured_offset_mins: int | None
    hypothetical_rule: str | None = None


def verify_observation(obs):
    """Only corroborated UTC anchors may resolve a server display.

    An actual broker requires independent UTC/server evidence; a zone label
    alone is not evidence. A synthetic hypothesis may add a consistency test.
    """
    if (not isinstance(obs,ClockObservation) or not is_utc(obs.trusted_utc)
            or not isinstance(obs.server_wall,datetime) or obs.server_wall.tzinfo is not None
            or not offset_valid(obs.configured_offset_mins)
            or (obs.hypothetical_rule is not None and
                (type(obs.hypothetical_rule) is not str or obs.hypothetical_rule not in HYPOTHESES))):
        raise ValueError("unknown clock mapping")
    if obs.trusted_utc.microsecond or obs.server_wall.microsecond:
        raise ValueError("fixture works at integer-second resolution")
    actual = utc_from_server(wall_seconds(obs.server_wall),obs.configured_offset_mins)
    try:
        expected = int(obs.trusted_utc.timestamp())
    except (ValueError,TypeError,OverflowError,OSError) as exc:
        raise ValueError("unrepresentable UTC anchor") from exc
    if actual != expected:
        raise ValueError("configured offset contradicts UTC anchor")
    if obs.hypothetical_rule is not None:
        expected_wall,expected_offset=wall_and_offset(obs.trusted_utc,obs.hypothetical_rule)
        if obs.server_wall != expected_wall or obs.configured_offset_mins != expected_offset:
            raise ValueError("observation contradicts hypothetical rule")
    return actual


@dataclass
class DecisionGate:
    """Synthetic once-per-UTC-day entry-window observer; not order logic."""
    last_utc: int | None = None
    attempted_days: set[int] | None = None

    def __post_init__(self):
        if self.attempted_days is None:
            self.attempted_days=set()

    def observe(self, observation):
        try:
            utc_seconds=verify_observation(observation)
        except ValueError:
            return "clock_unknown_or_contradictory"
        # Same-second market ticks can be legitimate; backwards UTC is not.
        if self.last_utc is not None and utc_seconds < self.last_utc:
            return "nonmonotonic_utc"
        self.last_utc=utc_seconds
        day=utc_seconds//86400
        if day in self.attempted_days:
            return "already_attempted_utc_day"
        if not within_entry_window(utc_seconds):
            return "outside_window_no_backfill"
        self.attempted_days.add(day)
        return "eligible_first_verified_tick"


_OFFSET_OMITTED=object()


def observation(instant, rule, configured_offset=_OFFSET_OMITTED):
    wall,offset=wall_and_offset(instant,rule)
    # An explicitly unknown offset is not replaced by a synthetic assumption.
    return ClockObservation(wall,instant,offset if configured_offset is _OFFSET_OMITTED else configured_offset,rule)
