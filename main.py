import ctypes

from single_instance import acquire_lock


def main():
    if not acquire_lock():
        ctypes.windll.user32.MessageBoxW(
            0, "수업 시간 알리미가 이미 실행 중입니다.", "알림", 0x40
        )
        return

    from widget import ClassWidget
    app = ClassWidget()
    app.mainloop()


if __name__ == '__main__':
    main()
