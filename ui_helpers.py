"""UI boundary: Vietnam wall-clock times, JSON and validation. No optimizer code."""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from uuid import uuid4
import hashlib
import json
import math
import os
import tempfile

VN = timezone(timedelta(hours=7))
WEEKDAYS = ['Thứ Hai','Thứ Ba','Thứ Tư','Thứ Năm','Thứ Sáu','Thứ Bảy','Chủ nhật']
COURSE_FIELDS = ['code','name','credits','attendance','middle','a_weight','m_weight','date_exam','exam_minutes','a','k','pass_score']
COLORS = ['#2563eb','#0f766e','#9333ea','#b45309','#be185d','#4f46e5','#047857','#9a3412','#0369a1','#6d28d9']
BUSY_COLOR = '#64748b'
EXAM_COLOR = '#b91c1c'


def now_vn():
    return datetime.now(VN).replace(tzinfo=None)


def wall_datetime(value):
    """Input datetimes are local VN; offset-aware imports are converted to VN."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace('Z','+00:00'))
        except ValueError:
            dt = datetime.strptime(value, '%d/%m/%Y %H:%M')
    else:
        raise ValueError('Ngày giờ không hợp lệ')
    return dt.astimezone(VN).replace(tzinfo=None) if dt.tzinfo else dt


def minute_datetime(value):
    dt = wall_datetime(value)
    if dt.second or dt.microsecond:
        raise ValueError('Đầu vào phải có độ chính xác đến phút (không nhập giây).')
    return dt


def iso_min(dt):
    return dt.isoformat(timespec='minutes')


def backend_datetime(dt):
    return dt.strftime('%d/%m/%Y %H:%M')


def clock(value):
    return datetime.strptime(str(value), '%H:%M').time()


def number(value, label, lo=None, hi=None, integer=False):
    if isinstance(value, bool):
        raise ValueError(f'{label}: phải là số.')
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{label}: phải là số.') from None
    if not math.isfinite(v) or (lo is not None and v < lo) or (hi is not None and v > hi):
        raise ValueError(f'{label}: ngoài miền giá trị hợp lệ.')
    if integer and not v.is_integer():
        raise ValueError(f'{label}: phải là số nguyên.')
    return int(v) if integer else v


def text_value(v, label):
    if not isinstance(v,str) or not v.strip():
        raise ValueError(f'{label}: không được bỏ trống.')
    return v.strip()


def new_busy(kind, start, end, title='Lịch bận'):
    """Start/end are naive VN datetimes. Weekly spans strictly less than 24h."""
    start, end = minute_datetime(start), minute_datetime(end)
    if end <= start:
        raise ValueError('Giờ kết thúc phải sau giờ bắt đầu.')
    entry = {'id':uuid4().hex, 'kind':kind, 'title':text_value(title,'Tên lịch bận')}
    if kind == 'weekly':
        if end-start >= timedelta(days=1):
            raise ValueError('Lịch lặp phải ngắn hơn 24 giờ; chia lịch dài thành nhiều khoảng.')
        entry.update(day=start.weekday(), start=start.strftime('%H:%M'), end=end.strftime('%H:%M'))
    elif kind == 'fixed':
        entry.update(start=iso_min(start), end=iso_min(end))
    else:
        raise ValueError('Loại lịch bận không hợp lệ.')
    return entry


def validate_inputs(raw):
    """Canonical JSON input; no Gurobi import. Reject invalid or incomplete rows."""
    if not isinstance(raw, dict):
        raise ValueError('JSON đầu vào phải là object.')
    start = minute_datetime(raw.get('start_date'))
    rows = raw.get('courses')
    if not isinstance(rows, list) or not rows:
        raise ValueError('Cần ít nhất một học phần.')
    courses, seen, exam_windows = [], set(), []
    for n, r in enumerate(rows,1):
        if not isinstance(r,dict):
            raise ValueError(f'Dòng {n}: dữ liệu không hợp lệ.')
        try:
            c = {k:r.get(k) for k in COURSE_FIELDS}
            c['code'] = text_value(c['code'],'Mã học phần')
            c['name'] = text_value(c['name'],'Tên học phần')
            if c['code'] in seen:
                raise ValueError('Mã học phần bị trùng.')
            seen.add(c['code'])
            c['credits'] = number(c['credits'],'Tín chỉ',1,integer=True)
            for k in ['attendance','middle','pass_score']:
                c[k] = number(c[k],k,0,10)
            for k in ['a_weight','m_weight','a']:
                c[k] = number(c[k],k,0,1)
            if c['a_weight']+c['m_weight'] > 1:
                raise ValueError('Tổng trọng số chuyên cần và giữa kỳ vượt 100%.')
            if c['a'] >= 1:
                raise ValueError('a phải nhỏ hơn 1.')
            c['k'] = number(c['k'],'k',0)
            if c['k'] <= 0:
                raise ValueError('k phải lớn hơn 0.')
            c['exam_minutes'] = number(c['exam_minutes'],'Thời lượng thi (phút)',1,1440,integer=True)
            exam = minute_datetime(c['date_exam'])
            if exam <= start:
                raise ValueError('Ngày giờ thi phải sau thời điểm bắt đầu ôn.')
            if exam-start > timedelta(days=366):
                raise ValueError('Phiên bản UI hỗ trợ kế hoạch tối đa 366 ngày.')
            c['date_exam'] = iso_min(exam)
            exam_windows.append((exam,exam+timedelta(minutes=c['exam_minutes']),c['code']))
            courses.append(c)
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f'Học phần dòng {n}: {exc}') from exc
    exam_windows.sort()
    for prev, curr in zip(exam_windows,exam_windows[1:]):
        if curr[0] < prev[1]:
            raise ValueError(f'Lịch thi trùng nhau: {prev[2]} và {curr[2]}.')
    busy = []
    seen_ids=set()
    entries=raw.get('busy',[])
    if not isinstance(entries,list):
        raise ValueError('Danh sách lịch bận không hợp lệ.')
    for r in entries:
        if not isinstance(r,dict):
            raise ValueError('Lịch bận không hợp lệ.')
        kind=r.get('kind'); title=text_value(r.get('title'),'Tên lịch bận')
        rid=text_value(r.get('id'),'ID lịch bận')
        if rid in seen_ids:
            raise ValueError('ID lịch bận bị trùng.')
        seen_ids.add(rid)
        if kind=='weekly':
            d=number(r.get('day'),'Thứ',0,6,True)
            s,e=clock(r.get('start')),clock(r.get('end'))
            if s==e:
                raise ValueError('Lịch lặp không được có giờ đầu và cuối giống nhau.')
            busy.append(dict(id=rid,kind=kind,title=title,day=d,start=s.strftime('%H:%M'),end=e.strftime('%H:%M')))
        elif kind=='fixed':
            s,e=minute_datetime(r.get('start')),minute_datetime(r.get('end'))
            if e<=s:
                raise ValueError('Lịch bận riêng: kết thúc phải sau bắt đầu.')
            busy.append(dict(id=rid,kind=kind,title=title,start=iso_min(s),end=iso_min(e)))
        else:
            raise ValueError('Loại lịch bận không hợp lệ.')
    return {'start_date':iso_min(start),'courses':courses,'busy':busy}


def planner_args(raw, create_course):
    data=validate_inputs(raw)
    courses=[]
    for row in data['courses']:
        args={k:v for k,v in row.items() if k!='exam_minutes'}
        args['date_exam']=backend_datetime(wall_datetime(args['date_exam']))
        courses.append(create_course(**args))
    weekly={d:[] for d in range(7)}
    fixed=[]
    for event in data['busy']:
        if event['kind']=='weekly':
            weekly[event['day']].append((event['start'],event['end']))
        else:
            fixed.append(tuple(backend_datetime(wall_datetime(event[k])) for k in ['start','end']))
    for row in data['courses']:
        s=wall_datetime(row['date_exam']); e=s+timedelta(minutes=row['exam_minutes'])
        fixed.append((backend_datetime(s),backend_datetime(e)))
    return dict(courses=courses,start_date=backend_datetime(wall_datetime(data['start_date'])),weekly_busy=weekly,fixed_busy=fixed)


def run_planner(raw, run_sensitivity=False, *, create_course=None, planner=None):
    """Lazy imports permit editing data before Gurobi is installed. Never replace the solver."""
    if create_course is None:
        from optimizer_gpa import create_course
    if planner is None:
        from planner import create_study_plan as planner
    args=planner_args(raw,create_course)
    # Existing sensitivity module scales each H up to 140% and rejects budgets
    # larger than the physical period. Give a useful error before solving.
    if run_sensitivity:
        from optimizer_gpa import create_periods
        from time_budget import calculate_available_hours
        periods=create_periods(args['courses'],args['start_date'])
        h=calculate_available_hours(periods,args['weekly_busy'],args['fixed_busy'])['available_hours']
        if any(1.4*v > (p['end']-p['start']).total_seconds()/3600+1e-9 for p,v in zip(periods,h)):
            raise ValueError('Không thể chạy phân tích độ nhạy 140%: vượt thời lượng vật lý của một giai đoạn. Tắt tùy chọn này để vẫn tối ưu lịch.')
    return planner(**args,run_baseline=True,run_sensitivity=run_sensitivity)


def jsonable(obj):
    if isinstance(obj,(datetime,date,time)):
        return obj.isoformat()
    if isinstance(obj,dict):
        return {str(k):jsonable(v) for k,v in obj.items()}
    if isinstance(obj,(tuple,list)):
        return [jsonable(v) for v in obj]
    if obj is None or isinstance(obj,(str,bool,int,float)):
        return obj
    if hasattr(obj,'item'):
        return jsonable(obj.item())
    raise TypeError(f'Không thể lưu kiểu {type(obj).__name__}')


def dumps(obj):
    return json.dumps(jsonable(obj),ensure_ascii=False,indent=2,allow_nan=False)


def fingerprint(data):
    canonical=json.dumps(validate_inputs(data),ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def bundle(data,plan=None,plan_hash=None):
    canonical=validate_inputs(data)
    result={'schema_version':1,'timezone':'Asia/Ho_Chi_Minh','inputs':canonical}
    if plan is not None and plan.get('success') and plan_hash==fingerprint(canonical):
        result['plan']=jsonable(plan)
        result['plan_input_hash']=plan_hash
    return result


def load_bundle(payload):
    if isinstance(payload,(bytes,str)):
        payload=json.loads(payload)
    if not isinstance(payload,dict) or payload.get('schema_version')!=1 or payload.get('timezone')!='Asia/Ho_Chi_Minh':
        raise ValueError('Không đúng schema GPA Study Planner v1 / múi giờ Việt Nam.')
    data=validate_inputs(payload.get('inputs'))
    archive=None
    if isinstance(payload.get('plan'),dict) and payload['plan'].get('success') is True and payload.get('plan_input_hash')==fingerprint(data):
        archive=payload['plan']
    return data,archive


def save_local(path,payload):
    """Atomic local write; caller explicitly chooses to save."""
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
            tmp=Path(f.name); f.write(dumps(payload)); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp and tmp.exists(): tmp.unlink()


def calendar_wall(value):
    """FullCalendar configured UTC as a floating wall-clock coordinate system.
    Its returned Z values intentionally represent Vietnam clock readings, not instants.
    """
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is not None:
        dt=dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def calendar_event(id,title,s,e,color,**props):
    return dict(id=id,title=title,start=s.isoformat(),end=e.isoformat(),backgroundColor=color,borderColor=color,textColor='#ffffff',extendedProps=props)


def busy_calendar_events(data,first,last,include_exams=True):
    """Expand recurrence for displayed window; preserve overnight events."""
    events=[]
    for item in data.get('busy',[]):
        ranges=[]
        if item['kind']=='weekly':
            day=first.date()-timedelta(days=1)
            while day<=last.date():
                if day.weekday()==item['day']:
                    s=datetime.combine(day,clock(item['start'])); e=datetime.combine(day,clock(item['end']))
                    if e<=s: e+=timedelta(days=1)
                    ranges.append((s,e))
                day+=timedelta(days=1)
        else:
            ranges=[(wall_datetime(item['start']),wall_datetime(item['end']))]
        for s,e in ranges:
            if s<last and e>first:
                events.append(calendar_event('busy:'+item['id']+':'+s.isoformat(),item['title'],s,e,BUSY_COLOR,busy_id=item['id'],kind='busy'))
    if include_exams:
        for r in data.get('courses',[]):
            s=wall_datetime(r['date_exam']); e=s+timedelta(minutes=r['exam_minutes'])
            if s<last and e>first:
                events.append(calendar_event('exam:'+r['code'],'THI · '+r['name'],s,e,EXAM_COLOR,kind='exam'))
    return events


def study_calendar_events(plan,first,last,colors):
    events=[]
    for n,sess in enumerate(plan['schedule']):
        s,e=wall_datetime(sess['start']),wall_datetime(sess['end'])
        if s<last and e>first:
            events.append(calendar_event('study:'+str(n),sess['name'],s,e,colors.get(sess['code'],'#2563eb'),kind='study',code=sess['code']))
    return events


def default_inputs():
    start=now_vn().replace(hour=8,minute=0,second=0,microsecond=0)
    return {'start_date':iso_min(start),'courses':[], 'busy':[]}


def example_inputs():
    """Public, fictional sample; no user's personal grades in source code."""
    raw=default_inputs(); start=wall_datetime(raw['start_date'])
    for n in range(3):
        raw['courses'].append(dict(code=f'DEMO{n+1}',name=f'Học phần mẫu {n+1}',credits=3,attendance=9,middle=8,a_weight=.2,m_weight=.2,date_exam=iso_min(start+timedelta(days=7+3*n,hours=5)),exam_minutes=120,a=.5,k=.03,pass_score=4))
    for day in range(7):
        for n,(s,e) in enumerate([('11:00','19:00'),('21:00','08:00')]):
            raw['busy'].append(dict(id=f'demo-{day}-{n}',kind='weekly',title='Lịch bận mẫu',day=day,start=s,end=e))
    return raw
