import threading

import pystray
from PIL import Image, ImageDraw


def _build_image():
    size = 64
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((3, 3, size - 3, size - 3), fill=(137, 180, 250, 255))
    cx, cy = size // 2, size // 2
    draw.line((cx, cy, cx, cy - 18), fill=(30, 30, 46, 255), width=5)
    draw.line((cx, cy, cx + 13, cy + 5), fill=(30, 30, 46, 255), width=5)
    draw.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(30, 30, 46, 255))
    return img


class TrayIcon:
    """System tray icon that makes it obvious the widget is running, and
    provides a guaranteed way to reach settings or quit even if the small
    on-screen widget gets lost behind other windows."""

    def __init__(self, on_open_settings, on_show_widget, on_reload, on_quit):
        self._icon = pystray.Icon(
            name='ClassAlarmWidget',
            icon=_build_image(),
            title='수업 시간 알리미 (실행 중)',
            menu=pystray.Menu(
                pystray.MenuItem('위젯 보이기', lambda: on_show_widget()),
                pystray.MenuItem('설정 열기', lambda: on_open_settings()),
                pystray.MenuItem('시간표 새로고침', lambda: on_reload()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem('종료', lambda: on_quit()),
            ),
        )
        self._thread = threading.Thread(target=self._icon.run, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._icon.stop()
