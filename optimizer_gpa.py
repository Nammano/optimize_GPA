import math
from datetime import datetime
import gurobipy as gp
from gurobipy import GRB, nlfunc
# Tổng số giờ ôn tập x
# Lượng kiến thức ban đầu a
# Hệ số hiệu quả học tập k 
# Bảng quy đổi điểm sang hệ 4 
GRADES = {
    "F":  (0.0, 4.0, 0.0),
    "D":  (4.0, 5.0, 1.0),
    "D+": (5.0, 5.5, 1.5),
    "C":  (5.5, 6.5, 2.0),
    "C+": (6.5, 7.0, 2.5),
    "B":  (7.0, 8.0, 3.0),
    "B+": (8.0, 8.5, 3.5),
    "A":  (8.5, 9.0, 3.7),
    "A+": (9.0, 10.0, 4.0)
}

# Công thức dự báo điểm thi dùng chung
def learning_formula(x, a, k, exp_func):
    return 10 * (1 - (1 - a) * exp_func(-k * x))

# Dự báo điểm thi cuối kỳ dựa trên số giờ ôn tập
def final_function(x, a, k):

    if (x < 0):
        raise ValueError("x must be non-negative")

    if not 0 <= a < 1: 
        raise ValueError("a must be in the range [0, 1)")

    if k <= 0: 
        raise ValueError("k must be positive")
    
    return learning_formula(x, a, k, math.exp)

# Công thức tính điểm tổng kết dùng chung
def score_formula(attendance, middle, final, a_weight, m_weight):

    f_weight = 1 - a_weight - m_weight

    return a_weight * attendance + m_weight * middle + f_weight * final

# Điểm tổng kết học phần:
def course_score(x, a, k, attendance, middle, a_weight, m_weight):
    if not 0 <= attendance <= 10:
        raise ValueError("Invalid attendance score")

    if not 0 <= middle <= 10:
        raise ValueError("Invalid middle score")

    if a_weight < 0 or m_weight < 0:
        raise ValueError("Weights must be non-negative")

    if a_weight + m_weight > 1:
        raise ValueError("Total weights must not exceed 1")

    final = final_function(x, a, k)

    return score_formula(
        attendance, middle, final, a_weight, m_weight
    )

# Chuyển đổi điểm sang hệ 4
def convert_to_gpa(score):
    if not 0 <= score <= 10:
        raise ValueError("Invalid score")

    if score == 10:
        return "A+", 4.0

    for grade, (L, U, g) in GRADES.items():
        if L <= score < U:
            return grade, g

# Tạo học phần:
def create_course(
        code, name, credits,
        attendance, middle, a_weight, m_weight,
        a, k, date_exam, pass_score = 4.0
):
    return {
        "code": code,
        "name": name,
        "credits": credits,
        "attendance": attendance,
        "middle": middle,
        "a_weight": a_weight,
        "m_weight": m_weight,
        "a": a,
        "k": k,
        "date_exam": datetime.strptime(date_exam, "%d/%m/%Y %H:%M"),
        "pass_score": pass_score
    }

# Tạo các giai đoạn:
def create_periods(courses, start_date) :

    start = datetime.strptime(
        start_date, "%d/%m/%Y %H:%M"
    )

    exam_dates = []

    for course in courses:
        exam_dates.append(course["date_exam"])

    exam_dates = sorted(set(exam_dates))

    if not exam_dates:
        raise ValueError("No exam dates found")

    if start >= exam_dates[0]:
        raise ValueError("Start date must be before the first exam date")

    periods = []

    for end in exam_dates:
        periods.append({
            "start": start,
            "end": end
        })

        start = end

    return periods

# Xác định các giai đoạn được phép học từng học phần
def get_available_periods(courses, periods):

    Ti = {}

    for course in courses:

        code = course["code"]

        Ti[code] = []

        for t, period in enumerate(periods):

            if period["end"] <= course["date_exam"]:

                Ti[code].append(t)

    return Ti

# Xác định quỹ thời gian khả dụng trong từng giai đoạn
def create_time_budget(periods, available_hours):

    if len(periods) != len(available_hours):
        raise ValueError("Length of periods and available_hours must match")

    H = {}

    for t, period in enumerate(periods):

        duration = (
            period["end"] - period["start"]
        ).total_seconds() / 3600

        hours = available_hours[t]

        if not 0 <= hours <= duration:
            raise ValueError("Invalid available hours for period {}".format(t))

        H[t] = hours

    return H

# Khởi tạo mô hình tối ưu
def create_model():

    model = gp.Model("GPA_Optimization")

    return model

# Khai báo biến phân bổ thời gian học
def create_study_variables(model, courses, periods):

    I = [course["code"] for course in courses] # Xây dựng danh sách học phần

    T = list(range(len(periods))) #Xây dựng danh sách các giai đoạn

    x = model.addVars(
        I,
        T,
        lb=0, #lowerbound = 0
        vtype=GRB.CONTINUOUS, #biến liên tục nhận giá trị thực
        name="x"
    )

    return x

# Khai báo biến tổng thời gian học từng học phần
def create_total_study_variables(model, courses, Ti, H):

    I = [course["code"] for course in courses]

    max_hours = {}

    for i in I:

        max_hours[i] = sum(H[t] for t in Ti[i])

    total_x = model.addVars(
        I,
        lb=0, #lowerbound = 0
        ub=max_hours, #upperbound
        vtype=GRB.CONTINUOUS,
        name="total_x"
    )

    return total_x

# Ràng buộc tổng thời gian học
def add_total_study_constraints(model, courses, x, total_x, Ti):

    for course in courses:

        i = course["code"]

        model.addConstr(
            total_x[i] == gp.quicksum(
                x[i, t] for t in Ti[i]
            ),
            name=f"total_study_{i}"
        )

# Khai báo biến điểm thi cuối kỳ
def create_final_score_variables(model, courses):

    I = [course["code"] for course in courses]

    final = model.addVars(
        I,
        lb=0,
        ub=10,
        vtype=GRB.CONTINUOUS,
        name="final"
    )

    return final

# Ràng buộc điểm thi cuối kỳ
def add_final_score_constraints(model, courses, total_x, final):

    for course in courses:

        i = course["code"]
        a = course["a"]
        k = course["k"]

        if not 0 <= a < 1:
            raise ValueError("Invalid a")

        if k <= 0:
            raise ValueError("Invalid k")

        model.addGenConstrNL(
            final[i],
            learning_formula(total_x[i], a, k, nlfunc.exp),
            name=f"final_score_{i}"
        )

# Khai báo biến điểm tổng kết học phần
def create_course_score_variables(model, courses):

    I = [course["code"] for course in courses]

    score = model.addVars(
        I,
        lb = 0,
        ub = 10, 
        vtype = GRB.CONTINUOUS,
        name = "score"
    )

    return score

# Ràng buộc điểm tổng kết học phần
def add_course_score_constraints(model, courses, final, score):

    for course in courses:

        i = course["code"]

        attendance = course["attendance"]
        middle = course["middle"]

        a_weight = course["a_weight"]
        m_weight = course["m_weight"]

        if not 0 <= attendance <= 10:
            raise ValueError("Invalid attendance score")

        if not 0 <= middle <= 10:
            raise ValueError("Invalid middle score")

        if a_weight < 0 or m_weight < 0:
            raise ValueError("Weights must be non-negative")

        if a_weight + m_weight > 1:
            raise ValueError("Total weights must not exceed 1")

        model.addConstr(
            score[i] == score_formula(
                attendance, middle, final[i], a_weight, m_weight
            ),
            name=f"course_score_{i}"
        )

# Khai báo biến nhị phân lựa chọn mức điểm
def create_grade_variables(model, courses):

    I = [course["code"] for course in courses]

    J = list(GRADES.keys())

    z = model.addVars(
        I,
        J,
        vtype=GRB.BINARY,
        name="z"
    )

    return z

# Ràng buộc mỗi học phần chỉ nhận một mức điểm
def add_one_grade_constraints(model, courses, z):

    J = list(GRADES.keys())

    for course in courses:

        i = course["code"]

        model.addConstr(
            gp.quicksum(z[i, j] for j in J) == 1,
            name=f"one_grade_{i}"
        )

# Ràng buộc liên kết điểm tổng kết với mức điểm chữ
def add_grade_linking_constraints(model, courses, score, z):

    BIG_M = 10

    for course in courses:

        i = course["code"]

        for j, (L, U, g) in GRADES.items():

            model.addConstr(
                score[i] >= L - BIG_M * (1 - z[i, j]),
                name=f"grade_lower_{i}_{j}"
            )

            model.addConstr(
                score[i] <= U + BIG_M * (1 - z[i, j]),
                name=f"grade_upper_{i}_{j}"
            )

# Ràng buộc quỹ thời gian học trong từng giai đoạn
def add_time_budget_constraints(model, courses, periods, x, H):

    I = [course["code"] for course in courses]

    T = list(range(len(periods)))

    for t in T:

        model.addConstr(
            gp.quicksum(x[i, t] for i in I) <= H[t],
            name=f"time_budget_{t}"
        )

# Ràng buộc không học sau thời điểm thi
def add_exam_deadline_constraints(model, courses, periods, x, Ti):

    T = list(range(len(periods)))

    for course in courses:

        i = course["code"]

        for t in T:

            if t not in Ti[i]:

                model.addConstr(
                    x[i, t] == 0,
                    name=f"exam_deadline_{i}_{t}"
                )

# Ràng buộc qua môn
def add_pass_score_constraints(model, courses, score):

    for course in courses:

        i = course["code"]

        pass_score = course["pass_score"]

        if not 0 <= pass_score <= 10:
            raise ValueError("Invalid pass score")

        model.addConstr(
            score[i] >= pass_score,
            name=f"pass_score_{i}"
        )

# Xây dựng hàm mục tiêu tối đa hóa GPA
def set_objective(model, courses, z):

    objective = gp.quicksum(
        course["credits"] * GRADES[j][2] * z[course["code"], j]

        for course in courses
        for j in GRADES
    )

    model.setObjective(
        objective,
        GRB.MAXIMIZE
    )

# Giải bài toán tối ưu GPA
def solve(courses, start_date, available_hours):

    # 1. Chuẩn bị dữ liệu
    periods = create_periods(courses, start_date)

    Ti = get_available_periods(courses, periods)

    H = create_time_budget(periods, available_hours)

    # 2. Khởi tạo mô hình
    model = create_model()

    # 3. Khai báo các biến
    x = create_study_variables(model, courses, periods)

    total_x = create_total_study_variables(model, courses, Ti, H)

    final = create_final_score_variables(model, courses)

    score = create_course_score_variables(model, courses)

    z = create_grade_variables(model, courses)

    # 4. Thêm các ràng buộc

    # Ràng buộc tổng thời gian học
    add_total_study_constraints(
        model, courses, x, total_x, Ti
    )

    # Ràng buộc điểm thi cuối kỳ
    add_final_score_constraints(
        model, courses, total_x, final
    )

    # Ràng buộc điểm tổng kết
    add_course_score_constraints(
        model, courses, final, score
    )

    # Ràng buộc mỗi học phần nhận một mức điểm
    add_one_grade_constraints(
        model, courses, z
    )

    # Ràng buộc Big-M
    add_grade_linking_constraints(
        model, courses, score, z
    )

    # Ràng buộc quỹ thời gian khả dụng
    add_time_budget_constraints(
        model, courses, periods, x, H
    )

    # Ràng buộc thời hạn thi
    add_exam_deadline_constraints(
        model, courses, periods, x, Ti
    )

    # Ràng buộc qua môn
    add_pass_score_constraints(
        model, courses, score
    )

    # 5. Thiết lập hàm mục tiêu
    set_objective(model, courses, z)

    # 6. Giải bài toán
    model.optimize()

    # 7. Trả về kết quả
    return {
        "model": model,
        "periods": periods,
        "Ti": Ti,
        "H": H,
        "x": x,
        "total_x": total_x,
        "final": final,
        "score": score,
        "z": z
    }

# Kiểm tra trạng thái nghiệm
def check_solution(model):

    if model.Status == GRB.OPTIMAL:
        print("Optimal solution found")
        return True

    if model.Status == GRB.INFEASIBLE:
        print("No feasible solution")
        return False

    if model.SolCount > 0:
        print("Feasible solution found")
        return True

    print("No solution found")
    return False


# Trích xuất kết quả tối ưu
def extract_results(courses, result):

    model = result["model"]

    if not check_solution(model):
        return None

    periods = result["periods"]
    x = result["x"]
    total_x = result["total_x"]
    final = result["final"]
    score = result["score"]
    z = result["z"]

    course_results = []

    for course in courses:

        i = course["code"]

        # Xác định mức điểm được chọn
        for j in GRADES:

            if z[i, j].X > 0.5:

                grade = j
                gpa = GRADES[j][2]

                break

        # Thời gian học từng giai đoạn
        study_hours = {}

        for t in range(len(periods)):

            study_hours[t] = x[i, t].X

        course_results.append({
            "code": i,
            "name": course["name"],
            "credits": course["credits"],
            "total_hours": total_x[i].X,
            "final_score": final[i].X,
            "course_score": score[i].X,
            "grade": grade,
            "gpa": gpa,
            "study_hours": study_hours
        })

    total_credits = sum(
        course["credits"] for course in courses
    )

    semester_gpa = model.ObjVal / total_credits

    return {
        "status": model.Status,
        "is_optimal": model.Status == GRB.OPTIMAL,
        "semester_gpa": semester_gpa,
        "total_credits": total_credits,
        "courses": course_results,
        "periods": periods
    }