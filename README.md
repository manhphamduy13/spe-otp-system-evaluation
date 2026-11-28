# Đánh giá hiệu năng hệ thống gửi thông báo và mã xác thực OTP bất đồng bộ

## Khai báo sử dụng công cụ AI

Do không đủ thời gian, nhóm có sử dụng công cụ AI để hỗ trợ một số hạng mục của phần mô phỏng:

- Rà soát và đưa ra nhận xét các script kiểm chứng, kiểm định trong `validation/` (`run_single_queues.py`, `run_network_checks.py`, `plot_warmup_network.py`).
- Đối chiếu mã mô phỏng và bộ kiểm chứng với đặc tả trong `otp_spe_v2.pdf`.
- Sinh bảng kết quả cho báo cáo (`docs/make_tables.py`) và chỉnh định dạng các đồ thị chọn độ dài khởi động.
- Vẽ lại các sơ đồ kiến trúc, sơ đồ lớp và luồng xử lý trong báo cáo; soạn lại `README.md`.

Nhóm đã chạy lại toàn bộ kiểm thử và kiểm tra các kết quả số trước khi đưa vào báo cáo.

## Giới thiệu

Bài tập lớn CO3007 (HK261). Hệ thống OTP được mô hình hóa thành mạng hàng đợi mở bốn trạm và mô phỏng trên lõi sự kiện rời rạc `bkitevsim`: Nguồn → Trạm 1 Cổng tiếp nhận (M/M/1/K1) → Trạm 2 Bộ điều phối (M/M/c2) → Trạm 3 Kho hồ sơ (M/M/c3, khi thiếu đệm) → Trạm 4 Cụm kênh phát tin (M/M/c4, thử lại khi lỗi). Mỗi yêu cầu có thời hạn xử lý τdl; quá hạn thì bị hủy.

Cấu hình nền: λ = 80 yêu cầu/s, p = 0.40, q = 0.15, τdl = 300 ms, K1 = 15, μ1 = 180, c2 = 2, μ2 = 125, c3 = 4, μ3 = 30, c4 = 6, μ4 = 25.

## Cấu trúc

```
SPE_AES_SYSTEM_EVALUATION-main/
├── README.md, User_Manual.md, Experiments_Description.md
├── otp_spe_v2.pdf                 đặc tả hệ thống (Bước 1–7)
├── hk261_*.pdf                    tài liệu môn học và lõi bkitevsim
├── docs/                          báo cáo LaTeX đầy đủ (main.tex, main.pdf)
└── hk261_spe_BKsyspeEvsim/        mã nguồn, mọi lệnh Python chạy từ đây
    ├── bkitevsim/                 lõi mô phỏng có sẵn, không sửa
    ├── apps/
    │   ├── otp_notification_simulation.py   mô hình OTP: 5 LP, NetworkConfig, run_network
    │   ├── run_experiments.py               Phase 1, Phase 2, phân tích độ nhạy
    │   └── plot_experiments.py              vẽ đồ thị thí nghiệm
    ├── validation/                mô hình giải tích, kiểm thử pytest, so với lý thuyết
    └── results/                   CSV và hình sinh ra khi chạy
```

## Cài đặt

Python 3.10 trở lên:

```
pip install numpy scipy matplotlib pytest
```

## Chạy

```
cd hk261_spe_BKsyspeEvsim
python -m apps.otp_notification_simulation     # một lượt mô phỏng cấu hình nền
python -m pytest validation                     # 30 kiểm thử, 1–2 phút
python -m validation.run_single_queues          # sáu hàng đợi đơn, khoảng 2 phút
python -m validation.run_network_checks         # so mạng với lý thuyết, khoảng 1 giờ
python -m apps.run_experiments --exp all        # thí nghiệm, khoảng 10 phút
python -m apps.plot_experiments                 # vẽ đồ thị vào results/plots
python ../docs/make_tables.py                   # sinh lại bảng cho báo cáo trong docs/
```

Seed cố định nên chạy lại cho đúng các số trong báo cáo. Tham số dòng lệnh, cách đọc kết quả và lỗi thường gặp xem trong `User_Manual.md`.

## Thí nghiệm

| Thí nghiệm            | Cấu hình                                              | Đầu ra                              |
| --------------------- | ----------------------------------------------------- | ----------------------------------- |
| Phase 1: thiết kế 2²r | λ ∈ {80, 140}, c4 ∈ {7, 10}, r = 10                   | `anova_results.csv`, `phase1_*.png` |
| Phase 2: lưới λ × c4  | λ từ 40 đến 160 (bước 20), c4 ∈ {4, 6, 8, 10}, r = 10 | `phase2_*.png`                      |
| Phân tích độ nhạy     | p, q, τdl ở λ = 80, c4 = 6; K1 ở λ = 140, c4 = 10     | `sensitivity_analysis.png`          |

Mỗi lần chạy bỏ 50 s khởi động, đo 200 s; khoảng tin cậy 95% theo phân phối t. Mô tả và kết quả chi tiết xem trong `Experiments_Description.md`.

## Kiểm chứng và kiểm định

| Phần          | Nội dung                                                                   | Kết quả                               |
| ------------- | -------------------------------------------------------------------------- | ------------------------------------- |
| Lõi bkitevsim | thứ tự sự kiện, cùng timestamp theo FIFO                                   | `test_engine.py`                      |
| Hàng đợi đơn  | M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K và định luật Little, n = 20 | `results/validation/single_queues.*`  |
| Tất định      | 11 kịch bản tính tay: lộ trình, các nhánh hủy, bảo toàn số lượng           | `test_network_deterministic.py`       |
| Phần A        | định tuyến không nhớ, so với công thức Jackson                             | `results/validation/network_checks.*` |
| Phần B        | định tuyến thực, so độ bận với lý thuyết                                   | như trên                              |
| Phần C        | đầu ra hợp lý khi tăng tải                                                 | như trên                              |

## Phân công

| Thành viên | Phụ trách                                                                | Sản phẩm                                                                  |
| ---------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------- |
| Member 1   | Mô hình OTP 5 LP, thời hạn xử lý và quy tắc hủy, mô tả workload          | `otp_notification_simulation.py`                                          |
| Member 2   | Runner thí nghiệm, đồ thị, mô tả thí nghiệm                              | `run_experiments.py`, `plot_experiments.py`, `Experiments_Description.md` |
| Member 3   | Kiểm chứng và kiểm định, sơ đồ kiến trúc và sơ đồ lớp, hướng dẫn sử dụng | `validation/`, `User_Manual.md`                                           |
