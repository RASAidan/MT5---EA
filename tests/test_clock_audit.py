from datetime import datetime, timedelta, timezone
from dataclasses import replace
import unittest

from research.clock_audit.fixture import (
    ClockObservation, DecisionGate, observation, verify_observation,
    wall_and_offset, wall_seconds, utc_from_server, within_entry_window)

UTC=timezone.utc


def at(y,m,d,h=12,minute=0,second=0):
    return datetime(y,m,d,h,minute,second,tzinfo=UTC)


class ClockSafetyTests(unittest.TestCase):
    def test_winter_and_summer_hypotheses_2021_23(self):
        for y in (2021,2022,2023):
            for instant,offset in ((at(y,1,15),120),(at(y,7,15),180)):
                for rule in ("london_plus_2","new_york_plus_7"):
                    obs=observation(instant,rule)
                    self.assertEqual(obs.configured_offset_mins,offset)
                    self.assertEqual(verify_observation(obs),int(instant.timestamp()))
            self.assertEqual(wall_and_offset(at(y,1,15),"london_civil")[1],0)
            self.assertEqual(wall_and_offset(at(y,7,15),"london_civil")[1],60)

    def test_march_mismatch_all_three_years(self):
        for instant in (at(2021,3,20),at(2022,3,19),at(2023,3,18)):
            lon=observation(instant,"london_plus_2")
            ny=observation(instant,"new_york_plus_7")
            self.assertEqual((lon.configured_offset_mins,ny.configured_offset_mins),(120,180))
            self.assertEqual(ny.server_wall-lon.server_wall,timedelta(hours=1))
            with self.assertRaises(ValueError):
                verify_observation(replace(ny,configured_offset_mins=120))

    def test_october_november_mismatch_all_three_years(self):
        for instant in (at(2021,11,2),at(2022,11,2),at(2023,11,2)):
            lon=observation(instant,"london_plus_2")
            ny=observation(instant,"new_york_plus_7")
            self.assertEqual((lon.configured_offset_mins,ny.configured_offset_mins),(120,180))
            self.assertEqual(ny.server_wall-lon.server_wall,timedelta(hours=1))

    def test_exact_us_spring_transition_2023(self):
        a=observation(at(2023,3,12,6,59,59),"new_york_plus_7")
        b=observation(at(2023,3,12,7),"new_york_plus_7")
        self.assertEqual((a.configured_offset_mins,b.configured_offset_mins),(120,180))
        self.assertEqual(b.server_wall-a.server_wall,timedelta(hours=1,seconds=1))
        self.assertEqual(verify_observation(b)-verify_observation(a),1)

    def test_exact_uk_spring_transition_2023(self):
        a=observation(at(2023,3,26,0,59,59),"london_plus_2")
        b=observation(at(2023,3,26,1),"london_plus_2")
        self.assertEqual((a.configured_offset_mins,b.configured_offset_mins),(120,180))
        self.assertEqual(b.server_wall-a.server_wall,timedelta(hours=1,seconds=1))
        self.assertEqual(verify_observation(b)-verify_observation(a),1)

    def test_identical_ny_server_display_is_two_distinct_utc_instants(self):
        a=observation(at(2023,11,5,5,30),"new_york_plus_7")
        b=observation(at(2023,11,5,6,30),"new_york_plus_7")
        self.assertEqual(a.server_wall,b.server_wall)
        self.assertEqual((a.configured_offset_mins,b.configured_offset_mins),(180,120))
        self.assertEqual(verify_observation(b)-verify_observation(a),3600)
        with self.assertRaises(ValueError):
            verify_observation(replace(b,configured_offset_mins=180))
        self.assertEqual(DecisionGate().observe(replace(a,trusted_utc=None)),
                         "clock_unknown_or_contradictory")

    def test_identical_uk_server_display_is_two_distinct_utc_instants(self):
        a=observation(at(2023,10,29,0,30),"london_plus_2")
        b=observation(at(2023,10,29,1,30),"london_plus_2")
        self.assertEqual(a.server_wall,b.server_wall)
        gate=DecisionGate()
        self.assertEqual(gate.observe(a),"outside_window_no_backfill")
        self.assertEqual(gate.observe(b),"outside_window_no_backfill")
        self.assertEqual(gate.observe(a),"nonmonotonic_utc")

    def test_all_exact_dst_boundaries_2021_23(self):
        # UTC US transition instants: spring 07:00, fall 06:00.
        # UTC UK transition instants: spring and fall 01:00.
        for y,us_spring,uk_spring,uk_fall,us_fall in (
            (2021,14,28,31,7),(2022,13,27,30,6),(2023,12,26,29,5)):
            for rule,instant,before,after in (
                ("new_york_plus_7",at(y,3,us_spring,7),120,180),
                ("london_plus_2",at(y,3,uk_spring,1),120,180),
                ("london_plus_2",at(y,10,uk_fall,1),180,120),
                ("new_york_plus_7",at(y,11,us_fall,6),180,120)):
                left=observation(instant-timedelta(seconds=1),rule)
                right=observation(instant,rule)
                self.assertEqual((left.configured_offset_mins,right.configured_offset_mins),(before,after))
                self.assertEqual(verify_observation(right)-verify_observation(left),1)

    def test_wrong_fixed_offset_changes_native_window_without_anchor(self):
        actual=at(2023,3,20,14)
        ny=observation(actual,"new_york_plus_7")
        wrong=utc_from_server(wall_seconds(ny.server_wall),120)
        self.assertEqual(datetime.fromtimestamp(wrong,UTC).hour,15)
        self.assertFalse(within_entry_window(wrong))
        self.assertTrue(within_entry_window(verify_observation(ny)))
        with self.assertRaises(ValueError):
            verify_observation(replace(ny,configured_offset_mins=120))

    def test_session_exact_boundary(self):
        for instant,inside in ((at(2023,1,15,13,59,59),False),(at(2023,1,15,14),True),
                               (at(2023,1,15,14,59,59),True),(at(2023,1,15,15),False)):
            obs=observation(instant,"new_york_plus_7")
            self.assertEqual(within_entry_window(verify_observation(obs)),inside)

    def test_gap_no_backfill_and_next_utc_day(self):
        gate=DecisionGate()
        for h,m in ((13,59),(15,0),(18,0)):
            self.assertEqual(gate.observe(observation(at(2023,1,15,h,m),"new_york_plus_7")),
                             "outside_window_no_backfill")
        next_day=observation(at(2023,1,16,14,25),"new_york_plus_7")
        self.assertEqual(gate.observe(next_day),"eligible_first_verified_tick")
        self.assertEqual(gate.observe(next_day),"already_attempted_utc_day")
        self.assertEqual(gate.observe(observation(at(2023,1,16,14,59),"new_york_plus_7")),
                         "already_attempted_utc_day")

    def test_server_rollover_is_not_utc_rollover(self):
        instant=at(2023,7,15,22)
        obs=observation(instant,"new_york_plus_7")
        self.assertEqual(obs.server_wall.date().day,16)
        self.assertEqual(datetime.fromtimestamp(verify_observation(obs),UTC).date().day,15)

    def test_unknown_contradictory_and_invalid_offsets(self):
        instant=at(2023,3,20,14)
        obs=observation(instant,"new_york_plus_7")
        for configured in (None,9999,90,900,120):
            with self.assertRaises(ValueError):
                verify_observation(replace(obs,configured_offset_mins=configured))
        with self.assertRaises(ValueError):
            verify_observation(replace(obs,hypothetical_rule="london_plus_2"))
        with self.assertRaises(ValueError):
            verify_observation(replace(obs,trusted_utc=None))
        self.assertEqual(utc_from_server(wall_seconds(obs.server_wall),180),
                         int(instant.timestamp()))

    def test_same_second_duplicates_do_not_generate_second_daily_attempt(self):
        gate=DecisionGate()
        a=observation(at(2023,7,15,14),"london_plus_2")
        self.assertEqual(gate.observe(a),"eligible_first_verified_tick")
        self.assertEqual(gate.observe(a),"already_attempted_utc_day")


if __name__=="__main__":
    unittest.main()
