from optimizer_gpa import (
    final_function,
    course_score,
    convert_to_gpa
)


# Phân bổ thời gian theo phương pháp chia đều
def solve_baseline(courses, periods, Ti, H):

    # 1. Khởi tạo biến phân bổ thời gian
    x = {}

    for course in courses:

        i = course["code"]

        for t in range(len(periods)):

            x[i, t] = 0.0

    # 2. Chia đều thời gian cho các môn chưa thi
    for t in range(len(periods)):

        available_courses = [
            course["code"]
            for course in courses
            if t in Ti[course["code"]]
        ]

        if not available_courses:
            continue

        hours_per_course = H[t] / len(available_courses)

        for i in available_courses:

            x[i, t] = hours_per_course

    # 3. Tính kết quả từng học phần
    course_results = []

    weighted_gpa = 0

    total_credits = sum(
        course["credits"] for course in courses
    )

    all_passed = True

    for course in courses:

        i = course["code"]

        # Tổng thời gian học
        total_hours = sum(
            x[i, t] for t in Ti[i]
        )

        # Điểm thi cuối kỳ
        final = final_function(
            total_hours,
            course["a"],
            course["k"]
        )

        # Điểm tổng kết
        score = course_score(
            total_hours,
            course["a"],
            course["k"],
            course["attendance"],
            course["middle"],
            course["a_weight"],
            course["m_weight"]
        )

        # Quy đổi điểm hệ 4
        grade, gpa = convert_to_gpa(score)

        # Kiểm tra qua môn
        passed = score >= course["pass_score"]

        if not passed:
            all_passed = False

        # Cộng điểm theo trọng số tín chỉ
        weighted_gpa += course["credits"] * gpa

        # Thời gian học từng giai đoạn
        study_hours = {
            t: x[i, t]
            for t in range(len(periods))
        }

        # Lưu kết quả
        course_results.append({
            "code": i,
            "name": course["name"],
            "credits": course["credits"],
            "total_hours": total_hours,
            "final_score": final,
            "course_score": score,
            "grade": grade,
            "gpa": gpa,
            "passed": passed,
            "study_hours": study_hours
        })

    # 4. Tính GPA học kỳ
    semester_gpa = weighted_gpa / total_credits

    # 5. Trả về kết quả
    return {
        "semester_gpa": semester_gpa,
        "total_credits": total_credits,
        "all_passed": all_passed,
        "courses": course_results,
        "periods": periods
    }


# So sánh phương án tối ưu với phương án chia đều
def compare_results(optimized, baseline):

    if optimized is None:

        print("No optimized solution")
        return None

    optimized_gpa = optimized["semester_gpa"]

    baseline_gpa = baseline["semester_gpa"]

    improvement = optimized_gpa - baseline_gpa

    # Tỷ lệ cải thiện
    if baseline_gpa > 0:

        improvement_percent = (
            improvement / baseline_gpa * 100
        )

    else:

        improvement_percent = None

    print("\n========== BASELINE COMPARISON ==========")

    print(f"Optimized GPA: {optimized_gpa:.4f}")

    print(f"Baseline GPA: {baseline_gpa:.4f}")

    print(f"GPA improvement: {improvement:.4f}")

    if improvement_percent is not None:

        print(f"Improvement: {improvement_percent:.2f}%")

    print("Baseline passed all courses:", baseline["all_passed"])

    # So sánh từng học phần
    baseline_courses = {
        course["code"]: course
        for course in baseline["courses"]
    }

    for course in optimized["courses"]:

        i = course["code"]

        base = baseline_courses[i]

        print("\nHoc phan:", course["name"])

        print(
            f"Optimized: {course['total_hours']:.2f} hours"
            f" - Grade {course['grade']}"
        )

        print(
            f"Baseline: {base['total_hours']:.2f} hours"
            f" - Grade {base['grade']}"
        )

    return {
        "optimized_gpa": optimized_gpa,
        "baseline_gpa": baseline_gpa,
        "improvement": improvement,
        "improvement_percent": improvement_percent
    }