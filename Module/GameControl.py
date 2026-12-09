import ctypes
import logging
import os
import random
import sys
import threading
import time
import cv2
import numpy as np
import win32api
import win32con
import win32gui
import win32ui
from Module.loadconfig import config

_thread_local = threading.local()

_user32 = ctypes.windll.user32
_user32.OpenDesktopW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_bool, ctypes.c_uint]
_user32.OpenDesktopW.restype = ctypes.c_void_p
_user32.SetThreadDesktop.argtypes = [ctypes.c_void_p]
_user32.SetThreadDesktop.restype = ctypes.c_bool
_user32.CloseDesktop.argtypes = [ctypes.c_void_p]
_user32.CloseDesktop.restype = ctypes.c_bool


def _ensure_desktop():
    """Bind the current thread to the 'default' desktop once per thread without leaking handles."""
    if getattr(_thread_local, 'desktop_bound', False):
        return
    hDesk = None
    try:
        hDesk = _user32.OpenDesktopW('default', 0, False, 0x1FF)
        if hDesk:
            _user32.SetThreadDesktop(hDesk)
            _thread_local.desktop_bound = True
    except Exception:
        pass
    finally:
        if hDesk:
            try:
                _user32.CloseDesktop(hDesk)
            except Exception:
                pass


def _resolve_hwnd(target=None):
    _ensure_desktop()
    if target is not None:
        try:
            hwnd_val = int(str(target).strip(), 0)
            if _user32.IsWindow(hwnd_val):
                return hwnd_val
        except Exception:
            pass

    from ctypes import wintypes
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    found = []

    def enum_proc(h, lparam):
        if _user32.IsWindowVisible(h):
            length = _user32.GetWindowTextLengthW(h)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                _user32.GetWindowTextW(h, buff, length + 1)
                txt = buff.value
                if any(t in txt for t in ('Onmyoji', '陰陽師', '阴阳师')):
                    found.append(h)
        return True

    hDesk = None
    try:
        hDesk = _user32.OpenDesktopW('default', 0, False, 0x1FF)
        if hDesk:
            _user32.EnumDesktopWindows(hDesk, WNDENUMPROC(enum_proc), 0)
            if found:
                return found[0]
    except Exception:
        pass
    finally:
        if hDesk:
            try:
                _user32.CloseDesktop(hDesk)
            except Exception:
                pass
    return 0


class GameControl:
    def __init__(self, hwnd, load_templates, mode=0, quit_game_enable=1):
        self.run = True
        self.hwnd = _resolve_hwnd(hwnd)
        self.findimgdelay = config.get('VALUE', {}).get('FIND_IMG_DELAY', 0.03)
        self.quit_game_enable = quit_game_enable
        self.debug_enable = False
        self.mode = mode
        self.templates = {}
        self.template_labels = {}
        self.color_templates = set()
        self.gray_templates = set()
        self.exclude_log_templates = set()
        self.client = 0
        self._last_corner_click = 0.0

        self._update_window_metrics()

    def _update_window_metrics(self):
        l1, t1, r1, b1 = win32gui.GetWindowRect(self.hwnd)
        l2, t2, r2, b2 = win32gui.GetClientRect(self.hwnd)
        self._client_h = b2 - t2
        self._client_w = r2 - l2
        self._border_l = ((r1 - l1) - (r2 - l2)) // 2
        self._border_t = ((b1 - t1) - (b2 - t2)) - self._border_l

    def load_templates(self, paths, gray=1):
        mode = "GRAY" if gray else "COLOR"
        loaded = 0
        for label, filepath in paths.items():
            if not os.path.exists(filepath):
                logging.warning("Template not found: %s", filepath)
                continue

            flag = cv2.IMREAD_GRAYSCALE if gray else cv2.IMREAD_COLOR
            template = cv2.imread(filepath, flag)

            if template is None:
                logging.warning("Failed to load template: %s", filepath)
                continue

            self.templates[label] = template
            self.template_labels[id(template)] = label
            if gray:
                self.gray_templates.add(label)
            else:
                self.color_templates.add(label)
            loaded += 1

        logging.info("Templates loaded (%s): %d templates", mode, loaded)

    def stop(self):
        self.run = False

    def recheckRect(self):
        logging.debug('Detected ChatPanel: GetClientRect')
        self._update_window_metrics()

    def _buffer_to_img(self, bmp, width, height, gray=0):
        signed_ints = bmp.GetBitmapBits(True)
        img = np.frombuffer(signed_ints, dtype=np.uint8)

        expected_size = width * height * 4
        if img.size != expected_size:
            logging.error(
                "_buffer_to_img: Mismatch buffer size. Got %d, expected %d (%dx%dx4)",
                img.size, expected_size, width, height,
            )
            return None

        try:
            img = img.reshape((height, width, 4))
        except ValueError:
            logging.error(
                "_buffer_to_img: Failed to reshape buffer (%d bytes) into (%d,%d,4)",
                img.size, height, width,
            )
            return None

        if gray:
            return cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def _release_dc(self, srcdc, memdc, hwindc, bmp):
        """Release GDI handles in safe order to prevent handle leaks."""
        if memdc is not None:
            try:
                memdc.DeleteDC()
            except Exception:
                pass
        if bmp is not None:
            try:
                win32gui.DeleteObject(bmp.GetHandle())
            except Exception:
                pass
        if srcdc is not None:
            try:
                srcdc.DeleteDC()
            except Exception:
                pass
        if hwindc is not None:
            try:
                win32gui.ReleaseDC(self.hwnd, hwindc)
            except Exception:
                pass

    def window_full_shot(self, file_name=None, gray=0):
        return self.window_part_shot((0, 0), (self._client_w, self._client_h), file_name, gray)

    def window_part_shot(self, pos1, pos2, file_name=None, gray=0):
        _ensure_desktop()
        x1 = max(0, int(pos1[0]))
        y1 = max(0, int(pos1[1]))
        x2 = min(self._client_w, int(pos2[0])) if self._client_w > 0 else int(pos2[0])
        y2 = min(self._client_h, int(pos2[1])) if self._client_h > 0 else int(pos2[1])
        w = x2 - x1
        h = y2 - y1
        if w <= 0 or h <= 0:
            return None

        hwindc = srcdc = memdc = bmp = None
        bitblt_ok = False
        try:
            hwindc = win32gui.GetWindowDC(self.hwnd)
            srcdc = win32ui.CreateDCFromHandle(hwindc)
            memdc = srcdc.CreateCompatibleDC()
            bmp = win32ui.CreateBitmap()
            bmp.CreateCompatibleBitmap(srcdc, w, h)
            memdc.SelectObject(bmp)

            offset = (x1 + self._border_l, y1 + self._border_t)
            memdc.BitBlt((0, 0), (w, h), srcdc, offset, win32con.SRCCOPY)
            bitblt_ok = True

            if file_name:
                bmp.SaveBitmapFile(memdc, file_name)
                return None

            img = self._buffer_to_img(bmp, w, h, gray)
            if img is None:
                logging.warning("window_part_shot: Failed to capture part image.")
            return img
        except Exception:
            bitblt_ok = False
        finally:
            self._release_dc(srcdc, memdc, hwindc, bmp)

        if bitblt_ok:
            return None

        # Fallback to PrintWindow if BitBlt failed
        hdc_client = sdc = mdc = fbmp = None
        try:
            full_w = self._client_w
            full_h = self._client_h
            if full_w <= 0 or full_h <= 0:
                return None
            hdc_client = win32gui.GetDC(self.hwnd)
            sdc = win32ui.CreateDCFromHandle(hdc_client)
            mdc = sdc.CreateCompatibleDC()
            fbmp = win32ui.CreateBitmap()
            fbmp.CreateCompatibleBitmap(sdc, full_w, full_h)
            mdc.SelectObject(fbmp)
            _user32.PrintWindow(self.hwnd, mdc.GetSafeHdc(), 2)
            full_img = self._buffer_to_img(fbmp, full_w, full_h, gray)
            if full_img is not None:
                part_img = full_img[y1:y2, x1:x2]
                if file_name:
                    cv2.imwrite(file_name, part_img)
                    return None
                return part_img
        except Exception as e:
            logging.warning("PrintWindow fallback failed: %s", e)
        finally:
            self._release_dc(sdc, mdc, hdc_client, fbmp)
        return None

    def takescreenshot(self, locationsave=''):
        name = time.strftime("%Y-%m-%d_%H-%M-%S", time.localtime())
        folder_path = os.path.join('./', locationsave)
        os.makedirs(folder_path, exist_ok=True)
        img_src_path = os.path.join(folder_path, f"{name}.png")
        self.window_full_shot(img_src_path)
        logging.info('Take Screenshot: %s', img_src_path)
        return name + '.png'

    def wait_game_img(self, img_path, max_time=100, quit=True):
        start_time = time.time()
        while time.time() - start_time <= max_time and self.run:
            maxVal, maxLoc = self.find_img(img_path)
            if maxVal > 0.9:
                return maxLoc
            time.sleep(1 if max_time > 5 else 0.1)
        if quit:
            self.quit_game()
        return False

    def find_img(self, img_template, part=0, pos1=None, pos2=None, gray=0, center=True, delay=0.0, label=None):
        """Find template image (numpy.ndarray) within the game window."""
        if label is None:
            label = self.template_labels.get(id(img_template), "Unknown")

        if not isinstance(img_template, np.ndarray):
            logging.warning(
                "[find_game_img] Invalid template input type '%s' for label '%s'.",
                type(img_template).__name__, label,
            )
            return 0, 0

        if delay > 0:
            time.sleep(delay)

        img_src = self.window_part_shot(pos1, pos2, None, gray) if part == 1 else self.window_full_shot(None, gray)
        if img_src is None:
            logging.warning("Screenshot is None.")
            return 0, 0

        if img_src.shape[0] < img_template.shape[0] or img_src.shape[1] < img_template.shape[1]:
            logging.warning(
                "[find_img] Template '%s' size %s is larger than source image %s",
                label, img_template.shape, img_src.shape,
            )
            return 0, 0

        if img_src.dtype != img_template.dtype or img_src.ndim != img_template.ndim:
            logging.warning(
                "[find_img] Type mismatch: src=%s/%s, tpl=%s/%s",
                img_src.dtype, img_src.shape, img_template.dtype, img_template.shape,
            )
            return 0, 0

        if img_src.dtype not in (np.uint8, np.float32) or img_template.dtype not in (np.uint8, np.float32):
            logging.warning("[find_img] Invalid dtype src=%s tpl=%s", img_src.dtype, img_template.dtype)
            return 0, 0

        try:
            res = cv2.matchTemplate(img_src, img_template, cv2.TM_CCOEFF_NORMED)
            _, maxVal, _, maxLoc = cv2.minMaxLoc(res)

            if part == 1 and pos1 is not None:
                maxLoc = (maxLoc[0] + pos1[0], maxLoc[1] + pos1[1])

            if center:
                maxLoc = [
                    int(maxLoc[0] + img_template.shape[1] / 2),
                    int(maxLoc[1] + img_template.shape[0] / 2),
                ]

            return maxVal, maxLoc
        except Exception as e:
            logging.warning("[find_img] Failed (%s): %s", label, e)
            return 0, 0

    def find_game_img(self, img_template, part=0, pos1=None, pos2=None, gray=None, center=True, delay=0.03, threshold=0.9, label=None):
        """Find game image using preloaded numpy template."""
        if label is None:
            label = self.template_labels.get(id(img_template), "Unknown")

        if gray is None:
            gray = 0 if label in self.color_templates else 1

        start_time = time.perf_counter()
        maxVal, maxLoc = self.find_img(img_template, part, pos1, pos2, gray, center, delay, label)
        elapsed = (time.perf_counter() - start_time) * 1000.0

        if maxVal > threshold:
            if label not in self.exclude_log_templates:
                logging.debug('F.: "%s" value: %.4f, pos: %s, (%.2f ms)', label, maxVal, maxLoc, elapsed)
            return list(maxLoc)

        return False

    def find_game_img_count(self, img_template, part=0, pos1=None, pos2=None, gray=1, delay=0.03, threshold=0.9, label=None):
        """Return count of matched images (NMS-grouped to avoid duplicates)."""
        if label is None:
            label = self.template_labels.get(id(img_template), "Unknown")

        if delay > 0:
            time.sleep(delay)

        img_src = self.window_part_shot(pos1, pos2, None, gray) if part == 1 else self.window_full_shot(None, gray)
        if img_src is None:
            logging.warning("Screenshot is None.")
            return 0

        try:
            res = cv2.matchTemplate(img_src, img_template, cv2.TM_CCOEFF_NORMED)
            loc = np.where(res >= threshold)
            pts = list(zip(*loc[::-1]))
            if not pts:
                return 0

            min_dist_x = max(10, img_template.shape[1] // 2)
            min_dist_y = max(10, img_template.shape[0] // 2)
            kept = []
            for x, y in pts:
                if not any(abs(x - kx) < min_dist_x and abs(y - ky) < min_dist_y for kx, ky in kept):
                    kept.append((x, y))

            count = len(kept)
            logging.debug('Counted %d unique matches for "%s" with threshold %.2f', count, label, threshold)
            return count
        except Exception as e:
            logging.warning("[find_game_img_count] Failed (%s): %s", label, e)
            return 0

    def quit_game(self):
        self.clean_mem()
        logging.info("Quitting game and cleaning up.")
        sys.exit(0)

    def clean_mem(self):
        """No persistent GDI handles are retained; safe no-op for API compatibility."""
        pass

    def send_esc_down(self, getkey='d'):
        """Send ESC Key Down or Key Up."""
        key = win32con.WM_KEYDOWN if getkey == 'd' else win32con.WM_KEYUP
        logging.debug('Press "ESC"')
        win32api.PostMessage(self.hwnd, key, win32con.VK_ESCAPE, 0)

    def mouse_click_bg(self, pos, pos_end=None):
        """Background mouse click at pos (or random point inside [pos, pos_end])."""
        if pos_end is None:
            pos_rand = (int(pos[0]), int(pos[1]))
        else:
            pos_rand = (
                random.randint(int(pos[0]), int(pos_end[0])),
                random.randint(int(pos[1]), int(pos_end[1])),
            )

        # Throttle corner idle clicks (e.g. CLICK_FINISH2 = 1070, 120) to avoid flooding the message queue
        is_corner_idle = (
            ((pos_rand[0] <= 60 and 480 <= pos_rand[1] <= 540) or (pos_rand[0] >= 1000 and pos_rand[1] <= 150))
            and pos_end is None
        )
        if is_corner_idle:
            now = time.time()
            if now - self._last_corner_click < 0.6:
                time.sleep(0.1)
                return
            self._last_corner_click = now
            logging.debug("Click (%d, %d)", pos_rand[0], pos_rand[1])
            lParam = win32api.MAKELONG(pos_rand[0], pos_rand[1])
            win32gui.SendMessage(self.hwnd, win32con.WM_LBUTTONDOWN, 0, lParam)
            time.sleep(random.randint(25, 50) / 1000.0)
            win32gui.SendMessage(self.hwnd, win32con.WM_LBUTTONUP, 0, lParam)
            return

        logging.debug("Click (%d, %d)", pos_rand[0], pos_rand[1])
        lParam = win32api.MAKELONG(pos_rand[0], pos_rand[1])
        win32gui.SendMessage(self.hwnd, win32con.WM_LBUTTONDOWN, 0, lParam)
        time.sleep(random.randint(20, 80) / 1000.0)
        win32gui.SendMessage(self.hwnd, win32con.WM_LBUTTONUP, 0, lParam)

    def mouse_drag_bg(self, pos1, pos2, delay=0.04):
        """Background mouse drag from pos1 to pos2."""
        move_x = np.linspace(pos1[0], pos2[0], num=20, endpoint=True)
        move_y = np.linspace(pos1[1], pos2[1], num=20, endpoint=True)
        win32gui.SendMessage(self.hwnd, win32con.WM_LBUTTONDOWN, 0, win32api.MAKELONG(int(pos1[0]), int(pos1[1])))
        for i in range(20):
            x = int(round(move_x[i]))
            y = int(round(move_y[i]))
            win32gui.SendMessage(self.hwnd, win32con.WM_MOUSEMOVE, 0, win32api.MAKELONG(x, y))
            time.sleep(delay)
        win32gui.SendMessage(self.hwnd, win32con.WM_LBUTTONUP, 0, win32api.MAKELONG(int(pos2[0]), int(pos2[1])))
