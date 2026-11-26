
class Trace:
    def __init__(self):
        # mỗi dòng: (timestamp, event_type, sender_id, receiver_id, payload), theo đúng thứ tự engine xử lý
        self.rows = []
        self._saved = []

    def attach(self, lps):
        # gọi sau khi tạo LP, trước khi chạy mô phỏng
        for lp in lps:
            self._wrap(lp)

    def _wrap(self, lp):
        orig = lp.handle_event

        def handle(event):
            self.rows.append((event.timestamp, event.event_type, event.sender_id, event.receiver_id, event.payload))
            return orig(event)

        lp.handle_event = handle

    def attach_classes(self, classes):
        # bọc trên lớp khi không lấy được đối tượng LP trước lúc chạy (vd run_network tự tạo LP)
        # phải gọi detach() sau khi chạy xong để trả lại lớp như cũ
        for cls in classes:
            orig = cls.handle_event

            def handle(lp, event, orig=orig):
                self.rows.append((event.timestamp, event.event_type, event.sender_id, event.receiver_id, event.payload))
                return orig(lp, event)

            self._saved.append((cls, orig))
            cls.handle_event = handle

    def detach(self):
        for cls, orig in self._saved:
            cls.handle_event = orig
        self._saved = []

    def time_errors(self):
        # trả về các vị trí i mà timestamp của dòng i nhỏ hơn dòng i-1 (thời gian đi lùi)
        bad = []
        for i in range(1, len(self.rows)):
            if self.rows[i][0] < self.rows[i - 1][0]:
                bad.append(i)
        return bad

    def time_ok(self):
        # True = thời gian mô phỏng không giảm trong suốt lần chạy
        return len(self.time_errors()) == 0
