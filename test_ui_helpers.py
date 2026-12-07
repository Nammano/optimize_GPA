"""Standard-library unit tests; do not execute or simulate the solver."""
import copy
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

from ui_helpers import (example_inputs, validate_inputs, planner_args, run_planner,
                        new_busy, calendar_wall, wall_datetime, fingerprint,
                        bundle, load_bundle, save_local, busy_calendar_events,
                        study_calendar_events, dumps)


class UIHelperTests(unittest.TestCase):
    def setUp(self):
        self.data=example_inputs()

    def test_adapter(self):
        # Mock the calls, not their optimization logic.
        create=Mock(side_effect=lambda **kwargs: kwargs)
        planner=Mock(return_value={'success':False,'status':3})
        result=run_planner(self.data,create_course=create,planner=planner)
        self.assertEqual(result['status'],3)
        self.assertEqual(create.call_count,3)
        args=planner.call_args.kwargs
        self.assertEqual(set(args),{'courses','start_date','weekly_busy','fixed_busy','run_baseline','run_sensitivity'})
        self.assertTrue(args['run_baseline']); self.assertFalse(args['run_sensitivity'])
        self.assertEqual(args['weekly_busy'][0],[('11:00','19:00'),('21:00','08:00')])
        self.assertEqual(len(args['fixed_busy']),3)
        self.assertNotIn('exam_minutes',args['courses'][0])
        self.assertEqual(datetime.strptime(args['fixed_busy'][0][1],'%d/%m/%Y %H:%M')-datetime.strptime(args['fixed_busy'][0][0],'%d/%m/%Y %H:%M'),timedelta(hours=2))

    def test_timezones(self):
        self.assertEqual(wall_datetime('2026-12-07T01:00:00Z'),datetime(2026,12,7,8))
        self.assertEqual(calendar_wall('2026-12-07T08:00:00Z'),datetime(2026,12,7,8))

    def test_weekly_overnight(self):
        r=new_busy('weekly',datetime(2026,12,7,21),datetime(2026,12,8,8),'Ngủ')
        self.assertEqual((r['day'],r['start'],r['end']),(0,'21:00','08:00'))
        result=busy_calendar_events({'busy':[r]},datetime(2026,12,8),datetime(2026,12,9))
        self.assertEqual(len(result),1); self.assertEqual(result[0]['start'],'2026-12-07T21:00:00')
        self.assertEqual(result[0]['end'],'2026-12-08T08:00:00')

    def test_fixed_multiday(self):
        r=new_busy('fixed',datetime(2026,12,7,21),datetime(2026,12,9,8),'Đi xa')
        self.data['busy'].append(r)
        args=planner_args(self.data,lambda **kw:kw)
        self.assertIn(('07/12/2026 21:00','09/12/2026 08:00'),args['fixed_busy'])

    def test_reject_invalid(self):
        for key,v in [('credits',0),('credits',2.5),('a',1),('k',0),('middle',11),('a_weight',.9),('attendance',float('nan')),('exam_minutes',0),('date_exam','2000-01-01 08:00')]:
            with self.subTest(key=key,v=v):
                data=copy.deepcopy(self.data); data['courses'][0][key]=v
                with self.assertRaises(ValueError): validate_inputs(data)
        with self.assertRaises(ValueError):
            new_busy('weekly',datetime(2026,12,7),datetime(2026,12,8))

    def test_duplicates_and_conflicts(self):
        data=copy.deepcopy(self.data); data['courses'][1]['code']=data['courses'][0]['code']
        with self.assertRaises(ValueError): validate_inputs(data)
        data=copy.deepcopy(self.data); data['courses'][1]['date_exam']=data['courses'][0]['date_exam']
        with self.assertRaises(ValueError): validate_inputs(data)

    def test_fingerprint_and_roundtrip(self):
        data=validate_inputs(self.data); h=fingerprint(data)
        plan={'success':True,'schedule':[{'start':datetime(2026,12,7,8,0,12,345678),'hours':.1}]}
        payload=bundle(data,plan,h)
        restored,archive=load_bundle(dumps(payload))
        self.assertEqual(data,restored)
        self.assertEqual(archive['schedule'][0]['start'],'2026-12-07T08:00:12.345678')
        data['courses'][0]['middle']=7
        self.assertNotEqual(h,fingerprint(data)); self.assertNotIn('plan',bundle(data,plan,h))
        payload['inputs']=data
        self.assertIsNone(load_bundle(payload)[1])

    def test_local_save(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'private'/'saved.json'; save_local(p,bundle(self.data))
            self.assertEqual(load_bundle(p.read_bytes())[0],validate_inputs(self.data))

    def test_study_exact_seconds(self):
        plan={'schedule':[{'start':'2026-12-07T08:00:12.345678','end':'2026-12-07T08:01:00.123456','code':'C','name':'Example'}]}
        events=study_calendar_events(plan,datetime(2026,12,7),datetime(2026,12,8),{'C':'#123456'})
        self.assertEqual(events[0]['start'],'2026-12-07T08:00:12.345678')
        self.assertEqual(events[0]['end'],'2026-12-07T08:01:00.123456')

if __name__=='__main__': unittest.main(verbosity=2)
