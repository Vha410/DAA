# BÀI TẬP LỚN: PHÂN TÍCH VÀ THIẾT KẾ THUẬT TOÁN (DAA)

## Tổng quan dự án
Dự án này tập trung vào việc nghiên cứu, cài đặt và phân tích các thuật toán tối ưu hóa nhằm giải quyết tự động các trò chơi câu đố logic (Logic Puzzles). Các trò chơi được tích hợp trong dự án bao gồm **MineSweeper**, **Nonograms**, và **Slitherlink**. 

Nhóm không chỉ áp dụng các thuật toán cơ bản (như Quay lui - Backtracking) mà còn đi sâu vào việc xây dựng mô hình hệ phương trình Bài toán thỏa mãn ràng buộc (CSP), phân tách đồ thị (Connected Components) và các phương pháp Heuristic xác suất để đạt được tỷ lệ giải thành công tối ưu nhất. Dự án cũng đi kèm với một giao diện Web trực quan để người dùng tương tác và theo dõi quá trình giải đố của máy tính.

## Thông tin nhóm sinh viên
* **Học phần:** Thiết kế và đánh giá thuật toán (DAA)
* **Giảng viên hướng dẫn:** PGS.TS. Nguyễn Hồng Minh
* **Thành viên thực hiện:**
  * Nguyễn Thị Lan Anh - 23001826
  * Vũ Thị Hà - 23001866
  * Nguyễn Thị Huyền Linh - 23001899

## Cấu trúc thư mục
Dự án được viết chủ yếu bằng Python (xử lý thuật toán lõi) kết hợp với HTML/CSS cho giao diện Front-end.

* `main_app.py`: File chạy chính (Main entry point) của ứng dụng web Flask/FastAPI, dùng để khởi tạo server và kết nối giao diện với các bộ giải (solvers).
* `MineSweeper/`: Thư mục chứa mã nguồn bộ giải trò chơi Dò mìn (MineSweeper Solver). Bao gồm việc triển khai mô hình CSP, chia nhỏ tập con liên kết (Coupled Subsets CSP) và tính toán xác suất (Probability Heuristics).
* `Nonograms/`: Thư mục chứa thuật toán giải trò chơi Nonograms.
* `Slitherlink/`: Thư mục chứa thuật toán giải trò chơi Slitherlink.
* `templates/`: Chứa các file giao diện HTML của ứng dụng web.
* `static/ images/`: Chứa các tài nguyên tĩnh như CSS, hình ảnh minh họa và assets cho giao diện.
* `debug_cells/`: Thư mục chứa các script hỗ trợ in log, gỡ lỗi (debug) cấu hình bảng và kiểm tra tính đúng đắn của từng bước giải.

## Các kỹ thuật & Thuật toán triển khai nổi bật
Đặc biệt đối với module **MineSweeper**, nhóm đã triển khai hệ thống giải quyết đa tầng để khắc phục hiện tượng bùng nổ tổ hợp:
1. **Bài toán thỏa mãn ràng buộc (CSP):** Mô hình hóa các ô trên bảng thành biến nhị phân $\{0, 1\}$ và thiết lập hệ phương trình tuyến tính dựa trên các con số hiển thị. Nhận diện nhanh các trường hợp cơ bản (Tất cả lân cận an toàn - AFN, Tất cả lân cận là mìn - AMN).
2. **Coupled Subsets / Connected Components:** Rút gọn và chia nhỏ hệ phương trình thành các đồ thị liên thông độc lập để chạy thuật toán quay lui (Backtracking) nhằm tìm TẤT CẢ các tập nghiệm hợp lệ mà không bị tràn bộ nhớ.
3. **Heuristics Xác suất & Nước đi đầu tiên:** Tối ưu hóa phán đoán (guessing) dựa trên xác suất nghiệm CSP và áp dụng chiến lược mở màn từ góc bảng (First Move Strategy) để tối đa hóa hiệu ứng lan truyền (domino) của các ô số 0.

## Hướng dẫn cài đặt và sử dụng
**Bước 1:** Clone kho lưu trữ về máy cá nhân
```bash
git clone https://github.com/Vha410/DAA.git
cd DAA
```
**Bước 2:** Cài đặt các thư viện Python yêu cầu (ví dụ: Flask, numpy, python-constraint...)
**Bước 3:** Khởi chạy ứng dụng Web
```bash
python main_app.py
```
Sau đó, mở trình duyệt và truy cập vào đường dẫn `http://localhost:5000` (hoặc cổng tương ứng) để sử dụng giao diện giải đố.
```
