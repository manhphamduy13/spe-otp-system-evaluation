# Mô tả và Kết quả Các Thí nghiệm Đánh giá Hiệu năng (Member 2)

Tài liệu tóm tắt thiết lập, bảng số liệu và nhận xét cho 5 thí nghiệm (TN1–TN5) chạy trên mô hình mô phỏng `apps/otp_notification_simulation.py` bằng runner `apps/run_experiments.py` và script vẽ biểu đồ `apps/plot_experiments.py`.

**Cấu hình nền (Bảng 6, `otp_spe_v2.pdf`)**: $\lambda = 80$ req/s, $p = 0.40$, $q = 0.15$, $\tau_{dl} = 300$ ms, $K_1 = 15$, $\mu_1 = 180$ req/s, $c_2 = 2$, $\mu_2 = 125$ lượt/s, $c_3 = 4$, $\mu_3 = 30$ lượt/s, $c_4 = 6$, $\mu_4 = 25$ lượt/s. Mỗi cấu hình chạy $r = 10$ lần lặp độc lập với `warmup_time = 10` s, `sim_time = 100` s (cửa sổ đo $90$ s), báo cáo trung bình kèm nửa độ rộng khoảng tin cậy 95% (CI 95%).

---

## Thí nghiệm 1: Quét tải để xác định Knee Capacity và Nominal Capacity

- **Mục tiêu**: Đánh giá thông lượng hữu hiệu $X_{eff}$ và tỷ lệ phát tin thành công toàn trình $P_{succ}$ khi tải tăng; xác định điểm khuỷu (*Knee Capacity*) và điểm bão hòa (*Nominal Capacity*).
- **Biến thay đổi**: $\lambda \in \{40, 60, 80, 100, 120, 140, 160\}$ req/s; các tham số khác giữ ở cấu hình nền ($c_4 = 6$, giới hạn ổn định lý thuyết của Trạm 4 là $(1 - q)c_4\mu_4 = 127.5$ req/s).
- **Biểu đồ**: `hk261_spe_BKsyspeEvsim/results/plots/exp1_workload_sweep.png`.

| $\lambda$ (req/s) | $X_{eff}$ (req/s) | $P_{succ}$ (%) | $P_{loss}$ (%) | $P_{exp}$ (%) | $T_{resp}$ mean (ms) | $T_{resp}$ P95 (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 40 | 39.94 ± 0.33 | 99.34 ± 0.09 | 0.00 ± 0.00 | 0.57 ± 0.07 | 78.13 ± 0.71 | 185.23 ± 2.33 |
| 60 | 60.03 ± 0.46 | 99.30 ± 0.09 | 0.00 ± 0.00 | 0.61 ± 0.07 | 81.17 ± 0.57 | 189.52 ± 1.86 |
| 80 | 79.75 ± 0.49 | 99.09 ± 0.10 | 0.00 ± 0.00 | 0.82 ± 0.07 | 87.39 ± 0.70 | 199.26 ± 1.96 |
| 100 | 98.59 ± 0.45 | 98.12 ± 0.26 | 0.003 ± 0.005 | 1.74 ± 0.24 | 101.30 ± 1.59 | 219.08 ± 2.39 |
| 120 | 113.14 ± 0.76 | 93.85 ± 0.67 | 0.08 ± 0.04 | 5.88 ± 0.69 | 132.77 ± 2.67 | 255.14 ± 3.14 |
| 140 | 114.15 ± 1.19 | 81.21 ± 1.00 | 0.56 ± 0.11 | 18.15 ± 0.95 | 183.59 ± 1.91 | 281.60 ± 0.84 |
| 160 | 105.18 ± 1.55 | 65.45 ± 1.14 | 2.37 ± 0.32 | 32.68 ± 1.01 | 218.44 ± 2.03 | 290.64 ± 0.47 |

**Nhận xét**:
- Từ $\lambda = 40$ đến $80$ req/s, $X_{eff}$ tăng tuyến tính theo tải và $P_{succ} > 99\%$.
- Vùng khuỷu (*Knee Capacity*) nằm trong khoảng $\lambda = 100\text{–}120$ req/s: $P_{exp}$ tăng từ $1.74\%$ lên $5.88\%$, $T_{resp}$ P95 tăng từ $219.08$ ms lên $255.14$ ms.
- *Nominal Capacity* đạt đỉnh tại $\lambda = 140$ req/s với $X_{eff} = 114.15 \pm 1.19$ req/s, thấp hơn giới hạn lý thuyết $127.5$ req/s vì yêu cầu quá hạn $\tau_{dl} = 300$ ms bị hủy trước khi phát xong. Sang $\lambda = 160$ req/s, $X_{eff}$ tụt xuống $105.18$ req/s do $P_{exp}$ vọt lên $32.68\%$ và $P_{loss}$ tăng lên $2.37\%$.
- Hệ thức $P_{succ} \approx (1 - P_{loss})(1 - P_{exp})$ và $X_{eff} \approx \lambda P_{succ}$ khớp trên toàn dải tải.

---

## Thí nghiệm 2: Định cỡ số kênh phát tin $c_4$ theo cường độ tải

- **Mục tiêu**: Tìm số kênh $c_4$ tối thiểu theo từng mức tải để kiểm soát tỷ lệ quá hạn $P_{exp}$ và thời gian đáp ứng $T_{resp}$.
- **Biến thay đổi**: $c_4 \in \{4, 5, 6, 7, 8\}$ ở 3 mức tải $\lambda \in \{80, 100, 120\}$ req/s.
- **Biểu đồ**: `hk261_spe_BKsyspeEvsim/results/plots/exp2_c4_sizing.png`.

| $\lambda$ (req/s) | $c_4$ | $P_{exp}$ (%) | $P_{succ}$ (%) | $T_{resp}$ mean (ms) | $T_{resp}$ P95 (ms) |
|---:|---:|---:|---:|---:|---:|
| 80 | 4 | 7.63 ± 0.68 | 92.24 ± 0.69 | 134.21 ± 3.55 | 261.46 ± 3.12 |
| 80 | 5 | 1.50 ± 0.23 | 98.40 ± 0.21 | 97.39 ± 1.53 | 216.02 ± 3.21 |
| 80 | 6 | 0.82 ± 0.07 | 99.09 ± 0.10 | 87.39 ± 0.70 | 199.26 ± 1.96 |
| 80 | 7 | 0.64 ± 0.08 | 99.28 ± 0.09 | 84.51 ± 0.63 | 194.74 ± 1.53 |
| 80 | 8 | 0.63 ± 0.07 | 99.30 ± 0.08 | 83.44 ± 0.47 | 191.89 ± 1.97 |
| 100 | 4 | 28.09 ± 1.54 | 71.62 ± 1.54 | 198.95 ± 3.17 | 288.91 ± 0.70 |
| 100 | 5 | 6.48 ± 0.57 | 93.32 ± 0.57 | 132.17 ± 2.93 | 256.28 ± 2.74 |
| 100 | 6 | 1.74 ± 0.24 | 98.12 ± 0.26 | 101.30 ± 1.59 | 219.08 ± 2.39 |
| 100 | 7 | 0.96 ± 0.11 | 98.92 ± 0.13 | 92.53 ± 0.66 | 205.03 ± 0.84 |
| 100 | 8 | 0.79 ± 0.07 | 99.09 ± 0.08 | 89.48 ± 0.70 | 200.55 ± 1.46 |
| 120 | 4 | 50.32 ± 1.41 | 49.30 ± 1.41 | 243.29 ± 1.68 | 295.48 ± 0.18 |
| 120 | 5 | 21.76 ± 1.34 | 77.93 ± 1.34 | 188.76 ± 3.17 | 284.73 ± 1.18 |
| 120 | 6 | 5.88 ± 0.69 | 93.85 ± 0.67 | 132.77 ± 2.67 | 255.14 ± 3.14 |
| 120 | 7 | 2.02 ± 0.15 | 97.77 ± 0.13 | 108.70 ± 1.30 | 227.20 ± 2.01 |
| 120 | 8 | 1.21 ± 0.11 | 98.61 ± 0.13 | 100.19 ± 0.96 | 215.21 ± 2.10 |

**Nhận xét**:
- Nếu lấy ngưỡng mục tiêu $P_{exp} \lesssim 2\%$ ($P_{succ} > 97.5\%$): cần tối thiểu $c_4 = 5$ tại $\lambda = 80$ ($1.50\%$), $c_4 = 6$ tại $\lambda = 100$ ($1.74\%$), và $c_4 = 7$ tại $\lambda = 120$ ($2.02\%$).
- Nếu siết ngưỡng chặt $P_{exp} \le 1\%$: cần $c_4 = 6$ ($\lambda = 80$, $0.82\%$), $c_4 = 7$ ($\lambda = 100$, $0.96\%$), và cần $c_4 > 8$ tại $\lambda = 120$ (vì $c_4 = 8$ vẫn còn $1.21\%$).

---

## Thí nghiệm 3: Đo Utilization từng trạm và xác định Bottleneck

- **Mục tiêu**: So sánh hiệu suất sử dụng $U_1$–$U_4$ để xác định trạm nghẽn cổ chai ở tải nền ($\lambda = 80$) và tải cao ($\lambda = 120$).
- **Biểu đồ**: `hk261_spe_BKsyspeEvsim/results/plots/exp3_utilization.png`.

| $\lambda$ (req/s) | $U_1$ Cổng tiếp nhận (%) | $U_2$ Bộ điều phối (%) | $U_3$ Kho hồ sơ (%) | $U_4$ Cụm kênh phát (%) |
|---:|---:|---:|---:|---:|
| 80 | 44.57 ± 0.41 | 45.20 ± 0.40 | 26.78 ± 0.56 | **63.24 ± 0.85** |
| 120 | 66.77 ± 0.47 | 67.67 ± 0.36 | 40.17 ± 0.80 | **91.74 ± 0.61** |

**Nhận xét**:
- Tại $\lambda = 80$, các giá trị mô phỏng khớp sát công thức giải tích $\rho_i$ ($\rho_1 = 44.44\%$, $\rho_2 = 44.80\%$, $\rho_3 = 26.67\%$, $\rho_4 = 62.75\%$).
- Tại $\lambda = 120$, $U_4 = 91.74\%$ (thấp hơn nhẹ so với $\rho_4 = 94.12\%$ do các yêu cầu quá hạn $5.88\%$ bị hủy khi thử lại).
- **Trạm 4 (Cụm kênh phát tin)** luôn có $U_i$ cao nhất và tiến sát $100\%$ khi tải tăng, là **Bottleneck** của hệ thống.

---

## Thí nghiệm 4: Phân tích độ nhạy theo $p$, $q$, $\tau_{dl}$, $K_1$

- **Mục tiêu**: Đánh giá độ nhạy của $P_{loss}$, $P_{exp}$, $P_{succ}$ và $T_{resp}$ khi thay đổi lần lượt từng tham số quanh cấu hình nền ($p, q, \tau_{dl}$ tại $\lambda = 80$; $K_1$ tại $\lambda = 150$).
- **Biểu đồ**: `hk261_spe_BKsyspeEvsim/results/plots/exp4_sensitivity.png`.

| Tham số | Giá trị | $P_{loss}$ (%) | $P_{exp}$ (%) | $P_{succ}$ (%) | $T_{resp}$ mean (ms) |
|---|---:|---:|---:|---:|---:|
| $p$ ($\lambda = 80$) | 0.20 | 0.00 | 0.59 ± 0.03 | 99.34 ± 0.03 | 78.51 ± 0.93 |
| | 0.40 | 0.00 | 0.82 ± 0.07 | 99.09 ± 0.10 | 87.39 ± 0.70 |
| | 0.60 | 0.00 | 1.14 ± 0.11 | 98.76 ± 0.11 | 97.69 ± 0.94 |
| | 0.80 | 0.00 | 1.46 ± 0.09 | 98.42 ± 0.12 | 109.82 ± 1.04 |
| $q$ ($\lambda = 80$) | 0.05 | 0.00 | 0.45 ± 0.07 | 99.48 ± 0.08 | 81.10 ± 0.86 |
| | 0.15 | 0.00 | 0.82 ± 0.07 | 99.09 ± 0.10 | 87.39 ± 0.70 |
| | 0.25 | 0.00 | 1.76 ± 0.15 | 98.14 ± 0.13 | 96.39 ± 0.99 |
| | 0.35 | 0.00 | 4.38 ± 0.26 | 95.49 ± 0.26 | 109.68 ± 1.05 |
| $\tau_{dl}$ ($\lambda = 80$) | 100 ms | 0.00 | 32.49 ± 0.54 | 67.46 ± 0.54 | 54.42 ± 0.25 |
| | 200 ms | 0.00 | 5.57 ± 0.20 | 94.35 ± 0.22 | 79.67 ± 0.80 |
| | 300 ms | 0.00 | 0.82 ± 0.07 | 99.09 ± 0.10 | 87.39 ± 0.70 |
| | 500 ms | 0.00 | 0.02 ± 0.02 | 99.90 ± 0.03 | 89.20 ± 0.62 |
| $K_1$ ($\lambda = 150$) | 5 | 10.25 ± 0.40 | 13.56 ± 0.99 | 77.42 ± 0.88 | 170.62 ± 2.87 |
| | 10 | 3.25 ± 0.29 | 22.92 ± 0.84 | 74.35 ± 0.85 | 198.67 ± 1.85 |
| | 15 | 1.17 ± 0.21 | 25.69 ± 1.07 | 73.19 ± 1.09 | 203.66 ± 2.25 |
| | 30 | 0.08 ± 0.05 | 27.89 ± 1.14 | 71.80 ± 1.16 | 207.87 ± 1.93 |

**Nhận xét**:
- Tăng $p$ từ $0.2$ lên $0.8$ đẩy $U_3$ từ $13.60\%$ lên $53.45\%$ và $T_{resp}$ tăng $31.3$ ms, nhưng $P_{succ}$ vẫn giữ trên $98.4\%$.
- Hệ thống nhạy hơn với $q$: khi $q = 0.35$, $U_4$ tăng lên $80.63\%$ và $P_{exp}$ vọt lên $4.38\%$ (gấp $5.3$ lần mức nền $q = 0.15$).
- Ở $\tau_{dl} = 100$ ms, tới $32.49\%$ yêu cầu bị hủy vì hết hạn; trung bình $T_{resp} = 54.42$ ms giảm giả tạo do mẫu đo bị cắt ở ngưỡng $100$ ms.
- Ở tải quá bão hòa ($\lambda = 150$), tăng $K_1$ từ $5$ lên $30$ giúp giảm $P_{loss}$ từ $10.25\%$ xuống $0.08\%$, nhưng lại đẩy $P_{exp}$ tăng từ $13.56\%$ lên $27.89\%$ và làm $P_{succ}$ giảm từ $77.42\%$ xuống $71.80\%$ vì các yêu cầu xếp hàng lâu tại Trạm 1 bị hết hạn sau đó.

---

## Thí nghiệm 5: Thiết kế Factorial $2^2 r$ và phân tích ANOVA

- **Mục tiêu**: Định lượng % đóng góp phương sai của số kênh $c_4 \in \{4, 8\}$, tốc độ đến $\lambda \in \{60, 120\}$ req/s và tương tác $c_4 \times \lambda$ với $r = 10$ lần lặp mỗi ô.
- **Biểu đồ**: `hk261_spe_BKsyspeEvsim/results/plots/exp5_anova.png` (dữ liệu từ `anova_results.csv`).

**Kết quả 4 tổ hợp $(c_4, \lambda)$**:

| $(c_4, \lambda)$ | $X_{eff}$ (req/s) | $P_{succ}$ (%) | $P_{exp}$ (%) | $T_{resp}$ mean (ms) |
|---|---:|---:|---:|---:|
| $(4, 60)$ | 59.52 ± 0.46 | 98.46 ± 0.15 | 1.45 ± 0.17 | 94.14 ± 1.27 |
| $(4, 120)$ | 59.74 ± 0.83 | 49.90 ± 0.79 | 49.77 ± 0.77 | 241.35 ± 1.45 |
| $(8, 60)$ | 59.64 ± 0.54 | 99.36 ± 0.06 | 0.55 ± 0.05 | 79.67 ± 0.35 |
| $(8, 120)$ | 118.03 ± 0.45 | 98.54 ± 0.10 | 1.25 ± 0.12 | 99.78 ± 0.94 |

**Bảng ANOVA (% đóng góp phương sai và thống kê $F$)**:

| Chỉ số | % $c_4$ ($F_{c_4}$) | % $\lambda$ ($F_{\lambda}$) | % $c_4 \times \lambda$ ($F_{c_4 \times \lambda}$) | % Sai số |
|---|---:|---:|---:|---:|
| $X_{eff}$ | 33.31% (12530.0) | 33.54% (12614.1) | 33.05% (12432.0) | 0.10% |
| $P_{succ}$ | 34.21% (18964.3) | 33.98% (18839.9) | 31.75% (17599.6) | 0.06% |
| $P_{exp}$ | 34.30% (19397.3) | 33.77% (19094.4) | 31.86% (18016.0) | 0.06% |
| $T_{resp}$ mean | 35.53% (26372.8) | 40.85% (30322.8) | 23.57% (17495.3) | 0.05% |

**Nhận xét**:
- Sai số thực nghiệm rất nhỏ ($\le 0.10\%$ tổng phương sai), chứng tỏ kết quả ổn định qua 10 lần lặp.
- Cả $c_4$ ($33.3\%\text{–}35.5\%$), $\lambda$ ($33.5\%\text{–}40.9\%$) và tương tác $c_4 \times \lambda$ ($23.6\%\text{–}33.1\%$) đều đóng góp đáng kể. Tương tác lớn xuất phát từ việc ở tải thấp ($\lambda = 60$), tăng $c_4$ từ $4$ lên $8$ chỉ nâng $P_{succ}$ thêm $0.90$ điểm phần trăm, nhưng ở tải cao ($\lambda = 120$), $P_{succ}$ tăng vọt từ $49.90\%$ lên $98.54\%$ và $T_{resp}$ giảm từ $241.35$ ms xuống $99.78$ ms.
