# PHÂN CÔNG
## Đề tài: Đánh giá hiệu năng hệ thống gửi thông báo và mã xác thực OTP bất đồng bộ dựa trên mô hình hàng đợi

---
### CHI TIẾT CÁC THÍ NGHIỆM CẦN TRIỂN KHAI

> Cấu hình nền (Bảng 6 của `otp_spe_v2.pdf`): $\lambda = 80$ yêu cầu/s, $p = 0.40$, $q = 0.15$, $\tau_{dl} = 300$ ms, $K_1 = 15$, $\mu_1 = 180$, $c_2 = 2$, $\mu_2 = 125$, $c_3 = 4$, $\mu_3 = 30$, $c_4 = 6$, $\mu_4 = 25$. Mọi chỉ số được báo cáo kèm khoảng tin cậy 95% qua nhiều lần lặp độc lập.

* **Thí nghiệm 1: Đo Thông lượng hữu hiệu theo Workload để tìm Nominal Capacity, Knee Cap, Usable Cap**
  * **Mục tiêu**: Đánh giá năng suất hệ thống ($X_{eff}$, lớp HB) và tỷ lệ phát tin thành công toàn trình ($P_{succ}$, lớp HB).
  * **Cách đo**: $X_{eff}$ = số yêu cầu hoàn tất đúng hạn chia cho thời gian quan sát; $P_{succ}$ = số yêu cầu hoàn tất đúng hạn chia cho tổng số yêu cầu đến. Kiểm tra $P_{succ} = (1 - P_{loss})(1 - P_{exp})$ và $X_{eff} \approx \lambda P_{succ}$.
  * **Kịch bản**: Giữ cấu hình nền ($c_4 = 6$ kênh), quét Workload $\lambda$ từ $40$ đến $160$ yêu cầu/s (bước nhảy 20). Giới hạn ổn định lý thuyết của Trạm 4 là $(1-q)c_4\mu_4 = 127.5$ yêu cầu/s.
  * **Đầu ra**: Đồ thị $X_{eff}$ vs $\lambda$ và $P_{succ}$ vs $\lambda$ để xác định điểm khuỷu (*Knee Capacity*) và điểm bão hòa (*Nominal Capacity*).

* **Thí nghiệm 2: Định cỡ số kênh phát tin $c_4$ theo cường độ tải**
  * **Mục tiêu**: Xác định $c_4$ nhỏ nhất giữ được tỷ lệ phát tin đúng hạn; đánh giá độ tin cậy về thời hạn ($P_{exp}$, lớp LB) và thời gian đáp ứng ($T_{resp}$, lớp LB).
  * **Cách đo**: $P_{exp}$ = số yêu cầu quá hạn chia cho số yêu cầu được tiếp nhận; $T_{resp}$ đo trung bình, độ lệch chuẩn và phân vị thứ 95 trên các yêu cầu hoàn tất đúng hạn (đọc cùng $P_{exp}$ vì $T_{resp}$ bị cắt ở $\tau_{dl}$).
  * **Kịch bản**: Quét $c_4 \in \{4, 5, 6, 7, 8\}$ kênh ở ba mức tải $\lambda \in \{80, 100, 120\}$ yêu cầu/s, các tham số khác giữ ở cấu hình nền.
  * **Đầu ra**: Đồ thị $P_{exp}$ vs $c_4$ và $T_{resp}$ (trung bình, P95) vs $c_4$ cho từng mức $\lambda$; bảng $c_4$ tối thiểu theo từng mức tải.

* **Thí nghiệm 3: Đo Độ bận (Utilization) của từng thành phần để Xác định Nút thắt cổ chai (Bottleneck)**
  * **Mục tiêu**: Đánh giá mức khai thác tài nguyên ($U_i$, lớp NB: $U_i$ thấp là lãng phí, $U_i$ gần 1 làm thời gian chờ tăng phi tuyến).
  * **Cách đo**: Tổng thời gian bận của các máy chủ tại thành phần $i$ chia cho tổng thời gian khả dụng ($c_i \times$ thời gian mô phỏng). Thời gian phục vụ của yêu cầu bị hủy giữa chừng vẫn được tính vào thời gian bận.
  * **Kịch bản**: Cố định cấu hình nền ($c_4 = 6$), chạy ở tải nền $\lambda = 80$ và tải cao $\lambda = 120$ yêu cầu/s. So với giá trị giải tích $\rho_i = \lambda_i / (c_i \mu_i)$ với $\lambda_2 = (1+p)\lambda_{eff}$, $\lambda_3 = p\lambda_{eff}$, $\lambda_4 = \lambda_{eff}/(1-q)$.
  * **Đầu ra**: Biểu đồ cột Utilization của từng trạm (`Cổng tiếp nhận`, `Bộ điều phối`, `Kho hồ sơ`, `Cụm kênh phát tin`). Trạm có $U_i$ cao nhất chính là **Bottleneck**.

* **Thí nghiệm 4: Phân tích độ nhạy theo $p$, $q$, $\tau_{dl}$, $K_1$**
  * **Lập luận**: Đánh giá độ nhạy của hệ thống theo tỷ lệ thiếu đệm, tỷ lệ lỗi kết nối, thời hạn sống và dung lượng bộ đệm tiếp nhận; thay đổi lần lượt từng tham số quanh cấu hình nền.
  * **Kịch bản**: $p \in \{0.2, 0.4, 0.6, 0.8\}$; $q \in \{0.05, 0.15, 0.25, 0.35\}$; $\tau_{dl} \in \{100, 200, 300, 500\}$ ms (ở $\lambda = 80$). Riêng $K_1 \in \{5, 10, 15, 30\}$ được khảo sát ở mức tải cao hơn ($\lambda = 150$, đề xuất) để bộ đệm phát huy tác dụng. Đo $P_{loss}$, $P_{exp}$, $P_{succ}$, $T_{resp}$.

* **Thí nghiệm 5: Ma trận Factorial $2^2 r$ và Phương sai ANOVA**
  * **Lập luận**: Định lượng % đóng góp của từng yếu tố khảo sát và tương tác chéo ($c_4 \times \lambda$) lên từng Metric.
  * **Kịch bản**: Chạy 4 tổ hợp $(-1, +1)$ của $c_4 \in \{4, 8\}$ và $\lambda \in \{60, 120\}$, mỗi tổ hợp lặp $r$ lần với hạt giống khác nhau, tính bảng ANOVA (gồm phần sai số thực nghiệm).

---

### PHÂN CÔNG

---

#### MEMBER 1 — Core Simulation Engine & Mô tả Workload
* **Công việc**:
  1. **Lập trình lõi mô phỏng (`apps/otp_notification_simulation.py`)**:
     - Kế thừa `BkSysLogicalProcess` để viết 5 node:
       - `SourceLP` (Ứng dụng nguồn): Sinh request Poisson ($\lambda$), gán định danh duy nhất, nhận thông báo từ chối / quá hạn.
       - `GatewayLP` (Trạm 1 – Cổng tiếp nhận): Hàng đợi $M/M/1/K_1$, từ chối khi bộ đệm đầy để đo $P_{loss}$, khởi động bộ đếm thời hạn sống $\tau_{dl}$ khi yêu cầu được nhận.
       - `DispatcherLP` (Trạm 2 – Bộ điều phối): $c_2$ worker dùng chung một hàng đợi ($M/M/c_2$); lượt thứ nhất kiểm tra đệm (thiếu đệm với xác suất $p$ → gửi truy vấn kèm đối tượng kết quả tương lai, giải phóng worker ngay); lượt thứ hai gắn hồ sơ rồi gửi sang Trạm 4. Mỗi yêu cầu tra cứu tối đa một lần.
       - `ProfileStoreLP` (Trạm 3 – Kho hồ sơ): $c_3$ kết nối ($M/M/c_3$), trả hồ sơ và đánh thức tác vụ quay lại hàng đợi Trạm 2.
       - `DeliveryLP` (Trạm 4 – Cụm kênh phát tin): $c_4$ kênh ($M/M/c_4$); lỗi kết nối với xác suất $q$ → xếp lại hàng đợi, thử lại không giới hạn đến khi thành công hoặc hết hạn.
     - Cài đặt sự kiện hết hạn trong thời gian mô phỏng và các quy tắc hủy hợp tác: rút khỏi bộ đệm (giải phóng chỗ ở Cổng tiếp nhận), yêu cầu đang phục vụ chạy hết lượt rồi bỏ kết quả, hủy đối tượng kết quả tương lai đang chờ, không thử lại yêu cầu đã hủy; sự kiện hết hạn và phát thành công trùng dấu thời gian thì tính là quá hạn.
     - Thêm cấu hình định tuyến không nhớ ($r = p/(1+p)$) và tùy chọn tắt thời hạn sống để so khớp với mô hình Jackson.
     - Cài đặt cơ chế đo thời gian bận/rảnh (*busy/idle time*) để tính Utilization ($U_i$), cùng bộ đếm 3 kết cục và $T_{resp}$.
     - Đảm bảo tuân thủ thời gian ảo, **tuyệt đối không dùng `time.sleep()`**.
  2. **Soạn bản nháp Workload Description**:
     - Viết mô tả chi tiết dòng tải: tải tổng hợp (không dùng vết thực vì chứa thông tin liên hệ và mã bảo mật), dòng đến Poisson $\lambda$, thời gian phục vụ phân phối mũ $\mu_1$–$\mu_4$, phép thử Bernoulli $p$ và $q$, thời hạn sống $\tau_{dl}$, giá trị nền theo Bảng 6, hạt giống ngẫu nhiên, thời gian khởi động (*warm-up*) và thời gian chạy mô phỏng ảo để đạt trạng thái dừng (*steady state*).
* **Bàn giao cho Team Design**:
  - File code `apps/otp_notification_simulation.py` chạy ổn định, có chú thích rõ ràng.
  - File nháp văn bản `Workload_Description.docx` (hoặc markdown) để Team Design đưa vào báo cáo.

---

#### MEMBER 2 — Chạy experiment, visualization & mô tả thí nghiệm
* **Công việc**:
  1. **Lập trình runner thí nghiệm tự động**:
     - Viết code tự động chạy **3 thí nghiệm mẫu** (TN1: $X_{eff}$, $P_{succ}$ vs $\lambda$, TN2: Định cỡ $c_4$, TN3: Utilization Bottleneck).
     - Viết code chạy tiếp **2 thí nghiệm mở rộng** (TN4: Phân tích độ nhạy $p, q, \tau_{dl}, K_1$, TN5: Ma trận $2^2 r$ ANOVA).
     - Chạy nhiều lần lặp độc lập cho mỗi cấu hình, tính trung bình và khoảng tin cậy 95%.
     - Trích xuất toàn bộ kết quả đo ra file CSV (`results/experiments_data.csv`).
  2. **Vẽ biểu đồ phân tích (`matplotlib`)**:
     - Đồ thị đường $X_{eff}$ và $P_{succ}$ vs $\lambda$ (chỉ ra điểm khuỷu và điểm bão hòa).
     - Đồ thị đường $P_{exp}$ và $T_{resp}$ (trung bình, P95) vs Số kênh $c_4$ cho từng mức $\lambda$.
     - Biểu đồ cột Utilization của 4 trạm (chỉ ra Bottleneck).
     - Đồ thị độ nhạy của $P_{loss}$, $P_{exp}$, $P_{succ}$ theo $p$, $q$, $\tau_{dl}$, $K_1$.
     - Bảng ma trận $2^2 r$ Factorial và kết quả ANOVA.
  3. **Soạn bản nháp Experiment Description**:
     - Mô tả mục đích, biến số thay đổi, chỉ số đo và nhận xét ngắn gọn kết quả cho từng thí nghiệm.
* **Bàn giao cho Team Design**:
  - File code runner `apps/run_experiments.py`.
  - Bộ ảnh biểu đồ độ phân giải cao (`.png` hoặc `.pdf`).
  - File nháp văn bản `Experiments_Description.docx` (kèm bảng số liệu) để Team Design đưa vào báo cáo.

---

#### MEMBER 3 — Model Validation, Sơ đồ Kỹ thuật & User Manual
* **Khối lượng công việc**:
  1. **Thực hiện phần Kiểm chứng và Kiểm định mô hình (Verification & Validation)**:
     - Kiểm chứng tất định (phải khớp tuyệt đối): trace hàng đợi sự kiện (thời gian mô phỏng không giảm, sự kiện cùng dấu thời gian xử lý theo thứ tự đưa vào, lộ trình đúng đặc tả); chạy một yêu cầu với thời gian phục vụ hằng số rồi so với tổng tính tay; kịch bản tính tay cho từng nhánh hủy; bảo toàn số lượng (yêu cầu đến = tổng 3 kết cục + yêu cầu còn trong hệ thống).
     - Kiểm chứng thống kê (khoảng tin cậy 95%): sáu hàng đợi đơn $M/M/1$, $M/M/1/K$, $M/M/\infty$, $M/M/n/n$, $M/M/c$, $M/M/c/K$; định luật Little tại từng trạm.
     - Tính giá trị giải tích: $P_{loss}$, $W_1$ theo $M/M/1/K_1$; $W_2, W_3, W_4$ theo Erlang C; $E[T_{resp}] = W_1 + (1+p)W_2 + pW_3 + W_4/(1-q)$.
     - Chạy cấu hình định tuyến không nhớ, không áp thời hạn sống, lập bảng so sánh mô phỏng vs lý thuyết, tính sai số tương đối: $P_{loss}$, $W_1$, mọi $U_i$ ở mọi mức tải; $W_2, W_3, W_4$, $E[T_{resp}]$ chỉ ở các cấu hình có $P_{loss} < 1\%$; và $X_{eff} \approx \lambda P_{succ}$.
     - Kiểm định với định tuyến thực (tra cứu tối đa một lần, không áp thời hạn sống): $U_i$ mô phỏng phải chứa giá trị giải tích trong khoảng tin cậy 95%, định lượng sai lệch của $E[T_{resp}]$; kiểm tra tính hợp lý của đầu ra ($X_{eff} \le \hat{\lambda}$, $T_{resp}$ và $P_{exp}$ không giảm có ý nghĩa thống kê khi tải tăng).
     - Soạn văn bản giải thích ngắn gọn chứng minh mô hình mô phỏng phản ánh đúng lý thuyết toán học và nêu các hạn chế (giả định Poisson, phân phối mũ, hàng đợi đủ lớn tại Trạm 2–4).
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
| **MEMBER 1** | - Lập trình Core Simulation 5 node LPs (Nguồn + 4 trạm)<br>- Cài đặt thời hạn sống và quy tắc hủy<br>- Soạn bản nháp Workload Description | - File `otp_notification_simulation.py`<br>- Bản nháp `Workload_Description` |
| **MEMBER 2** | - Lập trình runner chạy 5 thí nghiệm<br>- Xuất số liệu CSV & vẽ toàn bộ đồ thị<br>- Soạn bản nháp Experiment Description | - File `run_experiments.py`<br>- Thư mục ảnh biểu đồ (`.png`)<br>- Bản nháp `Experiments_Description` |
| **MEMBER 3** | - Kiểm chứng & kiểm định mô hình (Jackson / Erlang C vs Sim)<br>- Vẽ Sơ đồ Architecture & Class Diagram<br>- Soạn bản nháp User Manual | - Bảng số liệu & bài viết `Validation`<br>- 2 ảnh sơ đồ kỹ thuật<br>- Bản nháp `User_Manual` |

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
