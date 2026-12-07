from optimizer_gpa import (
    GRADES,
    final_function,
    course_score
)


# Kiểm chứng nghiệm của bài toán tối ưu
def validate_solution(courses, result, output):

    # 1. Kiểm tra sự tồn tại của nghiệm
    if output is None:
        print("No solution to validate")
        return False

    tolerance = 1e-4

    errors = []

    periods = result["periods"]
    H = result["H"]
    Ti = result["Ti"]
    z = result["z"]

    # Tạo dictionary tra cứu dữ liệu học phần ban đầu
    course_data = {
        course["code"]: course
        for course in courses
    }

    # Kiểm tra mã học phần và số tín chỉ
    if len(course_data) != len(courses):
        print("Duplicate course codes")
        return False

    output_codes = [
        course["code"] for course in output["courses"]
    ]

    if (
        len(output_codes) != len(courses)
        or set(output_codes) != set(course_data)
    ):
        print("Invalid output courses")
        return False

    if any(course["credits"] <= 0 for course in courses):
        print("Invalid credits")
        return False

    weighted_gpa = 0

    # Kiểm tra từng học phần
    for course in output["courses"]:

        i = course["code"]

        data = course_data[i]

        study_hours = course["study_hours"]

        # 2. Kiểm tra thời gian học không âm
        for t, hours in study_hours.items():

            if hours < -tolerance:

                errors.append(
                    f"Negative study hours: {i}, {t}"
                )

            # 3. Kiểm tra thời hạn thi
            if t not in Ti[i] and abs(hours) > tolerance:

                errors.append(
                    f"Study after exam: {i}, {t}"
                )

        # 4. Kiểm tra tổng thời gian học
        total_hours = sum(
            study_hours[t] for t in Ti[i]
        )

        if abs(total_hours - course["total_hours"]) > tolerance:

            errors.append(
                f"Invalid total study hours: {i}"
            )

        if course["total_hours"] < -tolerance:

            errors.append(
                f"Negative total study hours: {i}"
            )

        # Loại bỏ sai số âm rất nhỏ khi tính điểm
        total_hours = max(0, total_hours)

        # 5. Kiểm tra điểm thi cuối kỳ
        expected_final = final_function(
            total_hours,
            data["a"],
            data["k"]
        )

        if abs(expected_final - course["final_score"]) > tolerance:

            errors.append(
                f"Invalid final score: {i}"
            )

        # 6. Kiểm tra điểm tổng kết học phần
        expected_score = course_score(
            total_hours,
            data["a"],
            data["k"],
            data["attendance"],
            data["middle"],
            data["a_weight"],
            data["m_weight"]
        )

        if abs(expected_score - course["course_score"]) > tolerance:

            errors.append(
                f"Invalid course score: {i}"
            )

        # Kiểm tra miền giá trị điểm
        if not -tolerance <= course["final_score"] <= 10 + tolerance:

            errors.append(
                f"Final score out of range: {i}"
            )

        if not -tolerance <= course["course_score"] <= 10 + tolerance:

            errors.append(
                f"Course score out of range: {i}"
            )

        # 7. Kiểm tra điều kiện qua môn
        if course["course_score"] < data["pass_score"] - tolerance:

            errors.append(
                f"Failed course: {i}"
            )

        # 8. Kiểm tra biến nhị phân
        for j in GRADES:

            value = z[i, j].X

            if min(abs(value), abs(value - 1)) > tolerance:

                errors.append(
                    f"Invalid binary variable: {i}, {j}"
                )

        sum_z = sum(
            z[i, j].X for j in GRADES
        )

        if abs(sum_z - 1) > tolerance:

            errors.append(
                f"Invalid grade selection: {i}"
            )

        # Xác định mức điểm được Gurobi lựa chọn
        selected_grades = [
            j for j in GRADES
            if z[i, j].X > 0.5
        ]

        if len(selected_grades) != 1:

            errors.append(
                f"Invalid number of selected grades: {i}"
            )

            continue

        grade = selected_grades[0]

        if grade != course["grade"]:

            errors.append(
                f"Grade selection mismatch: {i}"
            )

        # 9. Kiểm tra quy đổi điểm chữ
        L, U, g = GRADES[grade]

        if not L - tolerance <= course["course_score"] <= U + tolerance:

            errors.append(
                f"Invalid letter grade: {i}"
            )

        # 10. Kiểm tra điểm hệ 4
        if abs(course["gpa"] - g) > tolerance:

            errors.append(
                f"Invalid GPA: {i}"
            )

        # Cộng điểm có trọng số tín chỉ
        weighted_gpa += data["credits"] * g

    # 11. Kiểm tra quỹ thời gian từng giai đoạn
    for t in range(len(periods)):

        used_hours = sum(
            course["study_hours"][t]
            for course in output["courses"]
        )

        if used_hours > H[t] + tolerance:

            errors.append(
                f"Time budget exceeded: {t}"
            )

    # 12. Kiểm tra tổng số tín chỉ
    total_credits = sum(
        course["credits"]
        for course in courses
    )

    if total_credits != output["total_credits"]:

        errors.append(
            "Invalid total credits"
        )

    # 13. Kiểm tra GPA học kỳ
    expected_gpa = weighted_gpa / total_credits

    if abs(expected_gpa - output["semester_gpa"]) > tolerance:

        errors.append(
            "Invalid semester GPA"
        )

    # 14. Kiểm tra giá trị hàm mục tiêu
    model = result["model"]

    if abs(weighted_gpa - model.ObjVal) > tolerance:

        errors.append(
            "Invalid objective value"
        )

    # 15. Hiển thị kết quả kiểm chứng
    print("\n========== VALIDATION ==========")

    if errors:

        print("Validation failed")

        print("Number of errors:", len(errors))

        for error in errors:

            print("-", error)

        return False

    print("All time constraints: PASSED")
    print("Final score calculation: PASSED")
    print("Course score calculation: PASSED")
    print("Passing score constraints: PASSED")
    print("Binary variables: PASSED")
    print("Grade linking constraints: PASSED")
    print("Semester GPA calculation: PASSED")
    print("Objective function: PASSED")

    print("\nAll constraints are satisfied")

    return True