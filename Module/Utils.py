import logging
import subprocess
import time
from Module.loadconfig import config


class GameUtils:
    def __init__(self, gui, pid, displayChat=0):
        self.__gui = gui
        self.__pid = pid
        self._displayChat = displayChat
        self._last_activity_time = time.time()
        self._last_chat_check_time = 0.0
        self._cached_chat_detected = False
        self.__total = 0

    def set_total(self, total):
        self.__total = total

    def detectAssistance(self):
        position1 = self.__gui.find_game_img(
            self.__gui.templates['IMAGE_COOP2_SEAL'],
            part=1,
            pos1=(self._displayChat + 455, 135),
            pos2=(self._displayChat + 495, 175),
        )
        position2 = self.__gui.find_game_img(
            self.__gui.templates['IMAGE_CHATSTICKER'],
            part=1,
            pos1=(self._displayChat + 560, 300),
            pos2=(self._displayChat + 607, 397),
        )

        # Throttle full-screen IMAGE_CHATDETECT check to once every 1.5s to save CPU
        now = time.time()
        if now - self._last_chat_check_time >= 1.5 or position2:
            self._cached_chat_detected = bool(
                self.__gui.find_game_img(self.__gui.templates['IMAGE_CHATDETECT'])
            )
            self._last_chat_check_time = now
        position3 = self._cached_chat_detected

        values = config.get('VALUE', {})
        wq_jade = values.get('WQ_JADE', False)
        wq_coin = values.get('WQ_COIN', False)
        wq_sushi = values.get('WQ_SUSHI', False)
        wq_food = values.get('WQ_FOOD', False)
        idle_timeout_minutes = values.get('IDLE_TIMEOUT_MINUTES', 15)
        idle_timeout_seconds = idle_timeout_minutes * 60

        if self._displayChat == 0 and position3:
            self._displayChat = 525
            self.__gui.recheckRect()
            logging.info('External chat detected.')
            self.reset_idle_count()

        if (not position3) and position2:
            self.__gui.mouse_click_bg(position2)
            self._displayChat = 0
            self.__gui.recheckRect()
            logging.info('ChatPanel detected, closed!')
            self.reset_idle_count()

        if position1:
            should_accept = (
                (wq_jade and self.__gui.find_game_img(self.__gui.templates['IMAGE_WQ_JADE']))
                or (wq_coin and self.__gui.find_game_img(self.__gui.templates['IMAGE_WQ_COIN']))
                or (wq_sushi and self.__gui.find_game_img(self.__gui.templates['IMAGE_WQ_SUSHI']))
                or (
                    wq_food
                    and (
                        self.__gui.find_game_img(self.__gui.templates['IMAGE_WQ_FOODDOG'])
                        or self.__gui.find_game_img(self.__gui.templates['IMAGE_WQ_FOODCAT'])
                    )
                )
            )
            if should_accept:
                logging.info("Accept wanted quest!")
                self.__gui.mouse_click_bg((self._displayChat + 757, 368))
                screenshot = self.__gui.takescreenshot('คนเหลี่ยมๆ')
                self.create_file2(data=screenshot)
                self.reset_idle_count()
            else:
                logging.info("Refuse to accept the invitation for the wanted seal.")
                self.__gui.mouse_click_bg((self._displayChat + 757, 461))
                self.__gui.takescreenshot('คนเหลี่ยมๆ')
                self.reset_idle_count()

        # Check if idle timeout has been reached
        idle_time = time.time() - self._last_activity_time
        if idle_time >= idle_timeout_seconds:
            logging.info("Idle timeout reached (%s minutes). Exiting.", idle_timeout_minutes)
            self.create_file(str(self.__total))
            subprocess.run(
                ['taskkill', '/F', '/PID', str(self.__pid)],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return

    def reset_idle_count(self):
        """Reset the idle timer whenever there is bot activity."""
        self._last_activity_time = time.time()

    def create_file(self, data='0'):
        temp = f"runprocess/temp{self.__pid}.txt"
        try:
            with open(temp, "w", encoding="utf-8") as file:
                file.write(data)
        except Exception as error:
            logging.error("create_file error: %s", error)

    def create_file2(self, data='False'):
        temp = f"runprocess/wanted{self.__pid}.txt"
        try:
            with open(temp, "w", encoding="utf-8") as file:
                file.write(data)
        except Exception as error:
            logging.error("create_file2 error: %s", error)
