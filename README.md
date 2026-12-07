# GPA Study Planner · Streamlit UI

Giao diện tiếng Việt cho backend tối ưu GPA hiện có. Lớp giao diện **chỉ gọi** `create_study_plan()` trong `planner.py`, không tự xây dựng lại mô hình, không thay thế Gurobi và không chia biến thời gian thành block rời rạc.

## 1. Cài vào dự án hiện có (Windows)

Giải nén **nội dung** ZIP vào `D:\GPA_optimization` (không tạo thêm một thư mục con). Sao lưu `app.py`, `README.md`, `requirements.txt`, `.gitignore` và `.streamlit/config.toml` cũ nếu có; nếu `.gitignore` hoặc cấu hình đã có, hợp nhất các dòng thay vì làm mất cài đặt cũ. Không ghi đè các module backend đã chạy thành công.

```text
GPA_optimization/
├── optimizer_gpa.py       # GIỮ NGUYÊN
├── validator.py           # GIỮ NGUYÊN
├── baseline.py            # GIỮ NGUYÊN
├── sensitivity.py         # GIỮ NGUYÊN
├── time_budget.py         # GIỮ NGUYÊN
├── scheduler.py           # GIỮ NGUYÊN
├── planner.py             # GIỮ NGUYÊN
├── test_optimizer.py      # GIỮ NGUYÊN, có dữ liệu cá nhân
├── test_time_budget.py    # GIỮ NGUYÊN
├── app.py                 # mới
├── ui_helpers.py          # mới
├── test_ui_helpers.py     # mới
├── test_ui_integration.py # mới
├── requirements.txt
├── README.md
├── .gitignore
└── .streamlit/config.toml
```

Trên VS Code, mở PowerShell ở thư mục dự án. Nếu Python đã chạy Gurobi thành công, giữ nguyên môi trường Python đó và chỉ cài UI:

```powershell
cd D:\GPA_optimization
python -m pip install "streamlit>=1.40,<2" "streamlit-calendar>=1.2,<2" "pandas>=2,<4" "plotly>=5.20,<7"
python -m unittest -v test_ui_helpers
python -m streamlit run app.py
```

Nếu `python` trong PATH không phải Python 3.11 đang chạy bộ giải của bạn, dùng đường dẫn Python tương ứng, ví dụ:

```powershell
& 'C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe' -m pip install "streamlit>=1.40,<2" "streamlit-calendar>=1.2,<2" "pandas>=2,<4" "plotly>=5.20,<7"
& 'C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe' -m streamlit run app.py
```

Cài môi trường mới từ đầu: `python -m pip install -r requirements.txt`. Bạn cần tự cấu hình giấy phép Gurobi hợp lệ và phiên bản hỗ trợ `nlfunc` / `addGenConstrNL`. Không gửi giấy phép hoặc token cho người khác. Cấu hình đi kèm bind localhost; mở `http://localhost:8501` trong trình duyệt. Dừng server bằng Ctrl+C.

## 2. Sử dụng ứng dụng

1. Tab **Học phần**: nhập mã, tên, tín chỉ, điểm chuyên cần, điểm giữa kỳ, trọng số hai phần, ngày giờ thi, thời lượng thi (phút), a, k và điểm qua môn. Trọng số cuối kỳ là phần còn lại; giao diện hiển thị tỷ lệ tính được. Ngày giờ dạng `YYYY-MM-DD HH:MM` hoặc `DD/MM/YYYY HH:MM`, theo giờ Việt Nam. Thêm/xóa hàng trực tiếp trong bảng.
2. Tab **Lịch bận**: chọn ngày thuộc tuần cần xem, chọn `Lặp hằng tuần` hoặc `Chỉ ngày được chọn`, đặt tên, giữ chuột trái và kéo trên các ô giờ. Khoảng kéo là BẬN, không phải rảnh. Chạm/click sự kiện rồi bấm nút xóa, hoặc chọn nhiều mục ở danh sách bên dưới và xóa. Để nhập khoảng qua nửa đêm chính xác, dùng form thêm lịch bận. Ví dụ `21:00–08:00` là từ tối ngày đã chọn tới sáng hôm sau. Khoảng lặp phải ngắn hơn 24h; chia lịch dài thành các khoảng. Khoảng riêng theo ngày có thể dài nhiều ngày. Giờ ngủ, nghỉ, ăn, đi lại cần được nhập vào lịch bận; thời lượng dự thi được tự động bổ sung. Các ca thi bị trùng được báo lỗi.
3. Tab **Tối ưu & lịch học**: bật phân tích độ nhạy nếu cần rồi bấm `Tìm lịch học tối ưu`. Xem GPA dự báo, trạng thái tối ưu/khả thi, điểm từng môn, lịch tuần/ngày, bảng phiên học chính xác, so sánh baseline và biểu đồ phân tích độ nhạy. Nếu sửa đầu vào, kết quả cũ được ẩn bằng dấu vân tay SHA-256 của đầu vào chuẩn hóa. Không chạy tự động trên mỗi lần sửa.
4. Tab **Bản lưu**: tải JSON đầu vào hoặc JSON đầy đủ gồm kế hoạch. Nút `Lưu trên máy` ghi atomically vào `.gpa_private/saved_plan.json` trên máy chạy Streamlit. Nạp lại bằng sidebar hoặc tải JSON lên. Các bản kế hoạch nhập lại hiển thị dưới nhãn **lịch sử**, không coi là nghiệm mới đã được kiểm chứng. Mở tab tối ưu và chạy lại nếu muốn xác minh. Session State giữ bản nháp qua rerun; tải lại trang / khởi động lại server có thể mất session chưa lưu.

Calendar sử dụng một trục UTC *giả lập giờ tường Việt Nam* (`timeZone='UTC'` và các ISO naive); callback `Z` được đọc theo tọa độ giờ tường này, không cộng thêm 7 giờ. JSON có nhãn `Asia/Ho_Chi_Minh`; ISO có offset nhập từ ngoài được chuẩn hóa về UTC+7. Không dùng trục calendar này để diễn giải timestamp UTC thực. Chọn UI theo 15 phút nhưng input thủ công đến phút; kết quả solver được bảo toàn giây/microsecond trong JSON và bảng. FullCalendar có thể làm tròn phần hiển thị.

## 3. Kiểm thử

### Unit tests (đã chạy trong môi trường tạo gói)

```powershell
python -m unittest -v test_ui_helpers
python -m py_compile app.py ui_helpers.py test_ui_helpers.py test_ui_integration.py
```

9 test đã qua: adapter/chữ ký planner (mock chỉ để kiểm tra gọi hàm, không mô phỏng giải toán), múi giờ, lịch qua nửa đêm, lịch riêng nhiều ngày, dữ liệu không hợp lệ, mã trùng/lịch thi trùng, JSON và chống kết quả cũ, lưu cục bộ, giữ thời gian chính xác. Tất cả bốn file Python biên dịch cú pháp thành công.

### Test thật với backend của bạn (chạy trên máy bạn)

Tải file `private_gpa_inputs.json` riêng từ cuộc trò chuyện vào thư mục dự án, **không commit file này**. File dùng 6 học phần và 18 tín chỉ bạn cung cấp. Trọng số 20/20/60, a=0.5, k=0.03, điểm qua môn 4, ca thi 120 phút, và lịch bận mẫu 11–19h, 21–08h được giữ làm giả định của bài test trước. Không coi đây là lịch bận/ca thi chính thức.

```powershell
python test_ui_integration.py private_gpa_inputs.json --expected-gpa 3.4833 --expected-hours 139.5
```

Kỳ vọng `Integration PASSED | GPA: 3.4833 | Available hours: 139.50` nếu backend và dữ liệu giống lần chạy đã xác nhận. Script gọi planner thật, xác nhận trạng thái tối ưu, hai validator, phiên học nằm trong khoảng rảnh và trước giờ thi, và JSON roundtrip. Nếu muốn chạy độ nhạy thêm `--sensitivity`.

Trong giao diện, nạp JSON này qua sidebar, xem lịch bận, tối ưu, xuất kế hoạch, sửa thử một điểm số để xác nhận kết quả bị ẩn, sau đó nhập lại bản lưu để xác nhận nhãn lịch sử. Thử kéo chọn một khoảng bận và xóa; thử lịch ngủ qua nửa đêm. Đây là checklist kiểm thử trình duyệt còn phải thực hiện.

**Giới hạn kiểm thử của gói:** không truy cập được thư mục Windows chứa backend mới nhất; bản code `optimizer_gpa` đã dán trước đây được đọc và đối chiếu chữ ký `create_course`, còn `planner`, `validator`, `scheduler`, `time_budget`, `baseline`, `sensitivity` được đối chiếu từ code đã trao đổi trong cuộc trò chuyện. File ZIP UI cũ được nhận diện là dùng API backend khác; không tái sử dụng nó. Môi trường tạo gói không có Streamlit, streamlit-calendar hoặc Gurobi, cài pip không thành công. Vì vậy chưa chạy được UI trong trình duyệt hoặc bài test tích hợp Gurobi thực tế. Quỹ thời gian 139.5h của fixture được kiểm tra độc lập từ các khoảng bận và ca thi. Không có cam kết triển khai/kiểm thử end-to-end đã thành công.

## 4. Lưu ý mô hình và triển khai

- Phần lõi giữ nguyên: dự báo không xét lãng quên, fatigue, kiến thức mới/cũ; lịch có thể dồn môn và phiên rất ngắn. Không làm tròn phiên trong dữ liệu xuất. GPA là dự báo theo các giả định, không phải bảo đảm điểm thi.
- Giới hạn UI: 366 ngày mỗi kế hoạch; đầu vào ngày giờ đến phút; số tín chỉ nguyên dương. Phân tích độ nhạy của backend thử tăng quỹ thời gian tới 140%; nếu vượt thời lượng vật lý một giai đoạn, UI báo lỗi trước và đề nghị tắt tùy chọn. Trường hợp lịch bận thật giới hạn giờ khả dụng, các kịch bản tăng giờ chỉ là giả định.
- GitHub dùng lưu source code, không chạy Gurobi bằng GitHub Pages. Máy chủ Python riêng cần giấy phép hợp lệ và bảo mật truy cập. File `.streamlit/config.toml` hiện bind `127.0.0.1` có chủ ý, không deploy công khai. Local storage là chế độ một người dùng; không dùng chung giữa nhiều người dùng. Để chuyển máy, dùng JSON export/import.
- `.gitignore` ngăn file riêng tư mới bị thêm nhầm, **không xóa file đã được Git track**. Kiểm tra `git status` trước khi commit; tránh đưa `test_optimizer.py` (chứa điểm cá nhân), JSON, lịch thi thực, dữ liệu ở `data/`, secrets hoặc license vào repo. Nếu từng commit dữ liệu, cần xử lý lịch sử Git và quyền truy cập riêng.

Tài liệu API: https://github.com/im-perativa/streamlit-calendar ; https://docs.streamlit.io/develop/api-reference/data/st.data_editor .
