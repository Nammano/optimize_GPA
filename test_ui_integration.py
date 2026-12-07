"""Run manually against your actual backend and private data. Not a mock."""
import argparse
import math
from pathlib import Path
from ui_helpers import load_bundle, run_planner, bundle, fingerprint, dumps, wall_datetime


def main():
    p=argparse.ArgumentParser()
    p.add_argument('inputs',help='Private JSON exported from app')
    p.add_argument('--expected-gpa',type=float)
    p.add_argument('--expected-hours',type=float)
    p.add_argument('--sensitivity',action='store_true')
    args=p.parse_args()
    data,_=load_bundle(Path(args.inputs).read_bytes())
    plan=run_planner(data,args.sensitivity)
    assert plan['success'],plan
    assert plan['is_optimal'],'Gurobi chưa chứng nhận tối ưu'
    assert plan['solution_valid'] and plan['schedule_valid']
    if args.expected_gpa is not None:
        assert math.isclose(plan['semester_gpa'],args.expected_gpa,abs_tol=1e-4),plan['semester_gpa']
    if args.expected_hours is not None:
        assert math.isclose(plan['total_available_hours'],args.expected_hours,abs_tol=1e-4),plan['total_available_hours']
    for r in plan['schedule']:
        t=r['period']; s=wall_datetime(r['start']); e=wall_datetime(r['end'])
        assert s<e
        assert any(wall_datetime(a)<=s and e<=wall_datetime(b) for a,b in plan['free_intervals'][t]),r
        exam=next(c['date_exam'] for c in data['courses'] if c['code']==r['code'])
        assert e<=wall_datetime(exam),r
    restored,archive=load_bundle(dumps(bundle(data,plan,fingerprint(data))))
    assert restored==data and archive is not None
    print(f"Integration PASSED | GPA: {plan['semester_gpa']:.4f} | Available hours: {plan['total_available_hours']:.2f}")

if __name__=='__main__': main()
