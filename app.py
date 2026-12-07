"""Vietnamese Streamlit UI. Keep the existing seven backend modules untouched."""
import json
from datetime import datetime, time, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px
from streamlit_calendar import calendar

from ui_helpers import (
    COURSE_FIELDS, WEEKDAYS, COLORS, BUSY_COLOR, EXAM_COLOR, default_inputs,
    example_inputs, wall_datetime, calendar_wall, new_busy, validate_inputs,
    fingerprint, bundle, load_bundle, dumps, save_local, run_planner,
    busy_calendar_events, study_calendar_events, minute_datetime, now_vn,
)

st.set_page_config(page_title='GPA Study Planner', page_icon='📚', layout='wide')
ROOT = Path(__file__).resolve().parent
PRIVATE_FILE = ROOT / '.gpa_private' / 'saved_plan.json'

st.markdown('''<style>
.block-container {max-width: 1440px; padding-top: 2.2rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.22); border-radius:14px; padding:16px;}
[data-testid="stMetricValue"] {font-size: 1.8rem; font-weight: 650;}
[data-testid="stTabs"] button {font-weight: 600;}
.hero {border:1px solid rgba(128,128,128,.24); border-radius:18px; padding:24px; margin-bottom:18px;
background:linear-gradient(115deg,rgba(37,99,235,.09),rgba(15,118,110,.05));}
.hero h1 {font-size:2rem; margin:0 0 6px; padding:0;}
.hero p {margin:0; opacity:.85;}
@media(max-width:700px){.block-container{padding-top:1.2rem}.hero{padding:16px}.hero h1{font-size:1.6rem}}
</style>''', unsafe_allow_html=True)

CAL_CSS = '''
.fc {font-size: .88rem;}
.fc .fc-toolbar-title {font-size: 1.1rem; font-weight: 650;}
.fc .fc-timegrid-event {border-radius: 5px; padding: 1px 3px;}
.fc .fc-event-title {font-weight: 600;}
.fc .fc-timegrid-slot {height: 1.65em;}
.fc .fc-col-header-cell-cushion {padding: 7px 3px;}
'''


def install_draft(data, archive=None):
    st.session_state.epoch = st.session_state.get('epoch',0)+1
    st.session_state.busy_rev = 0
    st.session_state.initial_courses = data['courses']
    st.session_state.start_initial = data['start_date']
    st.session_state.busy = data['busy']
    st.session_state.plan = None
    st.session_state.plan_hash = None
    st.session_state.archive = archive
    st.session_state.archive_inputs = data if archive is not None else None


if 'epoch' not in st.session_state:
    install_draft(default_inputs())
E = st.session_state.epoch


def mutate_busy(entries):
    st.session_state.busy = entries
    st.session_state.busy_rev += 1
    st.rerun()


def add_busy(entry):
    signature=lambda x:{k:v for k,v in x.items() if k!='id'}
    if any(signature(x)==signature(entry) for x in st.session_state.busy):
        st.warning('Khoảng bận này đã tồn tại.')
    else:
        mutate_busy(st.session_state.busy+[entry])


def table_frame(rows):
    df=pd.DataFrame(rows,columns=COURSE_FIELDS)
    for col in ['code','name','date_exam']:
        df[col]=df[col].astype('string')
    for col in set(COURSE_FIELDS)-{'code','name','date_exam'}:
        df[col]=pd.to_numeric(df[col],errors='coerce').astype('float64')
    return df


def records(df):
    return df.astype(object).where(pd.notna(df),None).to_dict('records')


def cal_options(anchor, view='timeGridWeek', editable=False):
    return dict(initialView=view, initialDate=anchor.isoformat(), firstDay=1,
                timeZone='UTC', locale='vi', allDaySlot=False, nowIndicator=False,
                slotMinTime='00:00:00', slotMaxTime='24:00:00', slotDuration='00:30:00',
                snapDuration='00:15:00', scrollTime='07:00:00', slotLabelFormat={'hour':'2-digit','minute':'2-digit','hour12':False},
                eventTimeFormat={'hour':'2-digit','minute':'2-digit','hour12':False},
                displayEventEnd=True, height=720, selectable=editable, selectMirror=editable,
                editable=False, eventOverlap=True, selectOverlap=True,
                headerToolbar={'left':'','center':'title','right':''})


def window(anchor, view='timeGridWeek'):
    d=anchor-timedelta(days=anchor.weekday()) if view=='timeGridWeek' else anchor
    first=datetime.combine(d,time.min)
    return first,first+timedelta(days=7 if view=='timeGridWeek' else 1)


def safe_display_courses(rows):
    """Calendar still works while a partially completed course row is being edited."""
    valid=[]
    for r in rows:
        try:
            dt=minute_datetime(r['date_exam']); mins=float(r['exam_minutes'])
            if not mins.is_integer() or not 1<=mins<=1440 or not r['name'] or not r['code']:
                continue
            valid.append(dict(code=str(r['code']),name=str(r['name']),date_exam=dt.isoformat(),exam_minutes=int(mins)))
        except (ValueError,TypeError,OverflowError):
            continue
    return valid


def event_label(item):
    if item['kind']=='weekly':
        overnight=' (+1 ngày)' if item['end']<item['start'] else ''
        return f"{WEEKDAYS[item['day']]} · {item['start']}–{item['end']}{overnight} · {item['title']}"
    return f"{item['start'].replace('T',' ')} → {item['end'].replace('T',' ')} · {item['title']}"


with st.sidebar:
    st.title('Study Planner')
    st.caption('Múi giờ Việt Nam · UTC+7')
    st.markdown('**Dữ liệu cá nhân**')
    st.caption('Chỉ dùng trên máy cá nhân hoặc máy chủ riêng có kiểm soát truy cập. Không đưa JSON cá nhân lên GitHub.')
    uploaded=st.file_uploader('Nhập JSON đầu vào / kế hoạch',type=['json'],key=f'upload-{E}')
    if st.button('Nạp file JSON',disabled=uploaded is None,key=f'import-{E}'):
        try:
            if uploaded.size>20_000_000: raise ValueError('File lớn hơn 20 MB.')
            data,archive=load_bundle(uploaded.getvalue())
            install_draft(data,archive)
            st.rerun()
        except (ValueError,TypeError,KeyError,OverflowError) as exc:
            st.error(f'Không thể nhập: {exc}')
    if st.button('Nạp bản lưu trên máy',disabled=not PRIVATE_FILE.exists()):
        try:
            data,archive=load_bundle(PRIVATE_FILE.read_bytes())
            install_draft(data,archive)
            st.rerun()
        except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
            st.error(f'Không thể nạp: {exc}')
    st.divider()
    if st.button('Dùng dữ liệu mẫu (giả lập)'):
        install_draft(example_inputs()); st.rerun()
    if st.button('Tạo kế hoạch trống'):
        install_draft(default_inputs()); st.rerun()
    st.caption('Hai nút trên thay thế bản nháp đang mở. Hãy xuất JSON trước nếu cần giữ dữ liệu.')

st.markdown('''<div class="hero"><h1>GPA Study Planner</h1><p>Quản lý học phần, đánh dấu lịch bận và tối ưu quỹ thời gian ôn thi bằng Gurobi.</p></div>''',unsafe_allow_html=True)
st.caption('Điểm đầu ra là dự báo từ mô hình giả định; không phải điểm thi thực tế. Các tham số a, k cần hiệu chỉnh bằng dữ liệu học tập.')

course_tab,busy_tab,result_tab,archive_tab=st.tabs(['01 · Học phần','02 · Lịch bận','03 · Tối ưu & lịch học','04 · Bản lưu'])
with course_tab:
    st.subheader('Thông tin học phần')
    st.caption('Nhập ngày giờ theo YYYY-MM-DD HH:MM hoặc DD/MM/YYYY HH:MM. Bảng dùng trọng số dạng số thập phân: 0.2 = 20%.')
    start_value=st.text_input('Bắt đầu ôn tập (giờ Việt Nam)',value=st.session_state.start_initial,key=f'start-{E}')
    cc=st.column_config
    config={
        'code':cc.TextColumn('Mã HP',required=True), 'name':cc.TextColumn('Tên học phần',required=True,width='large'),
        'credits':cc.NumberColumn('Tín chỉ',min_value=1,step=1,format='%d',required=True),
        'attendance':cc.NumberColumn('Chuyên cần',min_value=0,max_value=10,step=.1,required=True),
        'middle':cc.NumberColumn('Giữa kỳ',min_value=0,max_value=10,step=.1,required=True),
        'a_weight':cc.NumberColumn('TL chuyên cần',min_value=0,max_value=1,step=.05,format='%.2f',required=True,default=.2),
        'm_weight':cc.NumberColumn('TL giữa kỳ',min_value=0,max_value=1,step=.05,format='%.2f',required=True,default=.2),
        'date_exam':cc.TextColumn('Ngày giờ thi',required=True,width='medium',help='Ví dụ 2026-12-22 15:30'),
        'exam_minutes':cc.NumberColumn('Thi (phút)',min_value=1,max_value=1440,step=1,format='%d',required=True,default=120),
        'a':cc.NumberColumn('a',min_value=0,max_value=.999999,step=.05,format='%.3f',required=True,default=.5),
        'k':cc.NumberColumn('k (1/giờ)',min_value=.000001,step=.01,format='%.4f',required=True,default=.03),
        'pass_score':cc.NumberColumn('Điểm qua môn',min_value=0,max_value=10,step=.1,required=True,default=4.),
    }
    edited=st.data_editor(table_frame(st.session_state.initial_courses),key=f'courses-{E}',num_rows='dynamic',hide_index=True,column_config=config,use_container_width=True)
    rows=records(edited)
    st.caption('Dùng nút + của bảng để thêm hàng; chọn hàng và nhấn Delete để xóa. Cuối kỳ = 1 − TL chuyên cần − TL giữa kỳ.')
    weights=[]
    for r in rows:
        try:
            weights.append({'Học phần':r['name'],'Chuyên cần':f"{r['a_weight']:.0%}",'Giữa kỳ':f"{r['m_weight']:.0%}",'Cuối kỳ':f"{1-r['a_weight']-r['m_weight']:.0%}"})
        except (TypeError,ValueError): pass
    if weights:
        with st.expander('Kiểm tra trọng số điểm cuối kỳ'):
            st.dataframe(pd.DataFrame(weights),hide_index=True,use_container_width=True)
    st.info('Thời lượng thi được tự động thêm vào lịch bận. Hãy nhập thời lượng thật, bao gồm khoảng đệm cần thiết bằng lịch bận riêng.')

try:
    anchor_default=minute_datetime(start_value).date()
except (ValueError,TypeError):
    anchor_default=now_vn().date()

with busy_tab:
    st.subheader('Lịch bận cố định')
    st.caption('Kéo chuột qua các ô để thêm thời gian BẬN. Khoảng trống là giờ khả dụng. Các ô 15 phút chỉ phục vụ thao tác UI; mô hình Gurobi vẫn liên tục.')
    a,b,c=st.columns([1,1.3,1.6])
    anchor=a.date_input('Tuần chứa ngày',value=anchor_default,key=f'busy-anchor-{E}',format='DD/MM/YYYY')
    mode=b.radio('Khi kéo chuột', ['weekly','fixed'],format_func=lambda x:'Lặp hằng tuần' if x=='weekly' else 'Chỉ ngày được chọn',horizontal=True,key=f'busy-mode-{E}')
    title=c.text_input('Tên khoảng bận',value='Lịch bận',key=f'busy-title-{E}')
    first,last=window(anchor)
    view_data={'busy':st.session_state.busy,'courses':safe_display_courses(rows)}
    events=busy_calendar_events(view_data,first,last)
    st.caption('Xám: bận · Đỏ: dự thi. Lịch lặp có hiệu lực trong toàn bộ giai đoạn ôn. Lịch qua nửa đêm có thể nhập chính xác trong mục bên dưới.')
    cal_key=f"busy-cal-{E}-{st.session_state.busy_rev}-{anchor.isoformat()}-{mode}"
    response=calendar(events=events,options=cal_options(anchor,editable=True),custom_css=CAL_CSS,key=cal_key,callbacks=['select','eventClick']) or {}
    if response.get('callback')=='select':
        pick=response.get('select',{})
        sig=json.dumps(pick,sort_keys=True,default=str)
        if st.session_state.get('last_select')!=(cal_key,sig):
            st.session_state.last_select=(cal_key,sig)
            try:
                if pick.get('allDay'): raise ValueError('Hãy chọn một khung giờ, không chọn cả ngày.')
                s=calendar_wall(pick['start']); e=calendar_wall(pick['end'])
                add_busy(new_busy(mode,s,e,title))
            except (ValueError,KeyError,TypeError) as exc:
                st.error(f'Không thêm được: {exc}')
    if response.get('callback')=='eventClick':
        event=response.get('eventClick',{}).get('event',{})
        rid=(event.get('extendedProps') or {}).get('busy_id')
        if rid is None and str(event.get('id','')).startswith('busy:'):
            rid=str(event['id']).split(':',2)[1]
        item=next((x for x in st.session_state.busy if x['id']==rid),None)
        if item:
            st.write('Đang chọn: '+event_label(item))
            if st.button('Xóa khoảng bận đã chọn',key=f'clicked-delete-{cal_key}'):
                mutate_busy([x for x in st.session_state.busy if x['id']!=rid])
        elif str(event.get('id','')).startswith('exam:'):
            st.caption('Sửa hoặc xóa ca thi trong bảng học phần.')
    with st.expander('Thêm lịch bận chính xác / qua nửa đêm'):
        manual_mode=st.radio('Loại lịch',['weekly','fixed'],format_func=lambda x:'Hằng tuần' if x=='weekly' else 'Ngày cụ thể',horizontal=True,key=f'manual-mode-{E}')
        with st.form(f'manual-{E}-{manual_mode}',clear_on_submit=False):
            label=st.text_input('Nội dung',value='Lịch bận')
            if manual_mode=='weekly':
                d=st.selectbox('Ngày trong tuần',range(7),format_func=lambda x:WEEKDAYS[x])
                date_s=date_e=datetime(2026,12,7).date()+timedelta(days=d)
            else:
                q,w=st.columns(2)
                date_s=q.date_input('Ngày bắt đầu',value=anchor,format='DD/MM/YYYY')
                date_e=w.date_input('Ngày kết thúc',value=anchor,format='DD/MM/YYYY')
            q,w=st.columns(2)
            start_clock=q.time_input('Giờ bắt đầu',value=time(21),step=60)
            end_clock=w.time_input('Giờ kết thúc',value=time(8),step=60)
            if manual_mode=='weekly': st.caption('Giờ kết thúc nhỏ hơn giờ bắt đầu nghĩa là kết thúc vào ngày kế tiếp.')
            add=st.form_submit_button('Thêm lịch bận')
        if add:
            try:
                s=datetime.combine(date_s,start_clock); e=datetime.combine(date_e,end_clock)
                if manual_mode=='weekly' and e<s: e+=timedelta(days=1)
                add_busy(new_busy(manual_mode,s,e,label))
            except (ValueError,TypeError) as exc: st.error(str(exc))
    st.subheader('Các khoảng bận đã lưu')
    if st.session_state.busy:
        id_map={x['id']:x for x in st.session_state.busy}
        to_delete=st.multiselect('Chọn các khoảng cần xóa',list(id_map),format_func=lambda x:event_label(id_map[x]),key=f'busy-del-{E}-{st.session_state.busy_rev}')
        if st.button('Xóa các khoảng đã chọn',disabled=not to_delete):
            mutate_busy([x for x in st.session_state.busy if x['id'] not in to_delete])
        st.dataframe(pd.DataFrame([{'Lịch bận':event_label(x)} for x in st.session_state.busy]),hide_index=True,use_container_width=True)
    else:
        st.warning('Chưa nhập lịch bận. Tất cả thời gian ngoài giờ thi sẽ được coi là khả dụng, kể cả ban đêm.')

raw={'start_date':start_value,'courses':rows,'busy':st.session_state.busy}
try:
    data=validate_inputs(raw); current_hash=fingerprint(data); input_error=None
except (ValueError,TypeError,OverflowError) as exc:
    data=None; current_hash=None; input_error=str(exc)


def render_sensitivity(sensitivity, scope):
    if not sensitivity:
        st.caption('Chưa chạy phân tích độ nhạy.')
        return
    for group,key,title in [('a_results','a','Năng lực ban đầu a'),('k_results','k','Hiệu quả học k'),('time_results','total_hours','Quỹ thời gian (giờ)')]:
        values=sensitivity.get(group,[])
        if not values: continue
        df=pd.DataFrame([{'Tham số':r[key],'GPA dự báo':r['gpa'],'Tối ưu':r['is_optimal'],'Khả thi':r['feasible']} for r in values])
        st.markdown('**'+title+'**')
        good=df[df['Khả thi'] & df['Tối ưu']]
        if not good.empty:
            fig=px.line(good,x='Tham số',y='GPA dự báo',markers=True)
            fig.update_yaxes(range=[0,4.1]); fig.update_layout(height=270,margin=dict(l=8,r=8,t=10,b=10))
            st.plotly_chart(fig,use_container_width=True,key=f"{scope}-sensitivity-{group}")
        st.dataframe(df,hide_index=True,use_container_width=True)


def render_plan(plan,data,scope):
    cols=st.columns(4)
    cols[0].metric('GPA dự báo',f"{float(plan['semester_gpa']):.4f}")
    cols[1].metric('Tín chỉ',int(plan['total_credits']))
    cols[2].metric('Giờ khả dụng',f"{float(plan['total_available_hours']):.2f}")
    cols[3].metric('Giờ học được xếp',f"{float(plan['total_study_hours']):.2f}")
    if scope=='archive':
        st.info('Bản lưu lịch sử: chưa chạy lại Gurobi để xác minh trên dữ liệu hiện tại.')
    elif plan.get('is_optimal'):
        st.success('Gurobi xác nhận tối ưu theo dung sai của bộ giải. Kiểm chứng nghiệm và lịch: đạt.')
    else:
        st.warning('Đã có nghiệm khả thi, nhưng chưa được chứng nhận tối ưu.')
    table=pd.DataFrame([{'Mã HP':r['code'],'Học phần':r['name'],'Tín chỉ':r['credits'],'Giờ học':r['total_hours'],'Cuối kỳ dự báo':r['final_score'],'Tổng kết dự báo':r['course_score'],'Điểm chữ':r['grade'],'Hệ 4':r['gpa']} for r in plan['courses']])
    st.subheader('Kết quả theo học phần')
    st.dataframe(table,hide_index=True,use_container_width=True,column_config={x:st.column_config.NumberColumn(format='%.4f' if 'dự báo' in x else '%.2f') for x in ['Giờ học','Cuối kỳ dự báo','Tổng kết dự báo','Hệ 4']})
    colors={r['code']:COLORS[n%len(COLORS)] for n,r in enumerate(data['courses'])}
    chart=px.bar(table,x='Học phần',y='Giờ học',color='Mã HP',color_discrete_map=colors)
    chart.update_layout(showlegend=False,height=290,margin=dict(t=10,b=10,l=8,r=8)); st.plotly_chart(chart,use_container_width=True,key=f"{scope}-course-chart")
    st.subheader('Lịch ôn tập')
    q,w=st.columns([1,1])
    view=q.radio('Chế độ xem',['timeGridWeek','timeGridDay'],format_func=lambda x:'Theo tuần' if x=='timeGridWeek' else 'Theo ngày',horizontal=True,key=f'{scope}-view-{E}')
    anchor=w.date_input('Ngày xem lịch',value=wall_datetime(data['start_date']).date(),format='DD/MM/YYYY',key=f'{scope}-anchor-{E}')
    first,last=window(anchor,view)
    show_busy=st.checkbox('Hiện lịch bận và ca thi',value=True,key=f'{scope}-busy-{E}')
    events=study_calendar_events(plan,first,last,colors)
    if show_busy: events+=busy_calendar_events(data,first,last)
    calendar(events=events,options=cal_options(anchor,view),custom_css=CAL_CSS,key=f'{scope}-cal-{E}-{anchor}-{view}-{show_busy}',callbacks=['eventClick'])
    st.caption('Xám: lịch bận · Đỏ: ca thi · Các màu khác: học phần. Giờ hiển thị theo Việt Nam.')
    if plan['schedule']:
        daily=[]
        for r in plan['schedule']:
            s,e=wall_datetime(r['start']),wall_datetime(r['end'])
            if first<=s<last:
                daily.append({'Ngày':s.strftime('%d/%m/%Y'),'Bắt đầu':s.strftime('%H:%M:%S.%f'),'Kết thúc':e.strftime('%H:%M:%S.%f'),'Học phần':r['name'],'Giờ':r['hours']})
        st.dataframe(pd.DataFrame(daily),hide_index=True,use_container_width=True)
        if any(float(r['hours'])<.083333333 for r in plan['schedule']):
            st.caption('Lịch có phiên dưới 5 phút do nghiệm liên tục. Không làm tròn hoặc bỏ phiên vì sẽ làm thay đổi số giờ của mô hình.')
    with st.expander('Quỹ thời gian theo giai đoạn'):
        st.dataframe(pd.DataFrame([{'Giai đoạn':i,'Bắt đầu':wall_datetime(p['start']).strftime('%d/%m/%Y %H:%M'),'Kết thúc':wall_datetime(p['end']).strftime('%d/%m/%Y %H:%M'),'Giờ khả dụng':plan['available_hours'][i]} for i,p in enumerate(plan['periods'])]),hide_index=True,use_container_width=True)
    st.subheader('So sánh với chia đều (Baseline)')
    base=plan.get('baseline')
    if base:
        x,y=st.columns(2)
        x.metric('GPA chia đều',f"{float(base['semester_gpa']):.4f}")
        y.metric('GPA tăng thêm',f"{float(plan['semester_gpa'])-float(base['semester_gpa']):+.4f}")
        st.caption('Baseline qua tất cả học phần: '+('Có' if base['all_passed'] else 'Không'))
        bycode={r['code']:r for r in base['courses']}
        comparison=[]
        for r in plan['courses']:
            b=bycode[r['code']]
            comparison.extend([{'Học phần':r['name'],'Phương án':'Gurobi','Giờ học':r['total_hours']},{'Học phần':r['name'],'Phương án':'Chia đều','Giờ học':b['total_hours']}])
        fig=px.bar(pd.DataFrame(comparison),x='Học phần',y='Giờ học',color='Phương án',barmode='group',color_discrete_map={'Gurobi':'#2563eb','Chia đều':'#94a3b8'})
        fig.update_layout(height=320,margin=dict(t=10,l=8,r=8,b=10));st.plotly_chart(fig,use_container_width=True,key=f"{scope}-baseline-chart")
        st.dataframe(pd.DataFrame([{'Học phần':r['name'],'Điểm chữ Gurobi':r['grade'],'Điểm chữ chia đều':bycode[r['code']]['grade']} for r in plan['courses']]),hide_index=True,use_container_width=True)
    else: st.caption('Không có kết quả đối chứng.')
    st.subheader('Phân tích độ nhạy')
    render_sensitivity(plan.get('sensitivity'),scope)


with result_tab:
    st.subheader('Chạy mô hình tối ưu')
    if input_error: st.error(input_error)
    else: st.caption(f"{len(data['courses'])} học phần · {sum(r['credits'] for r in data['courses'])} tín chỉ · {len(data['busy'])} khoảng bận khai báo")
    sensitivity=st.checkbox('Chạy thêm 15 kịch bản phân tích độ nhạy',value=False,key=f'sensitivity-{E}')
    st.caption('Tùy chọn độ nhạy không ảnh hưởng nghiệm chính. Kịch bản mở rộng quỹ thời gian chỉ là giả định, không phải lịch bận thực tế.')
    confirm_no_busy=True
    if data and not data['busy']:
        confirm_no_busy=st.checkbox('Tôi xác nhận chưa chặn giờ ngủ, ăn, di chuyển và các khoảng bận khác.',key=f'confirm-empty-{E}')
    if st.button('Tìm lịch học tối ưu',type='primary',disabled=data is None or not confirm_no_busy,use_container_width=True):
        st.session_state.plan=None; st.session_state.plan_hash=None
        try:
            with st.spinner('Đang giải bài toán và kiểm chứng lịch...'):
                result=run_planner(data,sensitivity)
            if result.get('success'):
                st.session_state.plan=result; st.session_state.plan_hash=current_hash
            else:
                status=result.get('status')
                if status==3:
                    st.error('Bài toán vô nghiệm: không thể thỏa mãn tất cả điều kiện với quỹ thời gian và tham số hiện tại.')
                elif status==4:
                    st.error('Gurobi báo vô nghiệm hoặc không bị chặn. Kiểm tra đầu vào và log backend.')
                else: st.error('Không tạo được kế hoạch: '+str(result.get('message','Không rõ lỗi')))
        except ModuleNotFoundError as exc:
            st.error(f'Thiếu thư viện hoặc module backend: {exc}. Kiểm tra thư mục dự án và requirements.txt.')
        except Exception as exc:
            st.error(f'Không thể tối ưu ({type(exc).__name__}): {exc}')
            st.caption('Nếu lỗi liên quan Gurobi, kiểm tra giấy phép và phiên bản đang cài. Chi tiết có thể xem trong Terminal.')
    plan=st.session_state.plan
    current=plan is not None and current_hash is not None and st.session_state.plan_hash==current_hash
    if plan is not None and not current:
        st.warning('Đầu vào đã thay đổi. Kết quả cũ bị ẩn; hãy chạy lại mô hình.')
    elif current:
        render_plan(plan,data,'current')
        if sensitivity and not plan.get('sensitivity'):
            st.info('Bạn đã bật phân tích độ nhạy. Nhấn tối ưu lại để tạo kết quả phân tích.')
    else: st.info('Nhập học phần và lịch bận, rồi nhấn Tìm lịch học tối ưu.')

with archive_tab:
    st.subheader('Lưu và khôi phục dữ liệu')
    st.caption('JSON lưu đầy đủ dữ liệu đầu vào và thời gian phiên học chính xác. Bản nhập lại luôn được đánh dấu là lịch sử, không được coi là kết quả mới chạy.')
    if data is None:
        st.warning('Sửa đầu vào trước khi xuất hoặc lưu: '+str(input_error))
    else:
        payload=bundle(data,plan if current else None,st.session_state.plan_hash)
        st.download_button('Xuất đầu vào JSON',dumps(bundle(data)),file_name='private_inputs.json',mime='application/json')
        if current:
            st.download_button('Xuất kế hoạch + đầu vào JSON',dumps(payload),file_name='private_plan.json',mime='application/json',type='primary')
        st.caption('Nút lưu trên máy ghi vào .gpa_private/saved_plan.json của máy chạy Streamlit, không phải trình duyệt. Không dùng chức năng này trên máy chủ dùng chung.')
        if st.button('Lưu trên máy (riêng tư)'):
            try: save_local(PRIVATE_FILE,payload); st.success('Đã lưu JSON trên máy chạy ứng dụng.')
            except (OSError,ValueError,TypeError) as exc: st.error(f'Lỗi lưu: {exc}')
    archive=st.session_state.archive
    if archive:
        st.divider(); st.subheader('Kế hoạch đã nhập (lịch sử)')
        # Snapshot of inputs that belonged to the archive, independent of current edits.
        archive_inputs=st.session_state.get('archive_inputs')
        if archive_inputs is None:
            # install_draft always sets initial values; snapshot busy may later be edited.
            st.warning('Không tìm thấy snapshot đầu vào của bản lịch sử.')
        else:
            try:
                render_plan(archive,archive_inputs,'archive')
                st.download_button('Tải lại bản lịch sử',dumps(bundle(archive_inputs,archive,fingerprint(archive_inputs))),file_name='private_archived_plan.json',mime='application/json')
            except (KeyError,ValueError,TypeError,OverflowError,AttributeError) as exc:
                st.error('Bản kế hoạch nhập không đúng cấu trúc hoặc không thể hiển thị: '+str(exc))
    else: st.caption('Chưa nhập bản kế hoạch đã lưu. Dùng thanh bên để nhập JSON.')
