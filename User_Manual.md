# Hướng dẫn sử dụng bộ mô phỏng OTP SPE

Bản nháp. Các mục đánh dấu **[CHỜ MEMBER 2]** do Member 2 điền khi có code chạy thí nghiệm.

## 1. Môi trường

| Thành phần | Yêu cầu | Đã thử |
|---|---|---|
| Python | 3.10 trở lên | 3.13.9 (Anaconda, Windows) |
| numpy | bất kỳ bản gần đây | có sẵn trong Anaconda |
| scipy | dùng `scipy.stats.t` cho khoảng tin cậy | có sẵn trong Anaconda |
| matplotlib | vẽ đồ thị | có sẵn trong Anaconda |
| pytest | chạy bộ kiểm chứng | 8.4.2 |

Cài thư viện (bỏ qua nếu dùng Anaconda):

```
pip install numpy scipy matplotlib pytest
```

## 2. Cấu trúc thư mục

```
SPE_AES_SYSTEM_EVALUATION/
└── hk261_spe_BKsyspeEvsim/          ← mọi lệnh bên dưới chạy từ thư mục này
    ├── bkitevsim/                   lõi mô phỏng sự kiện rời rạc (có sẵn, không sửa)
    │   ├── core/                    Event, BkSysLogicalProcess, Simulation
    │   ├── dispatchers/             SequentialEventDispatcher
    │   └── queues/                  LadderQueue
    ├── apps/                        mô hình OTP và runner thí nghiệm
    ├── validation/                  kiểm chứng và kiểm định (Member 3)
    └── results/                     kết quả sinh ra khi chạy
        └── validation/
```

**Mọi lệnh phải chạy trong `hk261_spe_BKsyspeEvsim`.** Python chỉ tìm thấy `bkitevsim` khi đứng ở thư mục này.

```
cd hk261_spe_BKsyspeEvsim
```

## 3. Chạy thử lõi mô phỏng

Ba ví dụ có sẵn của lõi:

```
python -m apps.synchronous_sequential_app
python -m apps.distributed_sequential_app
python -m scenarios.coroutine_network_sim
```

Trên Linux/macOS có thể chạy cả ba bằng `make samples`. Windows không có `make`, nên chạy từng lệnh.

## 4. Chạy mô phỏng đơn lẻ

```
python -m apps.otp_notification_simulation
```

Lệnh chạy một lần mô phỏng mạng OTP ở cấu hình nền (Bảng 6: λ = 80, p = 0.4, q = 0.15, τdl = 300 ms, K1 = 15, c2 = 2, c3 = 4, c4 = 6).

### 4.1. Tham số dòng lệnh

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--seed N` | 202601 | Seed gốc. Mỗi tiến trình logic dùng bộ sinh số riêng với seed = N × 1000 + lp_id, nên cùng seed cho cùng kết quả |
| `--warmup W` | 5 | Bỏ W giây đầu, không tính vào thống kê |
| `--end E` | 50 | Dừng mô phỏng ở E giây. Thời gian đo là E − W |
| `--no-ttl` | tắt | Tắt thời hạn sống τdl: yêu cầu không bao giờ quá hạn |
| `--memoryless` | tắt | Định tuyến không nhớ: sau mỗi lượt điều phối đi tra cứu với xác suất p/(1+p). Mặc định là định tuyến thực (mỗi yêu cầu tra cứu tối đa 1 lần) |
| `--deterministic` | tắt | Thời gian phục vụ cố định bằng 1/µ thay vì phân phối mũ (dùng để kiểm chứng) |

Ví dụ chạy dài để lấy số ổn định, tắt thời hạn sống:

```
python -m apps.otp_notification_simulation --warmup 50 --end 2050 --no-ttl --seed 1
```

Mặc định 5 s / 50 s chỉ để chạy thử nhanh; số liệu dùng cho báo cáo nên lấy warmup = 50 s và thời gian đo 2000 s (xem báo cáo kiểm chứng, mục 1.5).

### 4.2. Đọc kết quả

Ví dụ lệnh mặc định (khoảng 0.5 s):

```
  n_arr: 3564
  n_rej: 0
  n_exp: 32
  n_done: 3527
  n_in_sys: 5
  Ploss: 0.0
  Pexp: 0.008978675645342313
  Psucc: 0.9896184062850729
  Xeff: 78.37777777777778
  U1: 0.436743146500806
  U2: 0.44745800409718056
  U3: 0.2777485156256772
  U4: 0.6363413536840976
  Tresp: {'mean': 0.0883859946923502, 'std': 0.05612530901564159, 'p95': 0.19870296933733025}
```

Các bộ đếm chỉ tính yêu cầu đến sau warmup.

| Dòng | Ý nghĩa |
|---|---|
| `n_arr` | Số yêu cầu đến |
| `n_rej` | Số yêu cầu bị Trạm 1 từ chối vì đầy (K1) |
| `n_exp` | Số yêu cầu quá hạn τdl |
| `n_done` | Số yêu cầu phát thành công |
| `n_in_sys` | Số yêu cầu còn trong hệ thống lúc dừng (tính cả yêu cầu đến trước warmup) |
| `Ploss` | n_rej / n_arr |
| `Pexp` | n_exp / (n_arr − n_rej): tỷ lệ quá hạn trên số yêu cầu được nhận |
| `Psucc` | n_done / n_arr |
| `Xeff` | n_done / (end − warmup): thông lượng hữu ích, yêu cầu/s |
| `U1`–`U4` | Hệ số sử dụng từng trạm: thời gian bận / (số máy chủ × thời gian đo) |
| `Tresp` | Thời gian đáp ứng (giây) của yêu cầu hoàn tất: trung bình, độ lệch chuẩn, phân vị 95 |

Các dòng log `INFO` phía trên (thời gian chạy, số sự kiện) là của lõi bkitevsim.

### 4.3. Chạy cấu hình khác (đổi λ, c4, K1, ...)

Dòng lệnh không có tham số cho λ, c4, K1 hay các tốc độ phục vụ. Muốn đổi, gọi qua `validation/network_adapter.py` trong Python, với cấu hình là một dict cùng dạng `analytic.BASE`:

```python
from validation import analytic as A, network_adapter as N

cfg = dict(A.BASE)            # lam, p, q, tau, k1, mu1, c2, mu2, c3, mu3, c4, mu4
cfg.update(lam=120)           # đổi tham số cần thiết
res = N.run(cfg, seed=1, warmup=50, end=2050, use_ttl=True, memoryless=False)
m = N.metrics(res, cfg)       # L1-L4, W1-W4, U1-U4, Ploss, Pexp, Xeff, ET
print(m["U4"], m["ET"], m["Pexp"])
print(N.finished_rates(res))  # Psucc, Ploss, Pexp trên tập yêu cầu đã kết thúc
```

Lưu thành file `.py` trong `hk261_spe_BKsyspeEvsim` rồi chạy `python ten_file.py`. Lưu ý W4 trong `metrics` là tổng thời gian một yêu cầu ở Trạm 4 qua mọi lượt phát lại, nên so với W4/(1 − q) của lý thuyết.

Giữ `end / 1000 ≤ bucket_width` của LadderQueue: code đã tự đặt `bucket_width = end / 1000`, chỉ cần chú ý nếu tự viết mô phỏng khác trên bkitevsim (chạy quá `1024 × bucket_width` thì thứ tự sự kiện sai mà không báo lỗi).

## 5. Chạy các thí nghiệm TN1–TN5

```
python -m apps.run_experiments --reps 10
```

Chạy 44 cấu hình (TN1–TN5), mất khoảng 4–5 phút trên máy 8 nhân.

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--reps R` | 10 | Số lần lặp mỗi cấu hình |
| `--seed S` | 42 | Seed gốc |
| `--exp E` | `all` | Chọn thí nghiệm (`all`, `1`–`5`) |
| `--out PATH` | `results/experiments_data.csv` | File CSV kết quả TN1–TN5 |
| `--anova-out PATH` | `results/anova_results.csv` | File CSV bảng ANOVA (khi chạy `all` hoặc `5`) |
| `--workers W` | số nhân CPU | Số tiến trình song song |

Chạy riêng một thí nghiệm: `python -m apps.run_experiments --exp 2 --reps 15`.

## 6. Vẽ lại biểu đồ

```
python -m apps.plot_experiments
```

Tạo 5 file ảnh trong `results/plots/` (`tn1_workload_sweep.png`, `tn2_c4_sizing.png`, `tn3_utilization.png`, `tn4_sensitivity.png`, `tn5_anova.png`) từ CSV có sẵn.

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--data PATH` | `results/experiments_data.csv` | File CSV số liệu |
| `--anova PATH` | `results/anova_results.csv` | File CSV ANOVA |
| `--out-dir DIR` | `results/plots` | Thư mục lưu ảnh |

## 7. Chạy bộ kiểm chứng (Member 3)

### 7.1. Chạy toàn bộ test

```
python -m pytest validation -v
```

Kết quả mong đợi: `29 passed`, khoảng 1 phút (phần lớn là `test_single_queues.py`).

| File test | Số test | Kiểm tra gì | Thời gian |
|---|---|---|---|
| `test_engine.py` | 4 | Lõi xử lý sự kiện đúng thứ tự thời gian, đúng thứ tự đưa vào khi trùng thời điểm; dispatcher dừng đúng `end_time`; phát hiện sự kiện đặt vào quá khứ | < 1 s |
| `test_analytic.py` | 7 | Công thức giải tích tự nhất quán (Erlang C với c = 1 trùng M/M/1, nhánh ρ = 1, Erlang B trùng M/M/c/K khi c = K, giới hạn ổn định 127.5 yêu cầu/s) | < 1 s |
| `test_single_queues.py` | 7 | Mô phỏng 6 hàng đợi đơn khớp lý thuyết trong khoảng tin cậy 95%, định luật Little lệch < 0.1% | ~ 1 phút |
| `test_network_deterministic.py` | 11 | Mạng OTP ở chế độ tất định: 8 kịch bản tính tay (lộ trình L1–L3, hủy do quá hạn ở từng trạm H1–H4, trùng giờ H6), bảo toàn số lượng, Psucc = (1 − Ploss)(1 − Pexp), tuyến đi của từng yêu cầu qua trace | ~ 3 s |

Chạy riêng một file: `python -m pytest validation/test_engine.py -v`.

### 7.2. Xuất bảng giá trị giải tích

```
python -m validation.analytic
```

Ghi `results/validation/analytic_tn.csv`: giá trị lý thuyết (Ploss, U1–U4, W1–W4, E[Tresp]) cho 44 cấu hình của TN1–TN5. Trạm không ổn định ghi "không ổn định" thay cho số. Mở được bằng Excel (mã hóa UTF-8 có BOM).

### 7.3. Chạy kiểm chứng 6 hàng đợi đơn, lấy bảng cho báo cáo

```
python -m validation.run_single_queues
```

Khoảng 1 phút. Dòng cuối mong đợi: `so phep so: 31 - khong khop: 0`. Ghi 3 file vào `results/validation/`:

| File | Nội dung |
|---|---|
| `welch_single.png` | Đồ thị Welch chọn warmup (M/M/1 và M/M/c, vạch đỏ ở warmup = 50 s) |
| `single_queues.csv` | 31 dòng: hàng đợi, chỉ số, lý thuyết, mô phỏng, CI 95%, sai số tương đối, khớp, n |
| `single_queues.md` | Cùng bảng, dạng markdown để dán vào báo cáo |

Tham số cố định trong file: warmup = 50 s, thời gian đo T = 2000 s, mỗi cấu hình chạy 10 lần (tự tăng tối đa 40 nếu nửa độ rộng khoảng tin cậy > 5%).

### 7.4. So mạng OTP với lý thuyết

```
python -m validation.run_network_checks
```

Chạy ba phần:

| Phần | Cấu hình | Kiểm tra gì |
|---|---|---|
| A | Định tuyến không nhớ, tắt τdl; λ = 40..120 (c4 = 6) và λ = 150 (c4 = 8, K1 = 5 và 15) | Ploss, W1–W4, U1–U4, E[Tresp] khớp mô hình Jackson; Little từng trạm; Xeff = λ·Psucc |
| B | Định tuyến thực, tắt τdl; λ = 40..120 | U1–U4 khớp lý thuyết; ghi sai lệch E[Tresp] |
| C | Định tuyến thực, tắt và bật τdl; λ = 40..160 | Xeff ≤ λ̂ mọi lần chạy; E[Tresp] và Pexp không giảm khi λ tăng |

Mỗi cấu hình chạy 10 lần (seed 1..10), mỗi lần 2050 s, bỏ 50 s đầu; tự chạy thêm nếu khoảng tin cậy còn rộng (tối đa 40 lần) và chạy lại 30 lần nếu có phép so trượt. Các lần chạy được chia cho mọi nhân CPU. Tổng khối lượng khoảng 2 giờ CPU: máy nhiều nhân mất vài phút đến vài chục phút. Màn hình in tên từng cấu hình đang chạy (`A lam=40`, `B lam=60`, `C ttl lam=80`, ...).

Dòng cuối có dạng:

```
so phep so: 133 - khong dat: 1
   B lam=40 U2
```

Ghi 2 file vào `results/validation/`:

| File | Nội dung |
|---|---|
| `network_checks.csv` | Mỗi dòng một phép so: phần, cấu hình, chỉ số, lý thuyết, mô phỏng, CI 95%, sai số tương đối, khớp, n, có chạy lại không |
| `network_checks.md` | Cùng bảng, dạng markdown |

**Khi có dòng không đạt:** với khoảng 133 phép so ở mức tin cậy 95%, một vài phép trượt sát mép là bình thường dù code đúng. Kiểm tra lại bằng seed khác: nếu độ lệch đổi dấu và khớp thì là dao động ngẫu nhiên; nếu vẫn lệch cùng một phía thì là lỗi. Lần chạy 26/11 có 1 dòng trượt (B, λ = 40, U2); chạy seed 31..60 thì khớp. Chi tiết ở báo cáo kiểm chứng, mục 6.4.

Chạy riêng 11 kịch bản tất định của mạng (vài giây):

```
python -m pytest validation/test_network_deterministic.py -v
```

## 8. Lỗi thường gặp

| Thông báo | Nguyên nhân | Cách sửa |
|---|---|---|
| `ERROR: file or directory not found: validation` | Đang đứng ở thư mục gốc `SPE_AES_SYSTEM_EVALUATION` | `cd hk261_spe_BKsyspeEvsim` rồi chạy lại |
| `ModuleNotFoundError: No module named 'bkitevsim'` | Như trên | Như trên |
| `ModuleNotFoundError: No module named 'scipy'` | Chưa cài thư viện | `pip install numpy scipy matplotlib pytest` |
| `ImportError` vòng lặp khi tự viết script import `bkitevsim.queues` | `bkitevsim.queues` phải nạp sau `bkitevsim.core` | Thêm `import bkitevsim.core` lên đầu script |
| `run_network_checks` chạy rất lâu, màn hình đứng ở một dòng `A lam=...` | Bình thường: mỗi lần chạy mạng 2050 s mất 10–25 s, cấu hình nào trượt sẽ chạy lại 30 lần | Đợi; không tắt giữa chừng vì file kết quả chỉ ghi ở cuối |
| Tự viết script gọi `run_network_checks.reps(...)` trên Windows bị chạy lặp hoặc báo lỗi `RuntimeError` về process | Windows tạo tiến trình con bằng cách chạy lại file | Đặt code chính trong `if __name__ == "__main__":` |
| Tiếng Việt trong CSV hiển thị lỗi font | Mở bằng chương trình không nhận UTF-8 | Mở bằng Excel (file đã có BOM) hoặc chọn mã hóa UTF-8 khi nhập |
