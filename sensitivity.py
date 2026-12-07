from copy import deepcopy

from optimizer_gpa import (
    solve,
    extract_results
)


# Chạy mô hình với một bộ dữ liệu
def run_scenario(courses, start_date, available_hours):

    result = solve(
        courses,
        start_date,
        available_hours
    )

    output = extract_results(courses, result)

    if output is None:

        return {
            "feasible": False,
            "is_optimal": False,
            "gpa": None,
            "courses": []
        }

    return {
        "feasible": True,
        "is_optimal": output["is_optimal"],
        "gpa": output["semester_gpa"],
        "courses": output["courses"]
    }


# Phân tích độ nhạy của a
def analyze_a(courses, start_date, available_hours):

    a_values = [0.3, 0.4, 0.5, 0.6, 0.7]

    results = []

    for a in a_values:

        # Sao chép dữ liệu ban đầu
        test_courses = deepcopy(courses)

        # Thay đổi năng lực ban đầu
        for course in test_courses:

            course["a"] = a

        scenario = run_scenario(
            test_courses,
            start_date,
            available_hours
        )

        scenario["a"] = a

        results.append(scenario)

    return results


# Phân tích độ nhạy của k
def analyze_k(courses, start_date, available_hours):

    k_values = [0.01, 0.02, 0.03, 0.04, 0.05]

    results = []

    for k in k_values:

        test_courses = deepcopy(courses)

        for course in test_courses:

            course["k"] = k

        scenario = run_scenario(
            test_courses,
            start_date,
            available_hours
        )

        scenario["k"] = k

        results.append(scenario)

    return results


# Phân tích độ nhạy của quỹ thời gian
def analyze_time(courses, start_date, available_hours):

    time_ratios = [0.6, 0.8, 1.0, 1.2, 1.4]

    results = []

    for ratio in time_ratios:

        test_hours = [
            hours * ratio
            for hours in available_hours
        ]

        scenario = run_scenario(
            courses,
            start_date,
            test_hours
        )

        scenario["ratio"] = ratio

        scenario["total_hours"] = sum(test_hours)

        results.append(scenario)

    return results


# Hiển thị kết quả
def print_sensitivity_results(results, parameter):

    print(f"\n===== SENSITIVITY: {parameter} =====")

    for result in results:

        value = result[parameter]

        if result["feasible"]:

            print(
                f"{parameter} = {value:.2f}"
                f" | GPA = {result['gpa']:.4f}"
                f" | Optimal = {result['is_optimal']}"
            )

        else:

            print(
                f"{parameter} = {value:.2f}"
                f" | No feasible solution"
            )


# Tổng hợp toàn bộ phân tích độ nhạy
def sensitivity_analysis(
        courses,
        start_date,
        available_hours
):

    a_results = analyze_a(
        courses,
        start_date,
        available_hours
    )

    k_results = analyze_k(
        courses,
        start_date,
        available_hours
    )

    time_results = analyze_time(
        courses,
        start_date,
        available_hours
    )

    print_sensitivity_results(a_results, "a")

    print_sensitivity_results(k_results, "k")

    print_sensitivity_results(time_results, "total_hours")

    return {
        "a_results": a_results,
        "k_results": k_results,
        "time_results": time_results
    }