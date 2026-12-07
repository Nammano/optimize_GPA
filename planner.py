from optimizer_gpa import (
    create_periods,
    solve,
    extract_results
)

from time_budget import calculate_available_hours

from validator import validate_solution

from scheduler import (
    generate_study_schedule,
    validate_schedule
)

from baseline import solve_baseline

from sensitivity import sensitivity_analysis


# Hàm điều phối toàn bộ hệ thống
def create_study_plan(
        courses,
        start_date,
        weekly_busy,
        fixed_busy=None,
        run_baseline=True,
        run_sensitivity=False
):

    # 1. Tạo các giai đoạn ôn tập
    periods = create_periods(
        courses,
        start_date
    )

    # 2. Tính quỹ thời gian khả dụng
    time_data = calculate_available_hours(
        periods,
        weekly_busy,
        fixed_busy
    )

    available_hours = time_data["available_hours"]

    free_intervals = time_data["free_intervals"]

    # 3. Giải bài toán bằng Gurobi
    result = solve(
        courses,
        start_date,
        available_hours
    )

    # 4. Trích xuất kết quả
    output = extract_results(
        courses,
        result
    )

    if output is None:

        return {
            "success": False,
            "message": "No solution found",
            "status": result["model"].Status
        }

    # 5. Kiểm chứng nghiệm
    is_valid = validate_solution(
        courses,
        result,
        output
    )

    if not is_valid:

        return {
            "success": False,
            "message": "Invalid optimization solution"
        }

    # 6. Tạo lịch học chi tiết
    schedule = generate_study_schedule(
        courses,
        output,
        free_intervals
    )

    # 7. Kiểm chứng lịch học
    schedule_valid = validate_schedule(
        output,
        schedule
    )

    if not schedule_valid:

        return {
            "success": False,
            "message": "Invalid study schedule"
        }

    # 8. Chạy mô hình đối chứng
    baseline_output = None

    improvement = None

    if run_baseline:

        baseline_output = solve_baseline(
            courses,
            result["periods"],
            result["Ti"],
            result["H"]
        )

        improvement = (
            output["semester_gpa"]
            - baseline_output["semester_gpa"]
        )

    # 9. Phân tích độ nhạy (tùy chọn)
    sensitivity_output = None

    if run_sensitivity:

        sensitivity_output = sensitivity_analysis(
            courses,
            start_date,
            available_hours
        )

    # 10. Tổng hợp toàn bộ kết quả
    return {
        "success": True,
        "is_optimal": output["is_optimal"],

        "semester_gpa": output["semester_gpa"],

        "total_credits": output["total_credits"],

        "total_available_hours": sum(available_hours),

        "total_study_hours": sum(
            course["total_hours"]
            for course in output["courses"]
        ),

        "available_hours": available_hours,

        "free_intervals": free_intervals,

        "periods": periods,

        "courses": output["courses"],

        "schedule": schedule,

        "baseline": baseline_output,

        "improvement": improvement,

        "sensitivity": sensitivity_output,

        "solution_valid": is_valid,

        "schedule_valid": schedule_valid
    }