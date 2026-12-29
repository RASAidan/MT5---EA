from datetime import datetime, timedelta, timezone
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from research.synthetic_smoke.fixture import (
    SPECS,SCHEMA,meta,plan,row_at,expected_rows,validate_bar,validate_rows,validate,generate,
    template_text,_write_templates)

BTC="BTC_SYNTH_QA_ONLY"
GOLD="XAU_SYNTH_QA_ONLY"


class FixtureValidationTests(unittest.TestCase):
    def setUp(self):
        self.start=datetime(2022,1,1,tzinfo=timezone.utc)
        self.spec=SPECS[BTC]
        self.rows=[row_at(self.start+timedelta(minutes=i),i,self.spec) for i in range(3)]

    def test_exact_allowlist_and_previous_year_range(self):
        for symbol in (BTC,GOLD):
            for year in (2022,2023):
                m=meta(symbol,year)
                self.assertEqual(m["range"]["start_inclusive"],f"{year-1}-01-01T00:00:00Z")
                self.assertEqual(m["range"]["end_exclusive"],f"{year}-01-04T00:00:00Z")
                self.assertEqual(m["expected_rows"],529860)
                self.assertTrue(m["synthetic_only"])
        for symbol,year in (("BTCUSD",2022),("GOLD",2022),("XAUUSD",2023),
                            (BTC,2024),(GOLD,2021),(["invalid"],2022)):
            with self.assertRaises(ValueError):
                plan(symbol,year)

    def test_ohlc_tick_and_volume_valid(self):
        self.assertEqual(validate_rows(self.rows,self.rows,10),3)
        gold=row_at(self.start,0,SPECS[GOLD])
        self.assertEqual(validate_bar(gold,3),self.start)
        self.assertEqual(tuple(next(expected_rows(BTC,2022)))[0],"2021.01.01")

    def test_price_order_and_tick_precision(self):
        for index,value in ((2,"0.00"),(3,"0.01"),(4,"999999.00"),(5,"1.001"),(8,"0"),(6,"0"),(7,"1")):
            row=list(self.rows[0])
            row[index]=value
            with self.assertRaises(ValueError):
                validate_bar(row,10)

    def test_invalid_timestamp_and_schema(self):
        for index,value in ((0,"2022.02.30"),(1,"24:00"),(0,"2022.1.1"),(1,"14:00:30")):
            row=list(self.rows[0])
            row[index]=value
            with self.assertRaises(ValueError):
                validate_bar(row,10)
        with self.assertRaises(ValueError):
            validate_bar(self.rows[0][:-1],10)

    def test_unreported_gap_duplicate_and_truncation(self):
        for rows in ([self.rows[0],self.rows[2]],
                     [self.rows[0],self.rows[0],self.rows[2]],
                     self.rows[:2],self.rows+[self.rows[2]]):
            with self.assertRaises(ValueError):
                validate_rows(rows,self.rows,10)

    def test_declared_gap_and_no_backfill(self):
        before=row_at(self.start,0,self.spec)
        after=row_at(self.start+timedelta(minutes=61),61,self.spec)
        self.assertEqual(validate_rows([before,after],[before,after],10),2)
        gapfill=row_at(self.start+timedelta(minutes=1),1,self.spec)
        with self.assertRaises(ValueError):
            validate_rows([before,gapfill,after],[before,after],10)
        m=meta(BTC,2022)
        self.assertEqual(m["planned_gaps"][0]["start_inclusive"],"2022-01-02T14:00:00Z")
        self.assertIn("no backfill",m["planned_gaps"][0]["reason"])

    def test_tampered_manifest_or_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            m=meta(BTC,2022)
            m["sha256"]="0"*64
            (root/"manifest.json").write_text(json.dumps(m))
            (root/m["csv_name"]).write_text("not synthetic")
            with self.assertRaisesRegex(ValueError,"checksum"):
                validate(root)
            m["symbol"]="BTCUSD"
            (root/"manifest.json").write_text(json.dumps(m))
            with self.assertRaises(ValueError):
                validate(root)

    def test_rehashed_short_or_modified_fixture_still_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            m=meta(BTC,2022)
            path=root/m["csv_name"]
            with path.open("w",newline="",encoding="ascii") as f:
                w=csv.writer(f,lineterminator="\n")
                w.writerow(SCHEMA)
                w.writerow(next(expected_rows(BTC,2022)))
            m["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
            (root/"manifest.json").write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,"truncated"):
                validate(root)
            self.assertFalse((root/"tester.ini.template").exists())

    def test_existing_output_and_real_name_refused_before_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(FileExistsError):
                generate(root,BTC,2022)
            with self.assertRaises(ValueError):
                generate(root/"bad","XAUUSD",2022)
            self.assertFalse((root/"bad").exists())

    def test_template_offline_settings(self):
        # Formatting is pure; file write requires full validation.
        t=template_text(meta(BTC,2022))
        for field in ("AllowLiveTrading=0","AllowDllImport=0","Symbol="+BTC,
                      "Model=0","Optimization=0","UseLocal=1","UseRemote=0","UseCloud=0",
                      "Expert=__REVIEWED_TESTER_ONLY_EX5__","FromDate=2022.01.01",
                      "ToDate=2022.01.04"):
            self.assertIn(field,t)
        self.assertNotIn("Login=",t)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(ValueError):
                _write_templates(root)
            self.assertFalse((root/"tester.ini.template").exists())

if __name__=="__main__":
    unittest.main()
