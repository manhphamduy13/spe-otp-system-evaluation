Báo cáo bài tập lớn CO3007: Đánh giá hiệu năng hệ thống gửi thông báo và mã xác thực OTP bất đồng bộ
(bản gộp đầy đủ: đặc tả Bước 1-8, cài đặt mô phỏng, kiểm chứng, kiểm định, thí nghiệm, kết luận).

Tệp chính
  main.tex, main.pdf     báo cáo
  hcmut.sty              định dạng trang
  sections/              nội dung từng chương; fig_*.tex là các sơ đồ TikZ
  tables/                bảng số liệu, sinh bởi make_tables.py
  figures/               logo, đồ thị thí nghiệm và đồ thị chọn độ dài khởi động

Biên dịch (từ thư mục này)
  1. python make_tables.py    sinh lại tables/*.tex từ ../hk261_spe_BKsyspeEvsim/results
  2. pdflatex main.tex        chạy 3 lần để có mục lục và số hình, bảng
     Cần gói vntex (tiếng Việt); MiKTeX tự cài khi biên dịch lần đầu.

Khi chạy lại thí nghiệm, chép các ảnh mới từ ../hk261_spe_BKsyspeEvsim/results/plots
và results/validation/welch_*.png vào figures/ rồi biên dịch lại.

workload_description.tex/.pdf là bản mô tả workload riêng, biên dịch bằng xelatex,
dùng sections/02-tai-cong-viec.tex và bk1.png.
