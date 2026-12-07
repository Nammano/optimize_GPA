from datetime import datetime, timedelta


# 1. Chuyển chuỗi thành datetime
def parse_datetime(value):

    return datetime.strptime(
        value,
        "%d/%m/%Y %H:%M"
    )


# 2. Chuyển chuỗi thành thời gian trong ngày
def parse_time(value):

    return datetime.strptime(
        value,
        "%H:%M"
    ).time()


# 3. Tính thời lượng theo giờ
def duration_hours(start, end):

    return (end - start).total_seconds() / 3600


# 4. Tạo các khoảng thời gian bận lặp lại hằng tuần
def generate_weekly_busy(start, end, weekly_busy):

    busy_intervals = []

    # Bắt đầu từ ngày trước đó để xử lý
    # lịch bận kéo dài qua nửa đêm
    current_date = start.date() - timedelta(days=1)

    while current_date <= end.date():

        weekday = current_date.weekday()

        daily_busy = weekly_busy.get(weekday, [])

        for start_time, end_time in daily_busy:

            busy_start = datetime.combine(
                current_date,
                parse_time(start_time)
            )

            busy_end = datetime.combine(
                current_date,
                parse_time(end_time)
            )

            if busy_end == busy_start:
                raise ValueError("Invalid busy interval")

            # Xử lý khoảng thời gian qua nửa đêm
            if busy_end < busy_start:

                busy_end += timedelta(days=1)

            # Chỉ lấy khoảng bận giao với giai đoạn
            if busy_start < end and busy_end > start:

                busy_intervals.append((
                    max(start, busy_start),
                    min(end, busy_end)
                ))

        current_date += timedelta(days=1)

    return busy_intervals


# 5. Xử lý lịch bận riêng theo ngày
def generate_fixed_busy(start, end, fixed_busy):

    busy_intervals = []

    for start_value, end_value in fixed_busy:

        busy_start = parse_datetime(start_value)

        busy_end = parse_datetime(end_value)

        if busy_end <= busy_start:

            raise ValueError("Invalid fixed busy interval")

        if busy_start < end and busy_end > start:

            busy_intervals.append((
                max(start, busy_start),
                min(end, busy_end)
            ))

    return busy_intervals


# 6. Hợp nhất các khoảng thời gian trùng nhau
def merge_intervals(intervals):

    if not intervals:
        return []

    intervals = sorted(
        intervals,
        key=lambda interval: interval[0]
    )

    merged = [intervals[0]]

    for start, end in intervals[1:]:

        last_start, last_end = merged[-1]

        if start <= last_end:

            merged[-1] = (
                last_start,
                max(last_end, end)
            )

        else:

            merged.append((start, end))

    return merged


# 7. Tìm các khoảng thời gian rảnh
def get_free_intervals(start, end, busy_intervals):

    free_intervals = []

    current = start

    for busy_start, busy_end in busy_intervals:

        if current < busy_start:

            free_intervals.append((
                current,
                busy_start
            ))

        current = max(current, busy_end)

    # Khoảng thời gian rảnh cuối cùng
    if current < end:

        free_intervals.append((
            current,
            end
        ))

    return free_intervals


# 8. Tính quỹ thời gian khả dụng từng giai đoạn
def calculate_available_hours(
        periods,
        weekly_busy,
        fixed_busy=None
):

    if fixed_busy is None:

        fixed_busy = []

    available_hours = []

    all_free_intervals = {}

    for t, period in enumerate(periods):

        start = period["start"]

        end = period["end"]

        # Lịch bận hằng tuần
        weekly_intervals = generate_weekly_busy(
            start,
            end,
            weekly_busy
        )

        # Lịch bận riêng
        fixed_intervals = generate_fixed_busy(
            start,
            end,
            fixed_busy
        )

        # Tổng hợp và hợp nhất lịch bận
        busy_intervals = merge_intervals(
            weekly_intervals + fixed_intervals
        )

        # Tìm thời gian rảnh
        free_intervals = get_free_intervals(
            start,
            end,
            busy_intervals
        )

        # Tính tổng thời lượng rảnh
        hours = sum(
            duration_hours(s, e)
            for s, e in free_intervals
        )

        available_hours.append(hours)

        all_free_intervals[t] = free_intervals

    return {
        "available_hours": available_hours,
        "free_intervals": all_free_intervals
    }