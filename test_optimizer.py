from planner import create_study_plan

from scheduler import (
    generate_study_schedule,
    print_daily_schedule,
    validate_schedule
)
from optimizer_gpa import (
    create_course,
    solve,
    extract_results
)

from optimizer_gpa import create_periods
from time_budget import calculate_available_hours

from sensitivity import sensitivity_analysis

from baseline import (
    solve_baseline,
    compare_results
)

from validator import validate_solution

# 1. Tham số học tập giả định
a = 0.5
k = 0.03

# 2. Trọng số điểm giả định
a_weight = 0.2
m_weight = 0.2

# 3. Danh sách học phần
courses = [
    create_course(
        code="261-MAT2407",
        name="Tối ưu hóa",
        credits=3,
        attendance=10,
        middle=8,
        a_weight=a_weight,
        m_weight=m_weight,
        a=a,
        k=k,
        date_exam="22/12/2026 15:30"
    ),

    create_course(
        code="261-MAT3365",
        name="Phương trình đạo hàm riêng",
        credits=3,
        attendance=10,
        middle=10,
        a_weight=a_weight,
        m_weight=m_weight,
        a=a,
        k=k,
        date_exam="27/12/2026 13:00"
    ),

    create_course(
        code="261-MAT3514",
        name="Cấu trúc dữ liệu và thuật toán",
        credits=4,
        attendance=9,
        middle=4.5,
        a_weight=a_weight,
        m_weight=m_weight,
        a=a,
        k=k,
        date_exam="30/12/2026 07:30"
    ),

    create_course(
        code="261-MAT3409",
        name="Giải tích hàm ứng dụng",
        credits=3,
        attendance=10,
        middle=10,
        a_weight=a_weight,
        m_weight=m_weight,
        a=a,
        k=k,
        date_exam="03/01/2027 08:00"
    ),

    create_course(
        code="261-MAT3366",
        name="Hệ thống máy tính",
        credits=3,
        attendance=10,
        middle=9,
        a_weight=a_weight,
        m_weight=m_weight,
        a=a,
        k=k,
        date_exam="04/01/2027 08:00"
    ),

    create_course(
        code="261-HIS1001",
        name="Lịch sử Đảng CSVN",
        credits=2,
        attendance=8,
        middle=8,
        a_weight=a_weight,
        m_weight=m_weight,
        a=a,
        k=k,
        date_exam="05/01/2027 08:00"
    )
]

# 4. Thời điểm bắt đầu ôn tập
start_date = "07/12/2026 08:00"

# 5. Quỹ thời gian khả dụng từng giai đoạn
# Lịch bận cố định hằng tuần (dữ liệu mẫu)
weekly_busy = {
    day: [
        ("11:00", "19:00"),
        ("21:00", "08:00")
    ]
    for day in range(7)
}

# Lịch bận riêng: thời gian dự thi giả định
fixed_busy = [
    ("22/12/2026 15:30", "22/12/2026 17:30"),
    ("27/12/2026 13:00", "27/12/2026 15:00"),
    ("30/12/2026 07:30", "30/12/2026 09:30"),
    ("03/01/2027 08:00", "03/01/2027 10:00"),
    ("04/01/2027 08:00", "04/01/2027 10:00"),
    ("05/01/2027 08:00", "05/01/2027 10:00")
]

# Tạo các giai đoạn ôn tập
periods = create_periods(courses, start_date)

# Tự động tính quỹ thời gian
time_data = calculate_available_hours(
    periods,
    weekly_busy,
    fixed_busy
)

available_hours = time_data["available_hours"]

free_intervals = time_data["free_intervals"]

print("Available hours:", available_hours)
print("Total available hours:", sum(available_hours))

# 6. Giải bài toán tối ưu
result = solve(
    courses,
    start_date,
    available_hours
)

# 7. Trích xuất kết quả
output = extract_results(courses, result)

# 8. Hiển thị kết quả
if output is not None:

    print("\n========== KẾT QUẢ ==========")

    print("Đã chứng nhận tối ưu:", output["is_optimal"])

    print(f"GPA dự báo: {output['semester_gpa']:.4f}")

    print("Tổng số tín chỉ:", output["total_credits"])

    total_hours = sum(
        course["total_hours"]
        for course in output["courses"]
    )

    print(f"Tổng giờ học: {total_hours:.2f}")

    print(f"Quỹ thời gian: {sum(available_hours)} giờ")

    # Kết quả từng học phần
    for course in output["courses"]:

        print("\n" + "=" * 50)

        print("Mã học phần:", course["code"])
        print("Tên học phần:", course["name"])
        print("Số tín chỉ:", course["credits"])

        print(f"Tổng giờ học: {course['total_hours']:.2f}")
        print(f"Điểm cuối kỳ: {course['final_score']:.4f}")
        print(f"Điểm tổng kết: {course['course_score']:.4f}")

        print("Điểm chữ:", course["grade"])
        print("Điểm hệ 4:", course["gpa"])

    # Phân bổ thời gian từng giai đoạn
    print("\n========== LỊCH ÔN TẬP ==========")

    for t, period in enumerate(output["periods"]):

        print(f"\nGiai đoạn {t}")

        print("Bắt đầu:", period["start"])
        print("Kết thúc:", period["end"])

        print("Quỹ thời gian:", available_hours[t], "giờ")

        used_hours = 0

        for course in output["courses"]:

            hours = course["study_hours"][t]

            used_hours += hours

            if hours > 0.000001:

                print(f"  {course['name']}: {hours:.2f} giờ")

        print(f"Thời gian sử dụng: {used_hours:.2f} giờ")

        remaining = available_hours[t] - used_hours

        print(f"Thời gian còn lại: {remaining:.2f} giờ")

else:

    print("Không tìm được nghiệm khả thi")

# Kiểm chứng nghiệm của Gurobi
is_valid = validate_solution(
    courses,
    result,
    output
)

print("Valid solution:", is_valid)

# Chỉ so sánh khi nghiệm tối ưu hợp lệ
if is_valid:

    # Giải bằng phương pháp chia đều
    baseline_output = solve_baseline(
        courses,
        result["periods"],
        result["Ti"],
        result["H"]
    )

    # So sánh hai phương pháp
    comparison = compare_results(
        output,
        baseline_output
    )

    # Phân tích độ nhạy
if is_valid:

    sensitivity_results = sensitivity_analysis(
        courses,
        start_date,
        available_hours
    )

# Tạo lịch học chi tiết
if is_valid:

    schedule = generate_study_schedule(
        courses,
        output,
        free_intervals
    )

    # Hiển thị lịch học
    print_daily_schedule(schedule)

    # Kiểm chứng lịch học
    schedule_valid = validate_schedule(
        output,
        schedule
    )

    print("Valid schedule:", schedule_valid)

plan = create_study_plan(
    courses=courses,
    start_date=start_date,
    weekly_busy=weekly_busy,
    fixed_busy=fixed_busy,
    run_baseline=True,
    run_sensitivity=False
)

print("\n===== PLANNER TEST =====")

if plan["success"]:

    print("Success:", plan["success"])

    print("Optimal:", plan["is_optimal"])

    print("GPA:", plan["semester_gpa"])

    print("Available hours:", plan["total_available_hours"])

    print("Valid solution:", plan["solution_valid"])

    print("Valid schedule:", plan["schedule_valid"])

else:

    print(plan["message"])