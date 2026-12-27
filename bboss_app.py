"""B-Boss Macro v7  |  pip install keyboard mouse"""
import json
import queue
import sys
import hashlib
import os
import subprocess
import threading
import urllib.request
import webbrowser
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import keyboard
import mouse

BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
SAVE = BASE / "bboss_macro.json"
BG, CARD, LINE, RED, DARK, DIM = "#120407", "#1d080d", "#4a141f", "#c8102e", "#6e0a1a", "#a8767e"
MOUSE = {"mouse3": "middle", "mouse4": "x", "mouse5": "x2"}
MODES = {"v": "หัน V ไว", "heal": "ปั๊มยาลุกไว", **{f"c{n}": f"มาโคร {n}" for n in range(1, 6)}}
PLAYS = ["ครั้งเดียว", "กดค้าง", "เปิด/ปิด"]


def preset(keys, count):
    return dict(trigger="", keys=keys, count=count, gap=40, hold=30, play=PLAYS[0])

# ปุ่มตามตำแหน่ง (scan code) ใช้ได้แม้แป้นเป็นภาษาไทย
SCAN = {**dict(zip(range(2, 12), "1234567890")), **dict(zip(range(16, 26), "qwertyuiop")),
        **dict(zip(range(30, 39), "asdfghjkl")), **dict(zip(range(44, 51), "zxcvbnm"))}
THAI = str.maketrans("ๆไำพะัีรนยฟหกดเ้่าสผปแอิืท", "qwertyuiopasdfghjklzxcvbnm")


def key_name(e):
    return SCAN.get(e.scan_code) or (e.name or "").lower()

CLICKS = {"lmouse": "left", "rmouse": "right", "mmouse": "middle"}


def press(key):
    mouse.press(CLICKS[key]) if key in CLICKS else keyboard.press(key)


def release(key):
    mouse.release(CLICKS[key]) if key in CLICKS else keyboard.release(key)


def read_mgp(path):
    """แปลงไฟล์ .mgp เป็น (ปุ่มลัด, จำนวนรอบ, ขั้นตอน)"""
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp874")
    trigger, count, lines = "", 1, []
    for line in text.splitlines():
        key, _, value = line.strip().partition("=")
        key, value = key.lower(), value.strip()
        if key == "bindedkey":
            trigger = value.lower()
        elif key == "repeat":
            count = min(20, max(1, int(value)))
        elif key == "e" and value.startswith("{"):
            name, _, action = value.strip("{}").rpartition(" ")
            if action.lower() not in ("down", "up") or not name:
                raise ValueError(f"ไม่รู้จักคำสั่ง {value}")
            lines.append(f"{action.lower()} {name.lower()}")
        elif key == "e":
            number, _, unit = value.partition(" ")
            if unit.strip().upper() != "D":
                raise ValueError(f"ไม่รู้จักคำสั่ง {value}")
            lines.append(f"wait {int(number)}")
    if not lines:
        raise ValueError("ไม่พบขั้นตอนในไฟล์")
    return trigger, count, "\n".join(lines)


def parse(text, slot):
    steps = []
    for line in text.replace("{slot}", slot).splitlines():
        items = [line] if line.strip().lower().startswith("text ") else line.split(",")
        for item in filter(None, (i.strip() for i in items)):
            cmd, _, arg = item.partition(" ")
            cmd = cmd.lower()
            if cmd == "wait":
                arg = max(0, int(arg)) / 1000
            elif cmd != "text":
                if cmd not in ("tap", "down", "up"):
                    cmd, arg = "tap", item
                arg = arg.strip().lower().translate(THAI)
                if arg not in CLICKS:
                    keyboard.parse_hotkey(arg)
            steps.append((cmd, arg))
    return steps


LOGO = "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"
ICON = "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAATyklEQVR4nO2beZxcVZXHv/e+96qqq3pf0510yIIkhJBoZEAWWSZsAhEBAwqMQBhAAQFHPyMzDqA4wrgrSATcopGghDUKgwQMypJoopCFJGRfIEnv3dW113v3zh/3VXVXdyWpDo3DfJzz+eSTrnr17nu/c8/yu+fcKxgijzDXupjFHsCqmmnjwb4UzWkajgJaXECAGHrfe0E0aNv8uUfAGwiWgbvomJ71u6AQW05E4QBzLcFi7w/hqc3lgeCdGi4KCFGjgKzWuOj3JvJBogEbgSMEEsho3SPgsVgmffspiY17cxhzv8/jeQSsi8F7pXLGWSEpFkSENSaqPRTK0wgBiPfqzA8VbfSgBVpLpFUpLOLa25dS+soTo2t+l8MKPqCcVl6uOvqaKmk9mNaaLMoFYf1fAb0/McrQnoO0g0LQp7xrT+pb+6McZpH746XK6WdUW/ZzSa08Dy0EQv5vv/xoikYrC6HLhLR6PffMD0fXLdXMtYQGsSIyvdF2rDUCGrJoLeBvB14KhBDGwcyborXyjViDEAgpyIderdFKm2sjFA3KQQgNHW7Wm/Gh+Lp2W4Be7lh3VQirsUdnXYGwRxPfMJEC4RuX9jxUMo3OZtGuiUvCkgjHQdg2SAGewktn0J4LGoRjI0MhZMDxlaFKfrQAmUW5NcJp7HG4S8DVYkXt0eOEJ9YLIco9E+VH3+elREiB9hQqlUal0ggBVlUFgXHNhCaNp+yIiYQmjMNpasBprEOGQwjLQmeyZNs7yezrJLl1B4nXNxBfu5Hs3naEbWNVREZkERq0hUBrHdOWnmZrLS4PS6sirl1PIKxRAy0EwpIGdDyBSmewwiHKjphIxYc+QOWJxxCZNZ3QpFZkWWhEQ6d376X3+Zfp+PljRF9ehQyHkI5TkjUIEB7Ki0i7Iq69y8Xy6hm/KxPyzJRWHvDOFSAlQghUKo0XT2BFwkRmTKX6rJOpPv0kIrOOGg5Y+aZcMIu5v3M2af4XUg7EC6XpeOhJdv7bN8h292KFQ2ivJJfwQkJaSa2eEyuqZ+yzEE2uCX6HbP7mxcCLJdDZLKHJh1H70TOou+hsyo97v7meg+Z5Bp8YwCmkND6/H9FKDQRL3/dzykis28TG868h09aBCAZAHdgdDGMUwkO3iT9Xz9SKkUfUvPhBzYvF0Z6i4tiZNM6bS90FZ2HXVheCxo/oojhQFU+SaevA7e7F7YmC1ti1VQQPG4vTUFccTDaLcByiL/6J9edeZRRQYjyQCGzvHcy8sC1UMoWXTFFx4jG03DKP2vPPQFjWAGhh0pwQAq01eXqhFKmdbxP702piK1eT3LKD9I63yOztQCVT6EzGPCMQwK6touqU4zjsv75IoKUpnx4BhOOgXY/KU4+j+uxT6H5qKXZ1RUmu4KG1fUjg/dzsdvUSOnwCY2/9DI2fuhBhDwAXUhpFKIXW2nweNIT2FKmtO4n9ZQ3Rl1fRv2oNKBe7phrhWIhAxE/7Gq+vn30LH8bt62fq4w+YWDDUirSmevYJdD3+7H4tbBgMDiHnCylRWRcvmaTpussYf+fncBpqBwG3DHCtzWfLQgDx1evpX/E6Y675pHEbx6b69JOoPv0kAGKvvcHbd8+n+6mlyPKIUVzuoZZFoLqR2Kq1uF09OI11BVaAv1Jxmhryzy5VRsT4hGVMXoYCHLHwu0z+4VdxGmp9/zbXEWZ2TRq0SKzfzJarv8i6Uz/Jts/eQfLNbWYwpQxIzwOtKf/AUUx55D5qLzgLrz+GsApfTaXTBMY2YVdX+oFz0Cz7rNHt6fVTYelGXbIFCCnxEkkCzQ1MeWQ+5R+cXmjquXfxZ92Lxnjr6/fT9sBDuD1RrPIwTkMtsiw4MOggt1CZLNKxabhkDl2Lny4AISyJSiapv/g8RMDJP2PgByawxv66zmhjBE5dmgKEQGWy2DVVHLnkx4SPOgLtuoau5pFr/2Utepe+zI7P/yfxtRuxqypx6mvJdvdSefJxBCeMG0hhgx9hmZQWX7PBDJWzbl+ZkQ9MZ8x1l4IfTwY/V0iB19dP3wuvYoXLSuUCI1OAzmSYfP/XioNXCqQErdl1+3d4+5sPAuDU16E9z5i58qj/xBz/97rQ+XxQKpmi6/FnkaGgASElOusigwEOv/8uQ3s9VeAe2lMI26JtwaOkNu/Arq3Ou+SoKEBYFm5vlPqLz6V2zmy06xWAz82m29fPlnn/Stfjz2DX1Ji057rGepIpyqZMpnbObH/MwtnXSiEsi64nnyOxbhN2TaWxAqVQySRHPPQ9yo+dWQS8h7AtUpu389bd87HKIyNaHJWkALRGWJKmqy/2I++ga8rMXLatk40XXkf/q3/Fqa9Hu67J+T5YN5Gg/tLzsSrLh/svIIREZ7Psm78Q4VggLUinUekMkx+8m7q55w67L/fZ7e7lzUtvweuJYlWER2T+cLAs4Pt+oKWJyMxpfv6XecUgwO3rZ+OFnya6/DXshloz60Pvb26i8YqLTHwakqO154EU9Dy9jP7lr2FXVxlWCRyx8Ls0Xvnx4eBdF2FZZPd1sOFj1xJ/fT1WZWTE4EtSgHZd7LoarMrywhf38/C2G24n+uoqnPpadNYtvN2SeP1x6i44i2BrszHPocFPSrTnsef7P0MGA2S7egiOHcO0p39G3dxzjMvlmKW/YBK2TWzVGt4443JfaRX5esLoKkBrE4X7oniJ5MDXfvrrXvI8nYue8sFnh9/ueljlYZqu+YSPdsh1nyr3Pf8K0Zf+jEqlqT1vNtNf/BWVJx2T9/HBykII9v3wl6w/+wqSW3a+I/AlKUAGA6R37yWxZqPP7gaIRuevfwuWpNhaSlgWXn+c6rNOJvL+acNTn/YBac3O276NjISYdO9XmPrEAwTGNhWavdaoVJre515izfEXsvn6L6CSKayKyCGVxkpXAOSZ3Z57FuQJh3Zdo5xwCOUmi3NvP3g2f/qy/OeCy8qwxe4lzxMa38L7Vz7NmOsvN79TugA8QpBt7yK2cg3hIw+n4YKPERjXgtfXj9vbb55/gKX0AeGtqJ5xUBUKKXGj/bT+x0203nFT/vvMvg42XXIjsVVrEaGBdbiQEi+eoPwfZjJ92SKfIhd/wfTuvQRbmw1W1zOlsxzw/AuIYcTJ7emjf8VrtP/8MbqXLEUIiSwLjnIW8EUrhVVRzu6v3cuGj11L929eILVlJyhN1T+egMpk8oVOM6qJ/o1XfRxh2wfMzcHWZrTrmXW9bfn1Q0Ov8/988DrjF0+1xq6pouYjpzLlV/cy9dH7cZob8WKJYSn2YFKSBeR/7FsCQmLXVoHWeP1xZDAw6EcCnckSaGlk5sqnsKoqC1duvuRmaigpyuxpI7OnnWx7JyqeRIQCBMc1UzZ1cmEpbVBFWFgW6e27WX/uPNI73kKUhQw7LUFGtBzWSmFXVZiaUjIFgAwFC8xVWBI3nqDuorOxqiqLEp9cfABwO3uIvvoX+pYtJ/aXtaS37cbt60el0waEkMiyEMFxY2j650tovnlevh6RT49Zl+DEVt638Dusm31ZyeBHrAAYmDkGB6nB110Pq6Kc+k98NKeSIQNgUt+LK+j45ZP0LVtOevcetOsiAwFEIIBwbOyA41uNaYSkd+1h2+dvRyVTjPvSjQW0WDg22vUo/+DRNFwyh7YfPVzymuDQO0B6eC1eWBIVT1B5wiwiM6YWzDTkIj8k1m1iw3lX0/6zxbid3dhVFTh1NchI2MQB37zNQsqQHxkKYkdq6Fi0BJVMmXELAqV5p7oLzsyPUYqMbgtMCLTrUX/Jeebvoabov9Te+b/AjfdilYdRWReVyqCV34Pez4vnxtJKFSU+uYpxcGJrfs1RSmls9NpgQqDSGQJjx1Bzzmnmq6Hrdssi295F/PUNVMyahSwLodJpsp09ZPe2oz3PUO4iZW0hBV4mQ2hiqyFAShfN/cJxjHsOoeX7k1FTgLBtvP4YleefgdNUP5z5+bNhVVUw7ZkFWOEgINCeh9sTJf76G7Q9+DDdz7yIVR4ebgnC1AbqLz4XyC3DBy2QMF7g9UZRyfRwF9mPjIoLCNtCJRIoN0XdBWcNdHaHiFYKGQxgV1eYYBdwkGUhAi2N1JxzGlOffJDm6y/Hi8YKMoewTN+hfNZ06i8+b1hsMYObmJTctA0Vj5fMB96ZBfhcPtvZQ/joKRz+HzdS+9HTAV089UnTK0xt2k5iwxZSW3eQ3r0XlUyBhtCkVtzeaGEQy3WCPMWEb9yK9NtfwxTgx4De3786ouXBISsgVyHWSjH2C9fQettNw5bMefGJ0Nvf+hEdDz1B5q19uL3RgZa47x5aK4TjFFR2hGWR7exkwt23UjX7xOLglUb464Xe517CioRLrgwdkgKEbeP19RMY28Sk++7MBz1TLhs+8whBevce3vraD/BiCazysCFUgzZFmIEZaJRi8numo5OW669g7K2fKU6q8BUnLdp/8RiZXXtwGmpRmeHL81FRgLBt3J4+yo+dwZRF95gqbyZjfHooeAbqfd1LnseLxnDqa1CZ7IEXLX5rPdvRSdO8S5h075eLVpKBgbJceyf75v8SEQzg9sWQoUBJaXBkjRHbwu3po+rU45j2zAKCE8ah0gZ8/4rXSO9820c9iBpLCUrR/eRShC1RB2NnPshsZzctN1/N+3789Xx/sRggrUy+3/3le0hu30qwtYXyY2cgHHt0s4CwJF40TmTWUUxZPB+7uhKVziCDAdoXPMqmy24p0vc3a/7E+s3EVq5GhsNwgJkXto1Op1HJFBO++SUmfu/2QReLgPfL811P/I49D/yUujkf4ehXFjPttz/FikRKIkOlKcBf4dl11UxZ9H3smiq0D75j4RNsuupmQpMPG9az0z6h6V22Arevv6iL5MYXto3b3YtdV8PUx+9n7BeuGQhkRcGb8nxs5Rq2XvclpB2g+bNX4DTUoUv0/5IVIKTEjSUY/9XPEzp8AjqdQQQDRP/4Z7becBvCChKa1FoAGjC7DIG+37+6X34ubAtcj2xnNzXnnsbRf3yEmo+cmq877h+8RXLjVt685Aa8/hh2ZQ3B1hYz60OzxDtSgDQkpPKEWTRecaF5eMDBi8bYeuMdJgghB7E3H6S/FyDb3kX8tTeQodAQ5ZjCh9vViywPM+m+OzlyyY8JHjZ2v9HegHcN+A1b2DDnajJ7O7ArInixOKntu819njfwHgeRg3eGpOH4jVfORdi2CXq2RcfDS0is3UBgTCNeIomXSOVJCwx0jJIbtpBt78rXDXKz6kVjIAQNl55P61duITT5MJ/NURy8T4aEbRN9ZRWbLr2ZbHsXVsQsqIRtse2G2wkf9T4ybZ240ZjpYB0kEB5YAcIUG5zGOqpmn2C+8s2r99kXEbbZnWGVBYm+vBKdySICjgl+fixw+/rRmQyyohzluvmtNJUnH8u4Wz9D9ZkfNvhys14sZvnBVNgWnb/6DVuvvw2dzhjCk2vNOw7Zjm56nv0DwraNwkuQgzRGJCqdJjRhHMHxLf5X5hZTf5OARoZCJDduY8s1t5LZ227qen5Q6136MiBwe3pR8QQVJx7DlF//gOkvLDLglSqsAg8R7XqDGq/fZdM//Qt4nl8AHZRStTaFlKoKZLisJPBwEAsQArSrsGuqBra7+KZdc85pdD//ArIshLAkdnUFnb9+muhLKwlObEVnXZIbt5Du2EuoZTzVs0+g4VMX5neEAMVpbU4GzXpqy0623XQHPf/9B5zaanS+PzFUWxrtjaxPcHAm6Bc5gPweQLSm+cYryOxtp33Bo7i9URN4LIvUjrdIv72PQHMjVaccR+2c06k87fh86dsA97fOFAOf93VjEW0/eYRdt3+bbHsXTn3NO+oCFYV3wKqwEOh0huBhY5mx8imsSHhYhTe9aw+JtRvJdvaAEDj1NYQmthKcMK6AGJm+3vAq8MAPdJ42AyTWb2bXv3+LriVLscojSH9nyGiLrWH/2+T8Wlxq2y7iq9ZSefKxBS+plSI4viUfH4bdnmtm+rX+/T0jN2au3b3nngXsu28hbk+fMfncXqJRFg3athDigBslhTHZvfMXUnnKcQPF0Fy3RmmzvX3wLT5vPzBowxlywL2+ftp/8Rh771tI8s1t2FUV2NWV7wrwnFgIUdJWWdMQiTH5gbtomjcXPIVG75epFZUhjYycZPd10LHoKdp+8gjJDZuR4TJkWShfDX43ZPBWWVvDakeIMz0zjUVzkdYaK1LG9pu/jIrFab7pyrymCvb9GngMsEHzMdcbzLtOJkt0+V/pevQZun/zAumde5DhEHZdDdorXvUdTRGgHCEsV+vVNoJlEnGmRiP2t79Ma39Lm2D7575K99O/p+Xmq6g69UMl59zMnnbiq9fTt2w5fctWkHhjEyqVxoqEceqr91vufjdEo5Fm9/mykR2Y8P3ajfYjhKBs6mQqTvggkZlH4jTWYVWUIxwblUjh9feTbesiuWUHifWbSW3aTqatE53JIkNBwx+kLLJN/t0GX3hgQgAsr575kxphzSv1yIywpGnjJ1PoVNrsBc7ldX/LC57Kd4Kk4yCCAaTjgBQmAI5wN9doiUa7NcKxe7T30+N7V1/9zg5N5c7/5A4zmca+caXcKUOdu3ZoB51GU4odmpIwVx4fX9eWUt7lQSFErjNX0ojKbIjWrt/D83l9vq/nmk2Sf2szLybm2Bw6KIRIKe/y4+Pr2mCulILFnmau9eHouqV9yru2TEjLQUqNdnWpi+r3sBi7066DlGVCWn3KuzZ/ZpDF3v8fnS288e/48HRO/t6Oz/8PVOJmpjpYSyAAAAAASUVORK5CYII="


VERSION = "7.3"
LATEST = "https://api.github.com/repos/ksexodus-source/BBossMacro/releases/latest"


def number(version):
    return tuple(int(x) for x in version.lstrip("vV").split("."))


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "BBossMacro"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("B-Boss Macro")
        self.resizable(False, False)
        self.configure(bg=BG)
        self.option_add("*Font", ("Leelawadee UI", 10))
        self.logo = tk.PhotoImage(data=LOGO)
        self.iconphoto(True, tk.PhotoImage(data=ICON))
        self.data = self.load()
        self.events, self.active, self.hooks, self.down = queue.Queue(), {}, [], set()
        self.sending, self.pressed, self.waiting, self.recorder, self.running = set(), set(), None, None, False
        self.build()
        keyboard.hook(lambda e: self.on_input(key_name(e), e.event_type == "down"))
        mouse.hook(self.on_mouse)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(30, self.poll)
        self.check_update()

    # ---------- อัปเดต ----------
    def check_update(self, manual=False):
        def work():
            try:
                release = json.loads(fetch(LATEST))
                if number(release["tag_name"]) > number(VERSION):
                    self.events.put(("update", release))
                elif manual:
                    self.events.put(("info", "เป็นเวอร์ชันล่าสุดแล้ว"))
            except (OSError, ValueError, KeyError):
                if manual:
                    self.events.put(("info", "เช็กไม่ได้ หรือยังไม่มี Release"))

        threading.Thread(target=work, daemon=True).start()

    def update_app(self, release):
        tag = release["tag_name"]
        if not messagebox.askyesno("มีเวอร์ชันใหม่", f"อัปเดตเป็น {tag} ตอนนี้ไหม"):
            return
        if not getattr(sys, "frozen", False):
            webbrowser.open(release["html_url"])
            return
        self.stop()
        try:
            asset = next(a for a in release["assets"] if a["name"] == "BBossMacro.exe")
            data = fetch(asset["browser_download_url"])
            digest = asset.get("digest")
            if len(data) != asset["size"] or (digest and digest != "sha256:" + hashlib.sha256(data).hexdigest()):
                raise ValueError("ไฟล์ที่โหลดมาไม่สมบูรณ์")
            (BASE / "update.new").write_bytes(data)
            exe = Path(sys.executable).name
            (BASE / "update.bat").write_text(
                '@echo off\ncd /d "%~dp0"\nfor /l %%i in (1,1,30) do (\n'
                f'  ping -n 2 127.0.0.1 >nul\n  move /y update.new "{exe}" >nul 2>&1 && goto ok\n)\n'
                f':ok\nstart "" "{exe}"\ndel "%~f0"\n', encoding="mbcs")
            subprocess.Popen(["cmd", "/c", str(BASE / "update.bat")], creationflags=0x08000000,
                             env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        except (OSError, ValueError, KeyError, StopIteration) as error:
            messagebox.showerror("อัปเดตไม่ได้", str(error) or "ไม่พบ BBossMacro.exe ใน Release")
            return
        self.close()
        return True

    # ---------- ข้อมูล ----------
    def load(self):
        try:
            return json.loads((BASE / "bboss_macros.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        data = {"rec_key": "f10", "stop_key": "f12", "macros": [
            dict(preset("v", 4), name=MODES["v"], slot="1"),
            dict(preset("h, {slot}, space", 1), name=MODES["heal"], slot="1")]}
        try:  # ดึงค่าจาก v6
            old = json.loads((BASE / "bboss_macro.json").read_text(encoding="utf-8"))
            found = [dict(old[k], name=MODES[k], slot=old.get("slot", "1"))
                     for k in MODES if old.get(k, {}).get("keys")]
            data.update(macros=found or data["macros"], rec_key=old.get("rec_key", "f10"),
                        stop_key=old.get("stop_key", "f12"))
        except (OSError, ValueError):
            pass
        return data

    def save(self):
        (BASE / "bboss_macros.json").write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        self.refresh()

    # ---------- หน้าตา ----------
    def button(self, parent, text, command, color=CARD):
        return tk.Button(parent, text=text, command=command, bg=color, fg="white", relief="flat",
                         activebackground=RED, activeforeground="white", width=14, pady=3)

    def build(self):
        menu = tk.Menu(self)
        for title, items in (
                ("ไฟล์", (("นำเข้า .mgp", self.import_mgp), ("ออก", self.close))),
                ("ตั้งค่า", (("ตั้งปุ่มอัด", lambda: self.set_key("rec_key")),
                            ("ตั้งปุ่มหยุด", lambda: self.set_key("stop_key")))),
                ("ช่วยเหลือ", (("วิธีใช้", self.help), ("เช็กอัปเดต", lambda: self.check_update(True))))):
            sub = tk.Menu(menu, tearoff=0)
            for label, command in items:
                sub.add_command(label=label, command=command)
            menu.add_cascade(label=title, menu=sub)
        self.config(menu=menu)
        tk.Label(self, image=self.logo, bg=BG).grid(row=0, column=0, columnspan=2, pady=(10, 4))
        self.listbox = tk.Listbox(self, width=26, height=12, bg=CARD, fg="white", relief="flat",
                                  selectbackground=RED, highlightthickness=1,
                                  highlightbackground=LINE, activestyle="none", exportselection=False)
        self.listbox.grid(row=1, column=0, padx=(10, 6), pady=6, sticky="ns")
        self.listbox.bind("<Double-Button-1>", lambda _: self.edit())
        side = tk.Frame(self, bg=BG)
        side.grid(row=1, column=1, padx=(0, 10), pady=6, sticky="ns")
        for text, command in (("สร้างใหม่", self.new), ("แก้ไข", self.edit), ("ลบ", self.delete),
                              ("นำเข้า .mgp", self.import_mgp)):
            self.button(side, text, command).pack(pady=2)
        self.run_btn = self.button(side, "▶ Start", lambda: self.stop() if self.running else self.run(), RED)
        self.run_btn.pack(side="bottom", pady=2)
        self.status = tk.Label(self, bg=DARK, fg="white", anchor="w", padx=8, width=1)
        self.status.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.refresh()
        self.say("Stopped")

    def say(self, text):
        self.run_btn.config(text="■ Stop" if self.running else "▶ Start",
                            bg=DARK if self.running else RED)
        self.status.config(text=f"{text}   |   v{VERSION}")

    def refresh(self):
        chosen = self.selected()
        self.listbox.delete(0, "end")
        for m in self.data["macros"]:
            self.listbox.insert("end", f" {m['name']}  [{m['trigger'].upper() or '-'}]")
        if self.data["macros"]:
            self.listbox.selection_set(min(chosen or 0, len(self.data["macros"]) - 1))

    def selected(self):
        picked = self.listbox.curselection()
        return picked[0] if picked else None

    def help(self):
        messagebox.showinfo("วิธีใช้", "สร้างหรือนำเข้ามาโคร ตั้งปุ่มลัด บันทึก แล้วกด Start\n"
                            f"ปุ่มอัด: {self.data['rec_key'].upper()}   ปุ่มหยุด: {self.data['stop_key'].upper()}")

    # ---------- จัดการมาโคร ----------
    def new(self):
        self.editor(None, dict(preset("", 1), name="มาโครใหม่", slot="1"))

    def edit(self):
        i = self.selected()
        if i is not None:
            self.editor(i, self.data["macros"][i])

    def delete(self):
        i = self.selected()
        if i is not None and messagebox.askyesno("ลบ", f"ลบ {self.data['macros'][i]['name']} ?"):
            self.stop()
            del self.data["macros"][i]
            self.save()

    def import_mgp(self):
        path = filedialog.askopenfilename(filetypes=[("Macro", "*.mgp"), ("ทุกไฟล์", "*.*")])
        if not path:
            return
        try:
            trigger, count, steps = read_mgp(path)
            parse(steps, "1")
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("นำเข้าไม่ได้", str(error))
            return
        self.editor(None, dict(preset(steps, count), trigger=trigger, name=Path(path).stem, slot="1"))

    def editor(self, index, m):
        self.stop()
        win = tk.Toplevel(self, bg=BG, padx=10, pady=10)
        win.title("แก้ไขมาโคร")
        win.transient(self)
        win.grab_set()

        def label(text, row):
            tk.Label(win, text=text, bg=BG, fg="white").grid(row=row, column=0, sticky="w")

        def entry(value, row):
            box = tk.Entry(win, bg=CARD, fg="white", insertbackground="white", relief="flat")
            box.insert(0, value)
            box.grid(row=row, column=1, sticky="ew", pady=2)
            return box

        label("ชื่อ", 0)
        name = entry(m["name"], 0)
        trigger = tk.StringVar(value=m["trigger"])
        label("ปุ่มลัด (คลิกเพื่อตั้ง)", 1)
        key_btn = self.button(win, m["trigger"].upper() or "ตั้งปุ่ม", lambda: self.capture(got))
        key_btn.grid(row=1, column=1, sticky="ew", pady=2)

        def got(key):
            if key in (self.data["rec_key"], self.data["stop_key"]):
                return
            trigger.set("" if key == "esc" else key)
            key_btn.config(text=trigger.get().upper() or "ตั้งปุ่ม")

        steps = tk.Text(win, width=34, height=8, bg=CARD, fg="white", insertbackground="white",
                        relief="flat")
        steps.insert("1.0", m["keys"])
        steps.grid(row=2, column=0, columnspan=2, pady=4, sticky="ew")
        rec_btn = self.button(win, "● อัดมาโคร", lambda: self.record(steps, rec_btn))
        rec_btn.grid(row=3, column=0, columnspan=2, sticky="ew")
        label("จำนวนรอบ", 4)
        count = entry(m["count"], 4)
        label("หน่วง (ms)", 5)
        gap = entry(m["gap"], 5)
        label("กดค้าง (ms)", 6)
        hold = entry(m["hold"], 6)
        label("ช่องยา {slot}", 7)
        slot = ttk.Combobox(win, values=list("1234567890"), state="readonly")
        slot.set(m["slot"])
        slot.grid(row=7, column=1, sticky="ew", pady=2)
        label("โหมด", 8)
        play = ttk.Combobox(win, values=PLAYS, state="readonly")
        play.set(m["play"])
        play.grid(row=8, column=1, sticky="ew", pady=2)

        def close():
            self.end_record()
            self.waiting = None
            win.destroy()

        def ok():
            self.end_record()
            try:
                new = dict(name=name.get().strip() or "มาโคร", trigger=trigger.get(),
                           keys=steps.get("1.0", "end").strip(), slot=slot.get(), play=play.get(),
                           count=max(1, int(count.get())), gap=max(10, int(gap.get())),
                           hold=max(10, int(hold.get())))
                parse(new["keys"], new["slot"])
            except (ValueError, KeyError) as error:
                messagebox.showerror("บันทึกไม่ได้", str(error), parent=win)
                return
            if index is None:
                self.data["macros"].append(new)
            else:
                self.data["macros"][index] = new
            close()
            self.save()

        self.button(win, "บันทึก", ok, RED).grid(row=9, column=1, sticky="ew", pady=(8, 0))
        self.button(win, "ยกเลิก", close).grid(row=9, column=0, sticky="ew", pady=(8, 0), padx=(0, 6))
        win.protocol("WM_DELETE_WINDOW", close)

    # ---------- ปุ่มและการอัด ----------
    def on_input(self, name, down):
        if not down:
            self.pressed.discard(name)
        elif name not in self.pressed:
            self.pressed.add(name)
            self.events.put(name)

    def on_mouse(self, e):
        if isinstance(e, mouse.ButtonEvent):
            for name, button in MOUSE.items():
                if e.button == button:
                    self.on_input(name, e.event_type != "up")

    def capture(self, callback):
        self.waiting = callback
        self.say("กดปุ่มที่ต้องการ (ESC = ยกเลิก/ล้าง)")

    def set_key(self, which):
        self.stop()

        def got(key):
            others = {self.data["rec_key"], self.data["stop_key"]} | {m["trigger"] for m in self.data["macros"]}
            if key != "esc" and key not in others:
                self.data[which] = key
                self.save()
            self.say(f"ปุ่มอัด {self.data['rec_key'].upper()} / ปุ่มหยุด {self.data['stop_key'].upper()}")

        self.capture(got)

    def record(self, box, btn):
        if self.recorder:
            self.end_record()
            return
        events = []

        def grab(e):
            if key_name(e) not in (self.data["rec_key"], self.data["stop_key"]):
                events.append(e)

        self.recorder = (keyboard.hook(grab), events, box, btn)
        btn.config(text=f"■ หยุดอัด ({self.data['rec_key'].upper()})", bg=RED)
        box.config(state="disabled")

    def end_record(self):
        if not self.recorder:
            return
        hook, events, box, btn = self.recorder
        self.recorder = None
        keyboard.unhook(hook)
        lines, last, held = [], None, set()
        for e in events:
            key = key_name(e)
            if (e.event_type == "down") == (key in held):
                continue
            held ^= {key}
            if last is not None:
                lines.append(f"wait {int((e.time - last) * 1000)}")
            lines.append(f"{e.event_type} {key}")
            last = e.time
        lines += [f"up {key}" for key in held]
        box.config(state="normal")
        if lines:
            box.delete("1.0", "end")
            box.insert("1.0", "\n".join(lines))
        btn.config(text="● อัดมาโคร", bg=CARD)

    def poll(self):
        while not self.events.empty():
            key = self.events.get()
            if isinstance(key, tuple):
                if key[0] == "info":
                    messagebox.showinfo("อัปเดต", key[1])
                else:
                    if self.update_app(key[1]):
                        return
            elif self.waiting:
                callback, self.waiting = self.waiting, None
                callback(key)
                if not self.waiting:
                    self.say("Stopped")
            elif key == self.data["stop_key"]:
                self.end_record() if self.recorder else self.stop()
            elif key == self.data["rec_key"]:
                grabbed = self.grab_current()
                if self.recorder:
                    self.end_record()
                elif grabbed:
                    for child in grabbed.winfo_children():
                        if isinstance(child, tk.Button) and "อัด" in child["text"]:
                            child.invoke()
        self.after(30, self.poll)

    # ---------- Run / Stop ----------
    def run(self):
        self.stop()
        try:
            used = {self.data["rec_key"], self.data["stop_key"]}
            for m in self.data["macros"]:
                trigger = m["trigger"].translate(THAI)
                if not trigger:
                    continue
                steps = parse(m["keys"], m["slot"])
                if not steps or trigger in used:
                    raise ValueError(f"{m['name']}: ปุ่มลัดซ้ำ หรือขั้นตอนไม่ถูกต้อง")
                used.add(trigger)
                handler = self.handler(trigger, steps, m)
                if trigger in MOUSE:
                    def listen(e, h=handler, button=MOUSE[trigger]):
                        if isinstance(e, mouse.ButtonEvent) and e.button == button:
                            h(e.event_type != "up")
                    mouse.hook(listen)
                    self.hooks.append(lambda f=listen: mouse.unhook(f))
                else:
                    hook = keyboard.hook_key(trigger, lambda e, h=handler: h(e.event_type == "down"),
                                             suppress=True)
                    self.hooks.append(lambda x=hook: keyboard.unhook(x))
            if not self.hooks:
                raise ValueError("ยังไม่มีมาโครที่ตั้งปุ่มลัด")
        except (ValueError, KeyError) as error:
            self.stop()
            messagebox.showerror("Start ไม่ได้", str(error))
            return
        self.running = True
        self.say("● Running")

    def stop(self):
        for flag in list(self.active.values()):
            flag.set()
        for unhook in self.hooks:
            unhook()
        self.hooks, self.down, self.running = [], set(), False
        self.say("Stopped")

    def handler(self, trigger, steps, m):
        def on_press(pressed):
            if trigger in self.sending:  # ปุ่มที่มาโครกดเอง ส่งผ่านให้เกม
                if not pressed:
                    self.down.discard(trigger)
                return True
            if not pressed:
                self.down.discard(trigger)
                if m["play"] == PLAYS[1] and trigger in self.active:
                    self.active[trigger].set()
            elif trigger not in self.down:
                self.down.add(trigger)
                if trigger in self.active:
                    if m["play"] == PLAYS[2]:
                        self.active[trigger].set()
                else:
                    flag = self.active[trigger] = threading.Event()
                    threading.Thread(target=self.play_macro, args=(trigger, steps, m, flag),
                                     daemon=True).start()
            return False

        return on_press

    def play_macro(self, trigger, steps, m, flag):
        held = []
        try:
            while not flag.is_set():
                for cmd, arg in steps * m["count"]:
                    if flag.is_set():
                        break
                    if cmd == "wait":
                        flag.wait(arg)
                    elif cmd == "text":
                        keyboard.write(arg, delay=0.02)
                    elif cmd == "down":
                        self.sending.add(arg)
                        press(arg)
                        held.append(arg)
                    elif cmd == "up":
                        release(arg)
                        flag.wait(0.02)
                        self.sending.discard(arg)
                        if arg in held:
                            held.remove(arg)
                    else:
                        self.sending.add(arg)
                        press(arg)
                        flag.wait(m["hold"] / 1000)
                        release(arg)
                        time.sleep(0.02)
                        self.sending.discard(arg)
                        flag.wait(m["gap"] / 1000)
                if m["play"] == PLAYS[0]:
                    break
                flag.wait(m["gap"] / 1000)
        finally:
            for key in held:
                release(key)
                self.sending.discard(key)
            self.active.pop(trigger, None)

    def close(self):
        self.stop()
        keyboard.unhook_all()
        mouse.unhook_all()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
