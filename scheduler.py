from datetime import datetime, timedelta


# 1. Tính thời lượng theo giờ
def duration_hours(start, end):

    return (end - start).total_seconds() / 3600


# 2. Tạo lịch học chi tiết
def generate_study_schedule(
        courses,
        output,
        free_intervals
):

    if output is None:
        raise ValueError("No optimization result")

    tolerance = 1e-4

    schedule = []

    periods = output["periods"]

    # Tra cứu kết quả theo mã học phần
    course_results = {
        course["code"]: course
        for course in output["courses"]
    }

    # Sắp xếp học phần theo ngày thi
    sorted_courses = sorted(
        courses,
        key=lambda course: course["date_exam"]
    )

    # Duyệt qua từng giai đoạn
    for t in range(len(periods)):

        intervals = sorted(free_intervals[t])

        interval_index = 0

        cursor = (
            intervals[0][0]
            if intervals
            else None
        )

        # Duyệt các môn theo thứ tự ngày thi
        for course in sorted_courses:

            i = course["code"]

            remaining = course_results[i]["study_hours"][t]

            # Phân bổ số giờ học của môn
            while remaining > 1e-8:

                # Kiểm tra còn khoảng thời gian rảnh không
                if interval_index >= len(intervals):

                    if remaining <= tolerance:
                        break

                    raise ValueError(
                        f"Not enough free time: {i}, period {t}"
                    )

                free_start, free_end = intervals[interval_index]

                cursor = max(cursor, free_start)

                # Chuyển sang khoảng rảnh tiếp theo
                if cursor >= free_end:

                    interval_index += 1

                    if interval_index < len(intervals):

                        cursor = intervals[interval_index][0]

                    continue

                # Xác định thời điểm nửa đêm tiếp theo
                next_midnight = datetime.combine(
                    cursor.date() + timedelta(days=1),
                    datetime.min.time()
                )

                # Xác định thời điểm kết thúc phiên học
                study_start = cursor

                study_end = min(
                    free_end,
                    next_midnight,
                    course["date_exam"],
                    cursor + timedelta(hours=remaining)
                )

                if study_end <= study_start:

                    raise ValueError(
                        f"Invalid study session: {i}"
                    )

                # Tính số giờ thực tế được phân bổ
                hours = duration_hours(
                    study_start,
                    study_end
                )

                # Lưu phiên học
                schedule.append({
                    "period": t,
                    "code": i,
                    "name": course["name"],
                    "date": study_start.date(),
                    "start": study_start,
                    "end": study_end,
                    "hours": hours
                })

                # Cập nhật số giờ chưa được phân bổ
                remaining -= hours

                # Cập nhật thời điểm hiện tại
                cursor = study_end

    # Sắp xếp toàn bộ lịch theo thời gian
    schedule.sort(
        key=lambda session: session["start"]
    )

    return schedule


# 3. Nhóm lịch học theo từng ngày
def group_schedule_by_date(schedule):

    daily_schedule = {}

    for session in schedule:

        date = session["date"]

        if date not in daily_schedule:

            daily_schedule[date] = []

        daily_schedule[date].append(session)

    return daily_schedule


# 4. Hiển thị lịch học từng ngày
def print_daily_schedule(schedule):

    daily_schedule = group_schedule_by_date(
        schedule
    )

    print("\n========== DAILY STUDY SCHEDULE ==========")

    for date, sessions in daily_schedule.items():

        print("\n" + "=" * 50)

        print("Date:", date.strftime("%d/%m/%Y"))

        total_hours = 0

        for session in sessions:

            start = session["start"].strftime("%H:%M:%S")

            end = session["end"].strftime("%H:%M:%S")

            print(
                f"{start} - {end}"
                f" | {session['name']}"
                f" | {session['hours']:.2f} hours"
            )

            total_hours += session["hours"]

        print(f"Total study time: {total_hours:.2f} hours")


# 5. Kiểm chứng lịch học
def validate_schedule(output, schedule):

    tolerance = 1e-4

    actual_hours = {}

    for session in schedule:

        key = (
            session["code"],
            session["period"]
        )

        actual_hours[key] = (
            actual_hours.get(key, 0)
            + session["hours"]
        )

    # Kiểm tra số giờ của từng môn trong từng giai đoạn
    for course in output["courses"]:

        i = course["code"]

        for t, expected in course["study_hours"].items():

            actual = actual_hours.get((i, t), 0)

            if abs(expected - actual) > tolerance:

                print(f"Invalid scheduled hours: {i}, {t}")

                return False

    # Kiểm tra các phiên học có trùng nhau không
    sorted_schedule = sorted(
        schedule,
        key=lambda session: session["start"]
    )

    for j in range(1, len(sorted_schedule)):

        previous = sorted_schedule[j - 1]

        current = sorted_schedule[j]

        if current["start"] < previous["end"]:

            print("Overlapping study sessions")

            return False

    print("\nSchedule validation: PASSED")

    return True