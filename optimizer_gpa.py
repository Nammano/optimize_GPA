import math
from datetime import datetime
import gurobipy as gp
from gurobipy import GRB, nlfunc

# i: học phần
# t: giai đoạn ôn tập
# j: mức điểm quy đổi.
# x[i,t] = x_it (giờ)
# total_x[i] = x_i (giờ).
# a_i: mức kiến thức ban đầu chuẩn hóa
# k_i: hệ số hiệu quả học tập.
# GRADES[j] = (L_j, U_j, g_j): cận dưới, cận trên, điểm hệ 4 của mức j.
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

# ========================================================================
# 1. HÀM DỰ BÁO ĐIỂM VÀ QUY ĐỔI GPA
# ========================================================================

# Công thức học tập dùng chung
# F_i(x_i) = 10[1 - (1 - a_i) exp(-k_i x_i)].
# exp_func cho phép dùng math.exp với số thực hoặc nlfunc.exp với biểu thức Gurobi.
def learning_formula(x, a, k, exp_func):
    return 10 * (1 - (1 - a) * exp_func(-k * x))

# Tính điểm cuối kỳ dự báo từ số giờ học cụ thể.
# Kiểm tra miền xác định: x >= 0, 0 <= a < 1, k > 0.
def final_function(x, a, k):

    if (x < 0):
        raise ValueError("x must be non-negative")

    if not 0 <= a < 1: 
        raise ValueError("a must be in the range [0, 1)")

    if k <= 0: 
        raise ValueError("k must be positive")
    
    return learning_formula(x, a, k, math.exp)

# Công thức điểm tổng kết hệ 10: S_i = alpha_i*A_i + beta_i*M_i + gamma_i*F_i.
# a_weight và m_weight là trọng số chuyên cần và giữa kỳ, không phải tham số a_i.
def score_formula(attendance, middle, final, a_weight, m_weight):

    f_weight = 1 - a_weight - m_weight

    return a_weight * attendance + m_weight * middle + f_weight * final

# Tính điểm tổng kết dự báo bằng số thực.
# Kiểm tra điểm thành phần và trọng số trước khi tính F_i và S_i.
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

# Quy đổi một điểm tổng kết hệ 10 sang (điểm chữ, điểm hệ 4).
# Các khoảng được xét theo [L, U), riêng điểm 10 thuộc A+.
def convert_to_gpa(score):
    if not 0 <= score <= 10:
        raise ValueError("Invalid score")

    if score == 10:
        return "A+", 4.0

    for grade, (L, U, g) in GRADES.items():
        if L <= score < U:
            return grade, g

# ========================================================================
# 2. DỮ LIỆU ĐẦU VÀO VÀ PHÂN CHIA THỜI GIAN
# ========================================================================

# Đóng gói dữ liệu đầu vào của một học phần thành dictionary.
# code là chỉ số i; credits = c_i; attendance = A_i; middle = M_i.
# a_weight = alpha_i; m_weight = beta_i; a = a_i; k = k_i.
# date_exam = d_i; pass_score = P_i (mặc định 4.0, có thể nhập khác).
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

# Chia thời gian ôn tập thành các giai đoạn liên tiếp tại các mốc thi.
# Mỗi phần tử của periods chứa thời điểm bắt đầu và kết thúc.
# Chỉ số t trong Python bắt đầu từ 0, khác cách đánh số 1,...,m trong tài liệu.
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

# Xây dựng T_i: tập các giai đoạn được phép ôn học phần i.
# Chỉ chọn giai đoạn kết thúc không muộn hơn thời điểm thi d_i.
def get_available_periods(courses, periods):

    Ti = {}

    for course in courses:

        code = course["code"]

        Ti[code] = []

        for t, period in enumerate(periods):

            if period["end"] <= course["date_exam"]:

                Ti[code].append(t)

    return Ti

# Xây dựng H[t] = H_t: số giờ ôn tập khả dụng của giai đoạn t.
# Quỹ giờ được cung cấp từ bên ngoài, không tự tính lịch bận tại đây.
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

# ========================================================================
# 3. KHAI BÁO MÔ HÌNH, BIẾN VÀ RÀNG BUỘC LIÊN KẾT
# ========================================================================

# Khởi tạo mô hình Gurobi rỗng để khai báo biến và ràng buộc.
def create_model():

    model = gp.Model("GPA_Optimization")

    return model

# Khai báo x[i,t] = x_it: số giờ học môn i trong giai đoạn t.
# Biến quyết định liên tục, không âm; chưa loại các giai đoạn sau hạn thi tại đây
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

# Khai báo total_x[i] = x_i: tổng số giờ ôn học phần i.
# Cận trên là tổng quỹ giờ của các giai đoạn thuộc T_i.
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

# Liên kết biến tổng giờ và biến phân bổ: x_i = sum_{t thuộc T_i} x_it.
# Chỉ cộng số giờ thuộc các giai đoạn trước hạn thi của môn i.
def add_total_study_constraints(model, courses, x, total_x, Ti):

    for course in courses:

        i = course["code"]

        model.addConstr(
            total_x[i] == gp.quicksum(
                x[i, t] for t in Ti[i]
            ),
            name=f"total_study_{i}"
        )


# Khai báo final[i]: biến phụ biểu diễn F_i(x_i), điểm cuối kỳ dự báo.
# Biến liên tục nằm trong [0, 10], sẽ được liên kết với x_i bằng ràng buộc phi tuyến.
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

# Thiết lập final[i] = F_i(x_i) bằng ràng buộc phi tuyến Gurobi.
# Hàm mũ theo biến thời gian tạo thành phần phi tuyến của mô hình MINLP.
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

# Khai báo score[i]: biến phụ biểu diễn S_i(x_i), điểm tổng kết hệ 10.
# Miền giá trị liên tục [0, 10].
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

# Liên kết điểm tổng kết với điểm thành phần: S_i = alpha_i*A_i + beta_i*M_i + gamma_i*F_i.
# Với final[i] đã là biến phụ, ràng buộc liên kết này tuyến tính.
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

# Khai báo z[i,j] = z_ij: biến nhị phân lựa chọn mức quy đổi j của học phần i.
# z_ij = 1 nếu mức j được chọn; bằng 0 nếu không chọn.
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

# Liên kết điểm tổng kết với mức quy đổi bằng kỹ thuật Big-M.
# Khi z_ij = 1: L_j <= S_i <= U_j; khi z_ij = 0: hai cận được nới lỏng.
# Lưu ý: hai cận ở đây đều đóng, khác quy tắc [L,U) trong convert_to_gpa.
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

# ========================================================================
# 4. RÀNG BUỘC NGUỒN LỰC, HẠN THI VÀ QUA MÔN
# ========================================================================

# Ràng buộc nguồn lực: sum_{i thuộc I} x_it <= H_t với mọi t.
# Tổng thời gian học trong mỗi giai đoạn không vượt quỹ giờ khả dụng.
def add_time_budget_constraints(model, courses, periods, x, H):

    I = [course["code"] for course in courses]

    T = list(range(len(periods)))

    for t in T:

        model.addConstr(
            gp.quicksum(x[i, t] for i in I) <= H[t],
            name=f"time_budget_{t}"
        )

# Ràng buộc hạn thi: x_it = 0 nếu t không thuộc T_i.
# Kết hợp với ràng buộc quỹ giờ, các môn đã thi không nhận thời gian học thêm.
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

# Ràng buộc đạt yêu cầu: S_i(x_i) >= P_i với mọi học phần i.
# Ngưỡng P_i được lấy từ pass_score của từng học phần.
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

# ========================================================================
# 5. HÀM MỤC TIÊU VÀ QUY TRÌNH GIẢI
# ========================================================================

# Tối đa hóa Z = sum_i c_i * sum_j g_j*z_ij.
# Vì tổng số tín chỉ cố định, tối đa hóa Z tương đương tối đa hóa GPA.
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

# Lắp ghép và giải mô hình tối ưu phi tuyến nguyên hỗn hợp (MINLP).
# Đầu vào: danh sách học phần, thời điểm bắt đầu, quỹ giờ theo từng giai đoạn.
# Trả về mô hình và các biến để trích xuất nghiệm sau khi kiểm tra trạng thái.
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

# ========================================================================
# 6. KIỂM TRA VÀ TRÍCH XUẤT NGHIỆM
# ========================================================================

# Kiểm tra trạng thái bộ giải trước khi đọc giá trị nghiệm.
# True có nghĩa là có nghiệm để đọc, không nhất thiết đã chứng minh tối ưu.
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


# Trích xuất giờ học, điểm dự báo, mức quy đổi và GPA từ nghiệm Gurobi.
# Chỉ đọc thuộc tính .X và ObjVal sau khi xác nhận có nghiệm.
# Điểm cuối kỳ và tổng kết là dự báo theo mô hình, không phải điểm thi thực tế.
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