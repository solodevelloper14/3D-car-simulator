from pathlib import Path
import json
import subprocess
import sys
import customtkinter as ctk
from cars import CARS
from math import pi

CONFIG_PATH = Path(__file__).resolve().with_name("simulator_config.json")

def calc_hp(torque_points):
    best_hp = 0.0
    for rpm, nm in torque_points:
        kw = nm * rpm * 2 *pi/60000
        hp = kw / 0.7355
        if hp > best_hp:
            best_hp = hp
    return round(best_hp)

class LauncherWindow(ctk.CTk):
    def __init__(self, on_start):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        self.on_start = on_start
        self.title("GT3 Simulator — Setup")
        self.geometry("760x500")
        self.resizable(False, False)
        self.configure(fg_color="#080a0d")
        self.car_keys = list(CARS.keys())
        self.selected_car = ctk.StringVar(value=self.car_keys[0])
        self.wing_var = ctk.IntVar(value=7)
        self.auto_brake_var = ctk.BooleanVar(value=True)
        self.brake_front_var = ctk.DoubleVar(value=0.62)

        self._build_layout()
        self._refresh_car_card(self.selected_car.get())

    def _build_layout(self):
        accent = "#ff2d55"
        panel = "#11151b"
        panel_border = "#242b35"
        muted = "#98a2b3"

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(18, 14))

        ctk.CTkFrame(header, width=5, height=42, fg_color=accent, corner_radius=2).pack(side="left", padx=(0, 12))
        title_block = ctk.CTkFrame(header, fg_color="transparent")
        title_block.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_block,
            text="GT3",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=accent,
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_block,
            text="TRACK SIMULATOR",
            font=ctk.CTkFont(size=23, weight="bold"),
            text_color="#f4f7fb",
        ).pack(anchor="w")
        main_grid = ctk.CTkFrame(self, fg_color="transparent")
        main_grid.pack(fill="both", expand=True, padx=24)
        main_grid.grid_columnconfigure(0, weight=1, uniform="col")
        main_grid.grid_columnconfigure(1, weight=1, uniform="col")

        # Ліва колонка: автомобіль та характеристики
        left_card = ctk.CTkFrame(main_grid, fg_color=panel, corner_radius=14, border_width=1, border_color=panel_border)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

        ctk.CTkLabel(
            left_card,
            text="01  АВТОМОБІЛЬ",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=muted,
        ).pack(anchor="w", padx=16, pady=(14, 8))
        self.car_dropdown = ctk.CTkOptionMenu(
            left_card,
            values=self.car_keys,
            variable=self.selected_car,
            command=self._refresh_car_card,
            height=38,
            fg_color="#1a2028",
            button_color=accent,
            button_hover_color="#d91f48",
            dropdown_fg_color="#171c23",
            dropdown_hover_color="#252d38",
            text_color="#f4f7fb",
            corner_radius=8,
        )
        self.car_dropdown.pack(fill="x", padx=16, pady=(0, 12))

        self.specs_box = ctk.CTkTextbox(
            left_card,
            height=205,
            corner_radius=8,
            fg_color="#0d1116",
            border_width=1,
            border_color="#202733",
            text_color="#dce3ec",
            font=ctk.CTkFont(size=13),
        )
        self.specs_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.specs_box.configure(state="disabled")

        # Права колонка: сетап
        right_card = ctk.CTkFrame(main_grid, fg_color=panel, corner_radius=14, border_width=1, border_color=panel_border)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        ctk.CTkLabel(
            right_card,
            text="02  СЕТАП",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=muted,
        ).pack(anchor="w", padx=16, pady=(14, 14))

        self.wing_lbl = ctk.CTkLabel(
            right_card,
            text="Заднє крило  7 / 9",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#f4f7fb",
        )
        self.wing_lbl.pack(anchor="w", padx=16)

        ctk.CTkSlider(
            right_card,
            from_=1,
            to=9,
            number_of_steps=8,
            variable=self.wing_var,
            command=self._on_wing_change,
            height=18,
            progress_color=accent,
            button_color=accent,
            button_hover_color="#d91f48",
            fg_color="#252c36",
        ).pack(fill="x", padx=16, pady=(6, 16))

        ctk.CTkCheckBox(
            right_card,
            text="Автобаланс гальм",
            variable=self.auto_brake_var,
            command=self._toggle_brake,
            fg_color=accent,
            hover_color="#d91f48",
            border_color="#626d7c",
            corner_radius=4,
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(0, 10))

        self.brake_lbl = ctk.CTkLabel(
            right_card,
            text="Гальма (перед)  62%",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#f4f7fb",
        )
        self.brake_lbl.pack(anchor="w", padx=16)
        self.brake_slider = ctk.CTkSlider(
            right_card,
            from_=0.50,
            to=0.72,
            variable=self.brake_front_var,
            command=self._on_brake_change,
            height=18,
            progress_color=accent,
            button_color=accent,
            button_hover_color="#d91f48",
            fg_color="#252c36",
        )
        self.brake_slider.pack(fill="x", padx=16, pady=(6, 12))

        ctk.CTkFrame(right_card, height=1, fg_color="#252c36").pack(fill="x", padx=16, pady=(2, 10))
        ctk.CTkLabel(
            right_card,
            text="W / A / S / D  КЕРУВАННЯ\nQ / E  ПЕРЕДАЧІ",
            justify="left",
            text_color=muted,
            font=ctk.CTkFont(size=11),
        ).pack(anchor="w", padx=16, pady=(0, 10))

        self._toggle_brake()

        ctk.CTkButton(
            self,
            text="ЗАПУСТИТИ ЗАЇЗД  →",
            height=48,
            corner_radius=8,
            fg_color=accent,
            hover_color="#d91f48",
            text_color="#ffffff",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._launch,
        ).pack(fill="x", padx=24, pady=(14, 18))
    def _refresh_car_card(self, key):
        car = CARS[key]
        hp = calc_hp(car["torque"])
        max_kmh = round(car["vmax"] * 3.6)
        lines = [
            f"Модель: {key.replace('_', ' ').title()}",
            f"Потужність: ~{hp} к.с.",
            f"Маса: {car['mass']} кг",
            f"Колісна база: {car['wheelbase']} м",
            f"КПП: {len(car['gears'])} передач",
            f"Макс. швидкість (ліміт): ~{max_kmh} км/год",
        ]
        self.specs_box.configure(state="normal")
        self.specs_box.delete("1.0", "end")
        self.specs_box.insert("1.0", "\n".join(lines))
        self.specs_box.configure(state="disabled")
        if self.auto_brake_var.get():
            self.brake_front_var.set(car["brake_front"])
            self.brake_lbl.configure(
                text=f"Гальма (перед): {int(round(car['brake_front'] * 100))}%")
    def _on_wing_change(self, val):
        self.wing_lbl.configure(text=f"Заднє крило: {int(float(val))} / 9")
    def _on_brake_change(self, val):
        self.brake_lbl.configure(
            text=f"Гальма (перед): {int(round(float(val) * 100))}%"
        )
    def _toggle_brake(self):
        if self.auto_brake_var.get():
            self.brake_slider.configure(state="disabled")
            self._refresh_car_card(self.selected_car.get())
        else:
            self.brake_slider.configure(state="normal")
    def _launch(self):
        chosen_car = self.selected_car.get()
        chosen_setup = {
            "wing": int(self.wing_var.get()),
            "brake_front": (
                None
                if self.auto_brake_var.get()
                else round(float(self.brake_front_var.get()), 2)
            ),}
        config = {
            "car": chosen_car,
            "setup": chosen_setup,
        }
        with CONFIG_PATH.open("w", encoding="utf-8") as config_file:
            json.dump(config, config_file, ensure_ascii=False, indent=2)
        self.destroy()
        self.on_start(chosen_car, chosen_setup)
if __name__ == "__main__":
    def start_simulator(chosen_car,chosen_setup):
        subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve().with_name("main.py"))],
            cwd=str(Path(__file__).resolve().parent),)
    win = LauncherWindow(on_start=start_simulator)
    win.mainloop()