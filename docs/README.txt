Báo cáo kiểm chứng và kiểm định (Member 3) - thay thế Validation_and_Evaluation.docx

Biên dịch (từ thư mục này):
  1. python make_tables.py      (sinh lại tables/*.tex từ ../../../hk261_spe_BKsyspeEvsim/results/validation/*.csv)
  2. xelatex main.tex           (chạy 2 lần để có mục lục và số hình/bảng)
     latexmk cần Perl; MiKTeX trên Windows không có sẵn Perl nên dùng xelatex trực tiếp.

network_checks.csv: script ưu tiên file trong results/validation của repo. Khi chưa có thì dùng data/network_checks.csv
(phần A nhóm 1, chạy đủ 2000 s bằng đúng code hiện tại, seed 1..30).
Sơ đồ lớp: figures/class_diagram.pdf được vẽ từ figures/OTP_Class_Diagram.drawio. Sửa .drawio thì xuất lại PDF (draw.io: File > Export as > PDF) đè lên class_diagram.pdf.
Còn để trống: tên giảng viên (main.tex dòng GVHD, cover.tex), số nhóm, MSSV (cover.tex).
