
class Trace:
    def __init__(self):
        # mỗi dòng: (timestamp, event_type, sender_id, receiver_id), theo đúng thứ tự engine xử lý
        self.rows = []

    def attach(self, lps):
        # gọi sau khi tạo LP, trước khi chạy mô phỏng
        for lp in lps:
            self._wrap(lp)

    def _wrap(self, lp):
        orig = lp.handle_event

        def handle(event):
            self.rows.append((event.timestamp, event.event_type, event.sender_id, event.receiver_id))
            return orig(event)

        lp.handle_event = handle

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
