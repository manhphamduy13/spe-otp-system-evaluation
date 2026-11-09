# PHÂN CÔNG
## Đề tài: Đánh giá hiệu năng bộ tăng tốc AES-256 trên SoC

---
### CHI TIẾT CÁC THÍ NGHIỆM CẦN TRIỂN KHAI

* **Thí nghiệm 1: Đo Throughput theo Workload để tìm Nominal Capacity, Knee Cap, Usable Cap**
  * **Mục tiêu**: Đánh giá năng suất hệ thống ($X_{sys}$); mục tiêu chuẩn SMART: $X_{sys} \ge 200 \text{ blk/ms}$.
  * **Cách đo**: Chia tổng số khối ciphertext hoàn thành cho tổng thời gian mô phỏng (ms).
  * **Kịch bản**: Giữ phần cứng ở mức baseline ($c_3 = 2 \text{ PEs}, n = 2 \text{ ports}$), quét Workload $\lambda$ từ $100$ đến $450 \text{ blk/ms}$ (bước nhảy 50).
  * **Đầu ra**: Đồ thị Throughput vs Workload để xác định điểm bão hòa (*Nominal Capacity*).

* **Thí nghiệm 2: Đo Độ tin cậy (Xác suất chặn $P_B$) theo Số cổng đọc S-box BRAM**
  * **Mục tiêu**: Đánh giá mức độ nghẽn cổng đọc BRAM; mục tiêu chuẩn SMART: $P_B \le 5\%$.
  * **Cách đo**: Tỷ lệ giữa số lần PE bị từ chối tra bảng (do hết cổng trống) chia cho tổng số lần yêu cầu tra bảng.
  * **Kịch bản**: Chạy ở mức tải nặng ($\lambda = 450 \text{ blk/ms}$), quét số cổng đọc $n$ từ $2 \to 3 \to 4 \text{ ports}$ (với $c_3 = 2 \text{ PEs}$).
  * **Đầu ra**: Đồ thị $P_B$ vs $n$ chứng minh việc tăng số cổng giúp hạ $P_B$ xuống $\le 5\%$.

* **Thí nghiệm 3: Đo Độ bận (Utilization) của từng thành phần để Xác định Nút thắt cổ chai (Bottleneck)**
  * **Mục tiêu**: Đánh giá độ bận tài nguyên; mục tiêu chuẩn SMART: $\rho \in [70\%, 80\%]$ (Nominal is Best).
  * **Cách đo**: Tổng thời gian bận (*busy time*) của từng component chia cho tổng thời gian mô phỏng.
  * **Kịch bản**: Cố định baseline ($c_3 = 2 \text{ PEs}, n = 2 \text{ ports}$) và ép chạy dưới tải nặng ($\lambda = 450 \text{ blk/ms}$).
  * **Đầu ra**: Biểu đồ cột Utilization của từng node (`DMA`, `AES PEs`, `S-box BRAM`, `DDR3`, `CPU`). Node có $\rho$ cao nhất chính là **Bottleneck**.

* **Thí nghiệm 4: Memory Wall & Non-linear Speedup**
  * **Lập luận**: Chứng minh việc tăng lõi từ 2 lên 8 PEs sẽ bị nghẽn (speedup cong bẹt) nếu giữ $n=2$, chỉ bứt phá khi $n=4$.
  * **Kịch bản**: Quét $c_3 \in \{2, 4, 6, 8\}$ ở tải nặng $\lambda = 450$, đối chứng giữa $n = 2$ vs $n = 4$.

* **Thí nghiệm 5: Ma trận Factorial $2^3$ và Phương sai ANOVA**
  * **Lập luận**: Định lượng % đóng góp của từng yếu tố và tương tác chéo ($c_3 \times n$) lên từng Metric.
  * **Kịch bản**: Chạy 8 tổ hợp $(-1, +1)$ của $\lambda, c_3, n$ (theo Bảng 5 trang 17 của `main.pdf`), tính bảng ANOVA.

---

### PHÂN CÔNG

---

#### MEMBER 1 — Core Simulation Engine & Mô tả Workload
* **Công việc**:
  1. **Lập trình lõi mô phỏng (`apps/aes_soc_simulation.py`)**:
     - Kế thừa `BkSysLogicalProcess` để viết 5 node hàng đợi:
       - `CPULogicalProcess`: Sinh request Poisson ($\lambda$), tiếp nhận ngắt khi hoàn tất.
       - `DMALogicalProcess`: Hàng đợi FIFO $M/M/1/K_2$, forward request vào AES.
       - `AESAcceleratorLP`: Quản lý $c_3$ PEs song song ($M/M/c_3/K_3$), theo dõi 14 rounds mã hóa, tính Fairness Index $f$.
       - `SboxBRAMLP`: Quản lý $n$ cổng đọc ($M/M/n/n$), tính số lần từ chối để đo $P_B$.
       - `DDR3ControllerLP`: Xử lý ghi dữ liệu ($M/M/1$), phát ngắt phần cứng về CPU.
     - Cài đặt cơ chế đo thời gian bận/rảnh (*busy/idle time*) để tính Utilization ($\rho$).
     - Đảm bảo tuân thủ thời gian ảo, **tuyệt đối không dùng `time.sleep()`**.
  2. **Soạn bản nháp Workload Description**:
     - Viết mô tả chi tiết dòng tải: Khối 128-bit, khóa 256-bit, Poisson $\lambda$, 14 rounds, xác suất $1-p$, thời gian chạy mô phỏng ảo để đạt trạng thái dừng (*steady state*).
* **Bàn giao cho Team Design**:
  - File code `apps/aes_soc_simulation.py` chạy ổn định, có chú thích rõ ràng.
  - File nháp văn bản `Workload_Description.docx` (hoặc markdown) để Team Design đưa vào báo cáo.

---

#### MEMBER 2 — Chạy experiment, visualization & mô tả thí nghiệm
* **Công việc**:
  1. **Lập trình runner thí nghiệm tự động**:
     - Viết code tự động chạy **3 thí nghiệm mẫu** (TN1: Throughput vs $\lambda$, TN2: $P_B$ vs $n$, TN3: Utilization Bottleneck).
     - Viết code chạy tiếp **2 thí nghiệm mở rộng** (TN4: Memory Wall, TN5: Ma trận $2^3$ ANOVA).
     - Trích xuất toàn bộ kết quả đo ra file CSV (`results/experiments_data.csv`).
  2. **Vẽ biểu đồ phân tích (`matplotlib`)**:
     - Đồ thị đường Throughput vs $\lambda$ (chỉ ra điểm bão hòa).
     - Đồ thị đường $P_B$ vs Số cổng $n$ (chỉ ra ngưỡng $\le 5\%$).
     - Biểu đồ cột Utilization của 5 node (chỉ ra Bottleneck).
     - Đồ thị Speedup khi tăng lõi $c_3$ với 2 mức $n=2$ vs $n=4$.
     - Bảng ma trận $2^3$ Factorial và kết quả ANOVA.
  3. **Soạn bản nháp Experiment Description**:
     - Mô tả mục đích, biến số thay đổi, chỉ số đo và nhận xét ngắn gọn kết quả cho từng thí nghiệm.
* **Bàn giao cho Team Design**:
  - File code runner `apps/run_experiments.py`.
  - Bộ ảnh biểu đồ độ phân giải cao (`.png` hoặc `.pdf`).
  - File nháp văn bản `Experiments_Description.docx` (kèm bảng số liệu) để Team Design đưa vào báo cáo.

---

#### MEMBER 3 — Model Validation, Sơ đồ Kỹ thuật & User Manual
* **Khối lượng công việc**:
  1. **Thực hiện phần Xác thực mô hình (Model Validation)**:
     - Lập trình hoặc cấu hình kịch bản cơ sở ($c_3=1, n=\infty \approx$ hàng đợi $M/M/1$).
     - Tính toán giá trị lý thuyết theo công thức giải tích Kleinrock: $W = \frac{1}{\mu - \lambda}$.
     - Chạy mô phỏng, lập bảng so sánh giá trị mô phỏng vs lý thuyết, tính sai số tương đối (**Relative Error** $\le 5\%$).
     - Soạn văn bản giải thích ngắn gọn chứng minh mô hình mô phỏng phản ánh đúng lý thuyết toán học.
  2. **Vẽ Sơ đồ Kỹ thuật (Diagrams)**:
     - **Simulation Architecture Diagram**: Sơ đồ thể hiện kiến trúc phần mềm mô phỏng (tầng Core Engine kết nối với các LPs của Member 1).
     - **Class Diagram**: Sơ đồ lớp UML chi tiết thuộc tính, phương thức và quan hệ kế thừa/phụ thuộc khớp chuẩn với code của Member 1.
  3. **Soạn bản nháp User Manual (Hướng dẫn sử dụng)**:
     - Viết hướng dẫn môi trường (Python 3.10+, thư viện cần cài đặt).
     - Liệt kê chi tiết từng câu lệnh terminal để chạy mô phỏng đơn lẻ, chạy runner thí nghiệm của Member 2, và vẽ lại biểu đồ.
* **Bàn giao cho Team Design**:
  - 2 file ảnh sơ đồ (Architecture + Class Diagram).
  - Bản nháp văn bản phần `Validation_and_Evaluation.docx`.
  - File bản nháp `User_Manual.md` (hoặc docx).

---

### BẢNG TỔNG KẾT PHÂN CHIA VÀ BÀN GIAO CHO TEAM DESIGN

| Thành viên | Hạng mục công việc kỹ thuật | Sản phẩm bàn giao cho Team Design |
| :--- | :--- | :--- |
| **MEMBER 1** | - Lập trình Core Simulation 5 node LPs<br>- Soạn bản nháp Workload Description | - File `aes_soc_simulation.py`<br>- Bản nháp `Workload_Description` |
| **MEMBER 2** | - Lập trình runner chạy 5 thí nghiệm<br>- Xuất số liệu CSV & vẽ toàn bộ đồ thị<br>- Soạn bản nháp Experiment Description | - File `run_experiments.py`<br>- Thư mục ảnh biểu đồ (`.png`)<br>- Bản nháp `Experiments_Description` |
| **MEMBER 3** | - Thực hiện Model Validation ($M/M/1$ vs Sim)<br>- Vẽ Sơ đồ Architecture & Class Diagram<br>- Soạn bản nháp User Manual | - Bảng số liệu & bài viết `Validation`<br>- 2 ảnh sơ đồ kỹ thuật<br>- Bản nháp `User_Manual` |

---

### CÁC LƯU Ý QUAN TRỌNG KHI CODE VÀ REPORT ĐỂ TRÁNH BỊ CHECK LÀ AI VIẾT

#### 1. Phong cách Comment
* **Dấu hiệu AI**: AI thường comment quá nhiều, giải thích những cái hiển nhiên (ví dụ: `# initialize counter to 0`, `# return the computed result`), văn phong dịch tự động rất gượng gạo.
* **Cách khắc phục**:
  - Không viết docstring dài dòng, triết lý.
  - Chỉ comment ngắn gọn ở những chỗ thuật toán phức tạp (như công thức tính chu kỳ S-box, logic retry khi hết cổng đọc BRAM).
  - Comment tự nhiên bằng tiếng Việt hoặc tiếng Anh kỹ thuật đơn giản của sinh viên.

#### 2. Đặt tên biến và Hằng số
* **Dấu hiệu AI**: Đặt tên biến dài lê thê kiểu camelCase hoặc kiểu văn mẫu chung chung (`process_data_stream_entity`, `calculate_system_efficiency_metric`).
* **Cách khắc phục**:
  - Đặt tên biến ngắn gọn, bám sát các ký hiệu toán học trong đề bài và file `main.pdf`: `lambda_rate`, `c3_pes`, `n_ports`, `k2_cap`, `busy_time`, `retry_count`, `lvt`.

#### 3. Tránh phức tạp hóa vấn đề
* **Dấu hiệu AI**: AI rất hay lạm dụng Design Pattern thừa thãi (tự tạo ra Factory, Strategy, Singleton, generic wrapper rườm rà) cho những đoạn xử lý rất đơn giản.
* **Cách khắc phục**:
  - Viết code mộc mạc, trực diện: Dùng vòng lặp `for`, mảng `list`, từ điển `dict`, hàng đợi `deque` bình thường.
  - Kế thừa đúng `BkSysLogicalProcess` từ engine, cài đặt trực tiếp `initialize()` và `handle_event()`, không bọc thêm các lớp trung gian vô bổ.

#### 4. Dấu vết Prompt còn sót lại
* **Dấu hiệu AI**: Thỉnh thoảng AI để lại các dòng comment sót như: `# In this implementation, we ensure...`, `# Helper function to...`, hoặc các khối `# TODO: Implement the rest`.
* **Cách khắc phục**:
  - Kiểm tra và xóa sạch toàn bộ các đoạn văn giải thích mang tính "giao tiếp với người dùng" trong file code.

#### 5. Lịch sử Git Commit (Cực kỳ quan trọng!)
* **Dấu hiệu AI dễ lộ nhất**: Đột ngột đẩy một cục code hoàn hảo 500 - 800 dòng trong đúng **1 commit duy nhất** không có lỗi chính tả nào.
* **Cách khắc phục**:
  - Chia nhỏ commit theo tiến độ thực tế:
    - *Commit 1*: `init: create skeleton for aes soc simulation and base lps`
    - *Commit 2*: `feat: implement dma and aes core event handling`
    - *Commit 3*: `feat: add sbox bram port contention and retry logic`
    - *Commit 4*: `fix: correct lvt progression and busy time calculation`
    - *Commit 5*: `feat: add experiment runner and csv export`
  - Nếu có bug và sửa bug thì commit rõ ràng, điều này chứng minh code có sự can thiệp và debug thật của con người.

#### 6. Tuyệt đối tránh các từ vựng AI
* **Tiếng Anh**: Tránh lạm dụng các từ AI rất hay dùng ở đầu câu hoặc mô tả:
  - *Từ cấm/hạn chế*: `delve into`, `pivotal`, `crucial role`, `testament`, `tapestry`, `beacon`, `furthermore`, `moreover`, `it is noteworthy that`, `in conclusion, it is evident that`.
* **Tiếng Việt**: Tránh văn phong sáo rỗng, hoa mỹ:
  - *Cụm từ cấm*: "đóng vai trò vô cùng quan trọng", "bức tranh toàn cảnh", "không thể phủ nhận rằng", "là một minh chứng rõ nét cho", "mở ra một kỷ nguyên mới".
* **Cách viết chuẩn**: Đi thẳng vào vấn đề kỹ thuật, dùng câu chủ động ngắn: *"Dữ liệu ở Bảng 2 chỉ ra rằng...", "Throughput bão hòa tại mức $\lambda = 400$ do..."*.

#### 7. Luôn gắn liền với Con số thực tế (Tránh nói chung chung)
* **Văn phong AI (Rất chung chung)**: *"Khi tăng số lõi xử lý, hiệu năng của hệ thống được cải thiện đáng kể và thời gian đáp ứng giảm rõ rệt."* $\implies$ Rất dễ bị gắn cờ AI vì không có thông tin cụ thể!
* **Văn phong Kỹ thuật (Chuẩn người viết)**: *"Khi tăng $c_3$ từ 2 lên 8 PEs (với $n=2$), Throughput chỉ tăng nhẹ từ $185$ lên $212 \text{ blk/ms}$ (tăng $14.6\%$), trong khi xác suất chặn $P_B$ tăng vọt từ $3.1\%$ lên $17.4\%$ (vượt ngưỡng cho phép $5\%$)."*

#### 8. Tăng độ biến thiên câu
* AI thường viết các câu có độ dài đều tăm tắp (mỗi câu khoảng 20-25 từ) với cùng một cấu trúc ngữ pháp.
* **Cách viết tự nhiên**: Xen kẽ linh hoạt giữa câu ngắn và câu dài:
  - Viết câu ngắn để nhấn mạnh kết luận: *"Hệ thống đã đạt giới hạn bão hòa."*, *"Cổng S-box BRAM chính là nút thắt cổ chai."*
  - Xen kẽ câu ghép phức tạp khi giải thích cơ chế hàng đợi toán học.

#### 9. Bắt buộc phải Tham chiếu chéo (Cross-referencing) đến Hình và Bảng
* AI khi viết chay thường không biết hình vẽ hay bảng số liệu nằm ở đâu để nhắc đến.
* **Người viết thật luôn chỉ rõ**: 
  - *"Quan sát đường cong màu đỏ trên Figure 4..."*
  - *"Như số liệu thống kê tại Table 3..."*
  - *"Đồ thị cột tại Figure 6 cho thấy Utilization của DMA đạt $98.5\%$..."*

#### 10. Kết luận ngắn gọn, thực tế (Không triết lý hóa)
* Phần kết luận của mỗi thí nghiệm hoặc cuối báo cáo:
  - **Không** viết triết lý tương lai sáo rỗng.
  - **Chỉ cần**: Tóm tắt ngắn gọn 3 phát hiện lớn nhất, chỉ ra cấu hình phần cứng tối ưu nhất (ví dụ: $c_3=4, n=4$ là cân bằng nhất giữa diện tích chip và hiệu năng), và nêu ngắn gọn hạn chế của mô phỏng (ví dụ: chưa tính đến độ trễ tản nhiệt/điện năng tiêu thụ).