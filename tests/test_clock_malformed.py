from dataclasses import replace
from datetime import datetime, timezone
import unittest

from research.clock_audit.fixture import (
    ClockObservation, DecisionGate, observation, verify_observation, wall_and_offset,
    wall_seconds, utc_from_server, within_entry_window, is_utc)

UTC=timezone.utc
START=datetime(2023,3,20,14,tzinfo=UTC)
UNKNOWN="clock_unknown_or_contradictory"


class MalformedClockTests(unittest.TestCase):
    def setUp(self):
        self.good=observation(START,"new_york_plus_7")

    def assert_unknown_without_mutation(self, bad):
        gate=DecisionGate()
        self.assertEqual(gate.observe(bad),UNKNOWN)
        self.assertIsNone(gate.last_utc)
        self.assertEqual(gate.attempted_days,set())
        self.assertEqual(gate.observe(self.good),"eligible_first_verified_tick")
        before=(gate.last_utc,set(gate.attempted_days))
        self.assertEqual(gate.observe(bad),UNKNOWN)
        self.assertEqual((gate.last_utc,gate.attempted_days),before)

    def test_malformed_observation_object_and_utc(self):
        for bad in (None,True,[],{},replace(self.good,trusted_utc=None),
                    replace(self.good,trusted_utc=True),replace(self.good,trusted_utc=[]),
                    replace(self.good,trusted_utc="2023-03-20T14:00:00Z")):
            self.assert_unknown_without_mutation(bad)
        self.assertFalse(is_utc(None))
        self.assertFalse(is_utc(True))

    def test_malformed_server_wall(self):
        for wall in (None,False,[],{},123,START,"2023-03-20 17:00",
                     self.good.server_wall.replace(microsecond=1)):
            self.assert_unknown_without_mutation(replace(self.good,server_wall=wall))

    def test_unhashable_rule_and_boolean_rule(self):
        for rule in ([],{},["new_york_plus_7"],True,False,12,"unknown"):
            self.assert_unknown_without_mutation(replace(self.good,hypothetical_rule=rule))
            with self.assertRaises(ValueError):
                wall_and_offset(START,rule)

    def test_boolean_nonintegral_and_unknown_offsets(self):
        for offset in (None,True,False,180.0,180.5,float("nan"),float("inf"),
                       "180",[],{},90,9999):
            self.assert_unknown_without_mutation(replace(self.good,configured_offset_mins=offset))
            with self.assertRaises(ValueError):
                utc_from_server(1,offset)
        self.assert_unknown_without_mutation(observation(START,"new_york_plus_7",None))

    def test_arithmetic_helpers_normalize_invalid_types(self):
        for bad in (None,True,False,180.0,[],{}, "14:00"):
            with self.assertRaises(ValueError):
                utc_from_server(bad,180)
            with self.assertRaises(ValueError):
                within_entry_window(bad)
        for bad in (None,True,[],{},START):
            with self.assertRaises(ValueError):
                wall_seconds(bad)
        for bad in (None,True,[],{},START.replace(tzinfo=None)):
            with self.assertRaises(ValueError):
                wall_and_offset(bad,"new_york_plus_7")

    def test_valid_control_still_resolves(self):
        self.assertEqual(verify_observation(self.good),int(START.timestamp()))
        self.assertEqual(DecisionGate().observe(self.good),"eligible_first_verified_tick")


if __name__=="__main__":
    unittest.main()
